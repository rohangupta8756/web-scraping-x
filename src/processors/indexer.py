import argparse, hashlib, json, os, time
from typing import Dict, List, Any
import numpy as np
import pandas as pd
import redis

from pydantic import BaseModel, Field, ValidationError
from datetime import datetime

from src.config import (
    REDIS_URL, REDIS_QUEUE, EMBEDDING_MODEL_NAME, EMBEDDING_DIM,
    PARQUET_PATH, META_PATH, FAISS_INDEX_PATH, BATCH_SIZE,
    MIN_FLUSH_SECS
)
from src.core.embeddings import EmbeddingService
from src.index.faiss_store import FaissStore

class TweetItem(BaseModel):
    tweet_id: str | None = None
    user_handle: str | None = None
    username: str | None = None
    timestamp: str | None = None
    text: str = Field(default='')
    source: str | None = None
    ingest_time: str | None = None

def _hash_text(t: str) -> str:
    return hashlib.sha1(t.encode('utf-8', errors='ignore')).hexdigest()

def _now_iso() -> str:
    return datetime.utcnow().isoformat() + 'Z'

def read_existing_meta() -> pd.DataFrame:
    if os.path.exists(META_PATH):
        try:
            return pd.read_parquet(META_PATH)
        except Exception:
            pass
    return pd.DataFrame(columns=['tweet_id','text_hash','user_handle','timestamp','source','ingest_time'])

def save_meta(df: pd.DataFrame):
    tmp = META_PATH + '.tmp'
    df.to_parquet(tmp, index=False)
    os.replace(tmp, META_PATH)

def append_raw_parquet(rows: List[Dict[str, Any]]):
    df = pd.DataFrame(rows)
    if df.empty:
        return
    dirpath = os.path.dirname(PARQUET_PATH)
    os.makedirs(dirpath, exist_ok=True)
    if not os.path.exists(PARQUET_PATH):
        df.to_parquet(PARQUET_PATH, index=False)
    else:
        old = pd.read_parquet(PARQUET_PATH)
        out = pd.concat([old, df], ignore_index=True)
        tmp = PARQUET_PATH + '.tmp'
        out.to_parquet(tmp, index=False)
        os.replace(tmp, PARQUET_PATH)

def main(batch_size: int, min_flush_secs: int):
    r = redis.from_url(REDIS_URL, decode_responses=True)
    embedder = EmbeddingService(EMBEDDING_MODEL_NAME)

    # Load or create FAISS
    store = FaissStore(EMBEDDING_DIM, FAISS_INDEX_PATH)
    try:
        store.load_or_create()
    except Exception as e:
        print('[indexer] faiss load/create failed:', e)
        return

    # Load meta + build dedup sets
    meta = read_existing_meta()
    seen_ids = set(meta['tweet_id'].dropna().astype(str)) if not meta.empty else set()
    seen_hash = set(meta['text_hash']) if not meta.empty else set()

    print(f"[indexer] loaded meta rows={len(meta)} seen_ids={len(seen_ids)} seen_hashes={len(seen_hash)}")

    buffer = []
    last_flush = time.time()
    added = 0

    try:
        while True:
            item = r.blpop(REDIS_QUEUE, timeout=5)
            if item:
                _, payload = item
                try:
                    obj = TweetItem.model_validate_json(payload)
                except ValidationError:
                    try:
                        obj = TweetItem(**json.loads(payload))
                    except Exception:
                        continue

                text = (obj.text or '').strip()
                if not text:
                    continue

                tid = str(obj.tweet_id) if obj.tweet_id is not None else None
                thash = _hash_text(text)

                if tid and tid in seen_ids:
                    continue
                if thash in seen_hash:
                    continue

                buffer.append(obj)
                seen_hash.add(thash)
                if tid:
                    seen_ids.add(tid)

            need_flush = False
            if len(buffer) >= batch_size:
                need_flush = True
            if (time.time() - last_flush) >= min_flush_secs and buffer:
                need_flush = True

            if need_flush:
                texts = [b.text for b in buffer]
                embs = embedder.encode(texts)  # normalized vectors (numpy)
                try:
                    store.add(embs.astype('float32'))
                except Exception as e:
                    print('[indexer] faiss add error:', e)

                rows = []
                for b in buffer:
                    rows.append({
                        'tweet_id': b.tweet_id if b.tweet_id is not None else '',
                        'text_hash': _hash_text(b.text),
                        'user_handle': b.user_handle,
                        'timestamp': b.timestamp,
                        'source': b.source,
                        'ingest_time': b.ingest_time or _now_iso(),
                        'text': b.text
                    })

                new_meta = pd.DataFrame([{
                    'tweet_id': r['tweet_id'], 'text_hash': r['text_hash'],
                    'user_handle': r['user_handle'], 'timestamp': r['timestamp'],
                    'source': r['source'], 'ingest_time': r['ingest_time']
                } for r in rows])
                meta = pd.concat([meta, new_meta], ignore_index=True)
                save_meta(meta)
                append_raw_parquet(rows)

                try:
                    store.save()
                except Exception as e:
                    print('[indexer] faiss save error:', e)

                added += len(buffer)
                print(f"[indexer] added {len(buffer)} (total indexed this session: {added})")
                buffer.clear()
                last_flush = time.time()
    except KeyboardInterrupt:
        print('\\n[indexer] stopped by user')

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--batch-size', type=int, default=BATCH_SIZE)
    parser.add_argument('--min-flush-secs', type=int, default=MIN_FLUSH_SECS)
    args = parser.parse_args()
    main(args.batch_size, args.min_flush_secs)
