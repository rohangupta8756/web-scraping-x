
import os
import pandas as pd
from pathlib import Path
import pyarrow as pa
import pyarrow.parquet as pq
from dotenv import load_dotenv

load_dotenv()
PARQUET_BASE = os.getenv('PARQUET_BASE', 'data/parquet')
Path(PARQUET_BASE).mkdir(parents=True, exist_ok=True)

def append_tweets(batch: list):
    if not batch:
        return
    df = pd.DataFrame(batch)
    # basic schema coercion
    df['ingest_time'] = pd.Timestamp.utcnow()
    # write partition by date
    df['date'] = df['ingest_time'].dt.strftime('%Y-%m-%d')
    for date, g in df.groupby('date'):
        out_dir = Path(PARQUET_BASE) / f"date={date}"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_file = out_dir / f"tweets_{int(pd.Timestamp.utcnow().timestamp())}.parquet"
        table = pa.Table.from_pandas(g.drop(columns=['date']))
        pq.write_table(table, out_file)
