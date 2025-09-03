import os
import json
import re
import redis
from dotenv import load_dotenv

load_dotenv()

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
RAW_QUEUE = os.getenv("REDIS_QUEUE", "tweets_queue")
CLEAN_QUEUE = os.getenv("REDIS_CLEAN_QUEUE", "tweets_cleaned")

r = redis.from_url(REDIS_URL, decode_responses=True)

def clean_text(text: str) -> str:
    """Remove URLs, mentions, hashtags, emojis, and extra spaces."""
    text = re.sub(r"http\S+", "", text)             # remove links
    text = re.sub(r"@\w+", "", text)                # remove mentions
    text = re.sub(r"#\w+", "", text)                # remove hashtags
    text = re.sub(r"[^\w\s.,!?]", "", text)         # remove emojis/symbols
    text = re.sub(r"\s+", " ", text).strip()        # normalize spaces
    return text

def process_tweet(raw_tweet: dict) -> dict:
    """Normalize a raw tweet dict."""
    return {
        "tweet_id": raw_tweet.get("tweet_id"),
        "user_handle": raw_tweet.get("user_handle"),
        "timestamp": raw_tweet.get("timestamp"),
        "text": clean_text(raw_tweet.get("text", "")),
        "source": raw_tweet.get("source"),
        "ingest_time": raw_tweet.get("ingest_time"),
    }

def consume_forever():
    print(">>> Preprocess consumer started. Waiting for tweets...")
    while True:
        raw_json = r.blpop(RAW_QUEUE, timeout=10)  # blocking read
        if not raw_json:
            continue
        _, data = raw_json
        try:
            raw_tweet = json.loads(data)
            cleaned = process_tweet(raw_tweet)
            r.rpush(CLEAN_QUEUE, json.dumps(cleaned, default=str))
            print("Processed tweet:", cleaned["tweet_id"])
        except Exception as e:
            print("Error processing tweet:", e)

if __name__ == "__main__":
    consume_forever()
