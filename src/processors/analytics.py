# src/processors/analytics.py

import redis, json, os, re, spacy, time
import psycopg2
from psycopg2.extras import execute_values
from dotenv import load_dotenv

load_dotenv()

# Redis connection
r = redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"), decode_responses=True)
QUEUE_IN = os.getenv("REDIS_QUEUE_CLEAN", "tweets_cleaned")
QUEUE_OUT = os.getenv("REDIS_QUEUE_ENRICHED", "tweets_enriched")

# Postgres connection
pg_conn = psycopg2.connect(
    dbname=os.getenv("POSTGRES_DB"),
    user=os.getenv("POSTGRES_USER"),
    password=os.getenv("POSTGRES_PASSWORD"),
    host=os.getenv("POSTGRES_HOST", "postgres"),
    port=os.getenv("POSTGRES_PORT", 5432)
)
pg_conn.autocommit = True
pg_cur = pg_conn.cursor()

# Load SpaCy NLP model
nlp = spacy.load("en_core_web_sm")

def simple_sentiment(text: str) -> str:
    """Naive sentiment analysis using keywords."""
    text_lower = text.lower()
    if any(w in text_lower for w in ["good", "bullish", "buy", "up", "positive", "gain"]):
        return "positive"
    elif any(w in text_lower for w in ["bad", "bearish", "sell", "down", "negative", "loss"]):
        return "negative"
    return "neutral"

def extract_keywords(text: str):
    """Extract noun chunks as keywords."""
    doc = nlp(text)
    return [chunk.text for chunk in doc.noun_chunks]

def enrich_tweet(tweet):
    """Add sentiment + keywords to tweet dict."""
    tweet["sentiment"] = simple_sentiment(tweet.get("text", ""))
    tweet["keywords"] = extract_keywords(tweet.get("text", ""))
    return tweet

def push_to_postgres(enriched):
    """Insert enriched tweet into Postgres."""
    try:
        pg_cur.execute("""
            INSERT INTO tweets (tweet_id, user_handle, timestamp, text, source, ingest_time, sentiment, keywords)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (tweet_id) DO NOTHING;
        """, (
            enriched["tweet_id"],
            enriched.get("user_handle"),
            enriched.get("timestamp"),
            enriched.get("text"),
            enriched.get("source"),
            enriched.get("ingest_time"),
            enriched.get("sentiment"),
            enriched.get("keywords", [])
        ))
    except Exception as e:
        print("Postgres insert error:", e)

def main():
    print(f"Analytics worker started. Consuming from '{QUEUE_IN}', writing to '{QUEUE_OUT}' and Postgres...")
    while True:
        item = r.lpop(QUEUE_IN)
        if not item:
            time.sleep(1)
            continue

        tweet = json.loads(item)
        enriched = enrich_tweet(tweet)

        # Push to Redis
        r.rpush(QUEUE_OUT, json.dumps(enriched, default=str))

        # Push to Postgres
        push_to_postgres(enriched)

        print(f"[+] Enriched tweet {enriched['tweet_id']}")

if __name__ == "__main__":
    main()
