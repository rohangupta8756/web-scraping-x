
import re
import unicodedata

HASHTAG_RE = re.compile(r"#\w+")
MENTION_RE = re.compile(r"@\w+")

def normalize_text(text: str) -> str:
    if text is None:
        return ''
    # unicode normalize
    txt = unicodedata.normalize('NFKC', text)
    txt = txt.replace('\n', ' ').strip()
    return txt

def extract_hashtags(text: str):
    return HASHTAG_RE.findall(text or '')

def extract_mentions(text: str):
    return MENTION_RE.findall(text or '')
