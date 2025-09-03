
import os
import duckdb
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path

PARQUET_BASE = os.getenv('PARQUET_BASE', 'data/parquet')

def get_parquet_paths(since_days=1):
    base = Path(PARQUET_BASE)
    if not base.exists():
        return []
    # simple: scan date= directories within last since_days
    now = datetime.utcnow().date()
    paths = []
    for d in (base.glob('date=*')):
        try:
            date_str = d.name.split('=',1)[1]
            date_obj = datetime.strptime(date_str, '%Y-%m-%d').date()
        except Exception:
            continue
        if (now - date_obj).days <= since_days:
            for p in d.glob('*.parquet'):
                paths.append(str(p))
    return paths

def aggregate_signals(since_days=1, freq='1H'):
    """Aggregate signals across parquet files in PARQUET_BASE for the last since_days.
    Returns pandas DataFrame with time index and aggregates: count, avg_sentiment, avg_engagement."""
    paths = get_parquet_paths(since_days=since_days)
    if not paths:
        return pd.DataFrame([])
    con = duckdb.connect()
    # read files into a relation
    rel = con.read_parquet(paths)
    # ensure columns exist
    cols = rel.columns
    if 'timestamp' not in cols and 'ingest_time' in cols:
        rel = rel.add_column('timestamp', rel['ingest_time'])
    # cast timestamp to timestamptz
    rel = rel.transform_column('timestamp', "CAST(timestamp AS TIMESTAMP)")
    # compute engagement score and time bucket
    query = f"""
    SELECT date_trunc('{freq}', timestamp) AS ts,
           COUNT(*) AS volume,
           AVG(COALESCE(normalized_sentiment, 0.0)) AS avg_sentiment,
           AVG(COALESCE( (COALESCE(retweet_count,0) + COALESCE(like_count,0)) ,0)) AS avg_engagement
    FROM rel
    GROUP BY 1
    ORDER BY 1
    """
    df = con.execute(query).df()
    if df.empty:
        return df
    # convert ts to ISO strings
    df['ts'] = df['ts'].astype(str)
    return df

if __name__ == '__main__':
    print(aggregate_signals(since_days=1, freq='1H').to_dict(orient='records'))
