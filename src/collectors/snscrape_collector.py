
"""Collector that uses snscrape to fetch tweets for a given query and pushes raw JSON to Redis list 'tweets_queue'."""
import argparse
import json
import time
import os
from datetime import datetime, timedelta
try:
    import snscrape.modules.twitter as sntwitter
except Exception:
    sntwitter = None
import redis
from dotenv import load_dotenv

load_dotenv()

REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')

def push_to_redis(r, item):
    r.rpush('tweets_queue', json.dumps(item, default=str))

def collect_with_snscrape(query: str, limit: int = 1000, since_hours: int = 24):
    if sntwitter is None:
        raise RuntimeError('snscrape not available; install snscrape or run via subprocess fallback')
    until = datetime.utcnow()
    since = until - timedelta(hours=since_hours)
    q = f"{query} since:{since.date()} until:{until.date()}"
    scraped = 0
    r = redis.from_url(REDIS_URL, decode_responses=True)
    for tweet in sntwitter.TwitterSearchScraper(q).get_items():
        if scraped >= limit:
            break
        # basic shaping
        item = {
            'tweet_id': getattr(tweet, 'id', None),
            'username': getattr(tweet, 'user', None).username if getattr(tweet, 'user', None) else None,
            'user_handle': getattr(tweet, 'user', None).displayname if getattr(tweet, 'user', None) else None,
            'timestamp': getattr(tweet, 'date', None).isoformat() if getattr(tweet, 'date', None) else None,
            'text': getattr(tweet, 'content', None),
            'raw': str(tweet)
        }
        push_to_redis(r, item)
        scraped += 1
        if scraped % 50 == 0:
            time.sleep(0.5)  # friendly throttle
    print(f"Scraped {scraped} items for query={query}")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--query', required=True)
    parser.add_argument('--limit', type=int, default=1000)
    parser.add_argument('--hours', type=int, default=24)
    args = parser.parse_args()
    collect_with_snscrape(args.query, args.limit, args.hours)

if __name__ == '__main__':
    main()
