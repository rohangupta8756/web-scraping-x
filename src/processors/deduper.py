
import os
import redis
import threading
import pickle
from datasketch import MinHash, MinHashLSH
from dotenv import load_dotenv

load_dotenv()
REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
r = redis.from_url(REDIS_URL, decode_responses=True)

TWEET_ID_SET = 'tweet_ids'
LSH_PATH = os.getenv('LSH_PATH', 'data/lsh_index.pickle')
LSH_LOCK = threading.Lock()

# LSH settings
NUM_PERM = 128
LSH_THRESHOLD = 0.85
LSH_BANDS = 32

def _load_lsh():
    if os.path.exists(LSH_PATH):
        try:
            with open(LSH_PATH, 'rb') as fh:
                return pickle.load(fh)
        except Exception:
            pass
    # create new LSH
    lsh = MinHashLSH(threshold=LSH_THRESHOLD, num_perm=NUM_PERM)
    return lsh

# keep LSH in memory per process
_LSH = _load_lsh()

def is_duplicate(tweet_id: str, text: str) -> bool:
    """Checks exact duplicate by tweet_id set in Redis and near-duplicate by MinHash LSH.
    Returns True if duplicate (either exact or near)."""
    if tweet_id is None:
        return False
    added = r.sadd(TWEET_ID_SET, tweet_id)
    if added == 0:
        return True  # exact duplicate

    # compute MinHash of text
    if not text:
        return False
    m = MinHash(num_perm=NUM_PERM)
    for token in _tokenize(text):
        m.update(token.encode('utf8'))
    # query lsh for near neighbors
    with LSH_LOCK:
        try:
            res = _LSH.query(m)
        except Exception:
            res = []
        if res:
            # near duplicate found; do NOT add to lsh to avoid grow
            return True
        # add to lsh with tweet_id key
        try:
            _LSH.insert(tweet_id, m)
            # persist LSH (best-effort, lightweight)
            with open(LSH_PATH, 'wb') as fh:
                pickle.dump(_LSH, fh)
        except Exception:
            pass
    return False

def _tokenize(text: str):
    # simple whitespace + punctuation tokenizer; can be replaced with better tokenizer
    for t in text.lower().split():
        yield ''.join(ch for ch in t if ch.isalnum())
