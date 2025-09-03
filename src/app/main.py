# src/app/main.py
import os
import logging
from typing import List, Optional, Literal, Any, Dict
from datetime import datetime
from contextlib import contextmanager

from fastapi import FastAPI, Query, HTTPException, Depends
from pydantic import BaseModel
from psycopg2.pool import SimpleConnectionPool
import psycopg2
import psycopg2.extras

# ------------- Config & Logging -------------
PG_HOST = os.getenv("POSTGRES_HOST", "postgres")
PG_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
PG_DB = os.getenv("POSTGRES_DB", "tweetsdb")
PG_USER = os.getenv("POSTGRES_USER", "postgres")
PG_PASS = os.getenv("POSTGRES_PASSWORD", "postgres")

APP_NAME = os.getenv("APP_NAME", "tweets-api")

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
log = logging.getLogger(APP_NAME)

# ------------- FastAPI -------------
app = FastAPI(
    title="Tweets Analytics API",
    version="1.0.0",
    description="Read-only API for enriched tweets stored in Postgres.",
)

# ------------- Postgres Pool -------------
pool: Optional[SimpleConnectionPool] = None

def init_pool() -> None:
    global pool
    if pool is None:
        log.info("Creating Postgres connection pool...")
        pool = SimpleConnectionPool(
            minconn=1,
            maxconn=int(os.getenv("PG_POOL_MAX", "10")),
            host=PG_HOST,
            port=PG_PORT,
            dbname=PG_DB,
            user=PG_USER,
            password=PG_PASS,
            connect_timeout=5,
        )
        log.info("Postgres pool created.")

@contextmanager
def get_conn():
    """Yields a psycopg2 connection from the pool; always returns it."""
    if pool is None:
        init_pool()
    assert pool is not None
    conn = pool.getconn()
    try:
        yield conn
    finally:
        pool.putconn(conn)

def dict_cursor(conn) -> psycopg2.extensions.cursor:
    return conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

# ------------- Models -------------
class Tweet(BaseModel):
    id: int
    tweet_id: str
    user_handle: Optional[str] = None
    timestamp: Optional[datetime] = None
    text: Optional[str] = None
    source: Optional[str] = None
    ingest_time: Optional[datetime] = None
    sentiment: Optional[str] = None
    keywords: Optional[List[str]] = None

class TweetList(BaseModel):
    total: int
    items: List[Tweet]

class SentimentBucket(BaseModel):
    sentiment: Optional[Literal["positive","neutral","negative","mixed","unknown","None"]]  # keep flexible
    count: int

class KeywordBucket(BaseModel):
    keyword: str
    count: int

# ------------- Startup / Shutdown -------------
@app.on_event("startup")
def on_startup():
    init_pool()
    # Optional: ensure helpful indexes exist (id/tweet_id already exist from your schema)
    ensure_indexes()

@app.on_event("shutdown")
def on_shutdown():
    global pool
    if pool:
        log.info("Closing Postgres pool...")
        pool.closeall()
        pool = None

def ensure_indexes():
    sql = """
    DO $$
    BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE schemaname='public' AND indexname='idx_tweets_timestamp') THEN
            CREATE INDEX idx_tweets_timestamp ON tweets (timestamp);
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE schemaname='public' AND indexname='idx_tweets_sentiment') THEN
            CREATE INDEX idx_tweets_sentiment ON tweets (sentiment);
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE schemaname='public' AND indexname='idx_tweets_gin_keywords') THEN
            CREATE INDEX idx_tweets_gin_keywords ON tweets USING GIN (keywords);
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE schemaname='public' AND indexname='idx_tweets_user_handle') THEN
            CREATE INDEX idx_tweets_user_handle ON tweets (user_handle);
        END IF;
    END $$;
    """
    try:
        with get_conn() as conn, conn.cursor() as cur:
            cur.execute(sql)
            conn.commit()
            log.info("Indexes ensured.")
    except Exception as e:
        log.warning("Index creation skipped/failed: %s", e)

# ------------- Dependencies -------------
def pg_dep():
    with get_conn() as conn:
        yield conn

# ------------- Routes -------------
@app.get("/health")
def health(conn=Depends(pg_dep)):
    try:
        with dict_cursor(conn) as cur:
            cur.execute("SELECT 1;")
            _ = cur.fetchone()
        return {"ok": True, "postgres": "up"}
    except Exception as e:
        log.exception("Health check failed: %s", e)
        return {"ok": False, "postgres": "down", "error": str(e)}

@app.get("/tweets", response_model=TweetList)
def list_tweets(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    sentiment: Optional[str] = Query(None, description="Filter by sentiment"),
    keyword: Optional[str] = Query(None, description="Filter by keyword (matches in keywords[] or text ILIKE)"),
    user_handle: Optional[str] = Query(None, description="Filter by user handle"),
    date_from: Optional[datetime] = Query(None, description="timestamp >= date_from"),
    date_to: Optional[datetime] = Query(None, description="timestamp <= date_to"),
    conn=Depends(pg_dep),
):
    where: List[str] = []
    params: List[Any] = []

    if sentiment:
        where.append("sentiment = %s")
        params.append(sentiment)

    if user_handle:
        where.append("user_handle = %s")
        params.append(user_handle)

    if date_from:
        where.append("timestamp >= %s")
        params.append(date_from)

    if date_to:
        where.append("timestamp <= %s")
        params.append(date_to)

    # keyword match: in keywords array OR text ILIKE
    if keyword:
        where.append("(keywords @> ARRAY[%s]::text[] OR text ILIKE %s)")
        params.extend([keyword, f"%{keyword}%"])

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""

    count_sql = f"SELECT COUNT(*) AS c FROM tweets {where_sql};"
    data_sql = f"""
        SELECT id, tweet_id, user_handle, timestamp, text, source, ingest_time, sentiment, keywords
        FROM tweets
        {where_sql}
        ORDER BY timestamp DESC NULLS LAST, id DESC
        LIMIT %s OFFSET %s;
    """
    params_data = params + [limit, offset]

    with dict_cursor(conn) as cur:
        cur.execute(count_sql, params)
        total = int(cur.fetchone()["c"])
        cur.execute(data_sql, params_data)
        rows = cur.fetchall()

    return TweetList(total=total, items=[Tweet(**row) for row in rows])

@app.get("/tweets/{tweet_id}", response_model=Tweet)
def get_tweet(tweet_id: str, conn=Depends(pg_dep)):
    with dict_cursor(conn) as cur:
        cur.execute(
            """
            SELECT id, tweet_id, user_handle, timestamp, text, source, ingest_time, sentiment, keywords
            FROM tweets
            WHERE tweet_id = %s;
            """,
            (tweet_id,),
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="tweet not found")
        return Tweet(**row)

@app.get("/stats/sentiment", response_model=List[SentimentBucket])
def sentiment_stats(
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    conn=Depends(pg_dep),
):
    where: List[str] = []
    params: List[Any] = []
    if date_from:
        where.append("timestamp >= %s")
        params.append(date_from)
    if date_to:
        where.append("timestamp <= %s")
        params.append(date_to)
    where_sql = f"WHERE {' AND '.join(where)}" if where else ""

    sql = f"""
        SELECT COALESCE(sentiment, 'None') AS sentiment, COUNT(*)::int AS count
        FROM tweets
        {where_sql}
        GROUP BY COALESCE(sentiment, 'None')
        ORDER BY count DESC;
    """
    with dict_cursor(conn) as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    return [SentimentBucket(**row) for row in rows]

@app.get("/stats/keywords", response_model=List[KeywordBucket])
def keyword_stats(
    top: int = Query(20, ge=1, le=200),
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    conn=Depends(pg_dep),
):
    where: List[str] = ["keywords IS NOT NULL", "array_length(keywords, 1) > 0"]
    params: List[Any] = []

    if date_from:
        where.append("timestamp >= %s")
        params.append(date_from)
    if date_to:
        where.append("timestamp <= %s")
        params.append(date_to)

    where_sql = f"WHERE {' AND '.join(where)}"

    sql = f"""
        SELECT kw AS keyword, COUNT(*)::int AS count
        FROM (
            SELECT UNNEST(keywords) AS kw, timestamp
            FROM tweets
            {where_sql}
        ) z
        GROUP BY kw
        ORDER BY count DESC
        LIMIT %s;
    """
    with dict_cursor(conn) as cur:
        cur.execute(sql, params + [top])
        rows = cur.fetchall()
    return [KeywordBucket(**row) for row in rows]
