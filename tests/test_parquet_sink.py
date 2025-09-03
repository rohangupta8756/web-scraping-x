
import os, pandas as pd
from src.storage.parquet_sink import append_tweets, PARQUET_BASE
def test_append(tmp_path, monkeypatch):
    monkeypatch.setenv('PARQUET_BASE', str(tmp_path))
    data = [{'tweet_id': '1', 'text': 'hey', 'retweet_count':0, 'like_count':0}]
    append_tweets(data)
    # assert files written
    found = list(tmp_path.glob('date=*/tweets_*.parquet'))
    assert len(found) > 0
