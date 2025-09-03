
from src.processors.cleaner import normalize_text, extract_hashtags, extract_mentions

def test_normalize():
    s = 'Hello\nWorld \u2013 test'
    out = normalize_text(s)
    assert 'Hello' in out and 'World' in out

def test_extract_tags_mentions():
    s = 'test #nifty50 @user something'
    tags = extract_hashtags(s)
    mentions = extract_mentions(s)
    assert '#nifty50' in tags
    assert '@user' in mentions
