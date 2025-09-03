
import os
import redis
from dotenv import load_dotenv

load_dotenv()
REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
r = redis.from_url(REDIS_URL, decode_responses=True)

def push_raw(item: str):
    r.rpush('tweets_queue', item)

def pop_raw(timeout=5):
    # BLPOP returns (key, value) or None
    res = r.blpop('tweets_queue', timeout=timeout)
    if res:
        return res[1]
    return None
