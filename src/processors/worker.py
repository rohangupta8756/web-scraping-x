
import json, time, os
from src.queue.redis_client import pop_raw
from src.processors.cleaner import normalize_text, extract_hashtags, extract_mentions
from src.processors.deduper import is_duplicate
from src.storage.parquet_sink import append_tweets
from dotenv import load_dotenv

load_dotenv()

BATCH_SIZE = int(os.getenv('BATCH_SIZE', '100'))
SLEEP_EMPTY = float(os.getenv('SLEEP_EMPTY', '1.0'))

# optional sentiment
try:
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
    _SENT_ANALYZER = SentimentIntensityAnalyzer()
except Exception:
    _SENT_ANALYZER = None

# optional sentence-transformers for embeddings
try:
    from sentence_transformers import SentenceTransformer
    _EMB_MODEL = SentenceTransformer('all-MiniLM-L6-v2')
except Exception:
    _EMB_MODEL = None

def compute_sentiment(text: str):
    if not _SENT_ANALYZER or not text:
        return None
    s = _SENT_ANALYZER.polarity_scores(text)
    return s.get('compound', 0.0)

def compute_embedding(text: str):
    if not _EMB_MODEL or not text:
        return None
    emb = _EMB_MODEL.encode(text, show_progress_bar=False)
    return emb.astype(float).tolist()

def process_loop():
    batch = []
    while True:
        raw = pop_raw(timeout=5)
        if raw is None:
            if batch:
                append_tweets(batch)
                batch = []
            time.sleep(SLEEP_EMPTY)
            continue
        try:
            item = json.loads(raw)
        except Exception:
            continue
        tid = item.get('tweet_id')
        text = normalize_text(item.get('text', ''))
        # dedupe: exact and near-duplicate
        if is_duplicate(tid, text):
            continue
        item['normalized_text'] = text
        item['hashtags'] = extract_hashtags(text)
        item['mentions'] = extract_mentions(text)
        # counts safe
        item['retweet_count'] = int(item.get('retweet_count') or 0)
        item['like_count'] = int(item.get('like_count') or 0)
        # enrich
        item['normalized_sentiment'] = compute_sentiment(text)
        emb = compute_embedding(text)
        if emb is not None:
            item['embedding'] = emb
        batch.append(item)
        if len(batch) >= BATCH_SIZE:
            append_tweets(batch)
            batch = []

if __name__ == '__main__':
    process_loop()
