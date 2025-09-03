"""
Mobile-first Playwright Twitter collector.
Uses twitter.com search and extracts tweets by finding anchors that contain "/status/".
Saves diagnostics (screenshot + html) on timeouts/failures.

Usage:
    python -m src.collectors.playwright_collector --query "#nifty50" --limit 200 --headless
    python -m src.collectors.playwright_collector --query "dummy" --limit 1 --login
"""
import argparse, json, time, random, os, re, sys
from urllib.parse import quote_plus
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()

import redis
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
QUEUE = os.getenv("REDIS_QUEUE", "tweets_queue")
TMP_DIR = os.path.join(os.getcwd(), "tmp")
os.makedirs(TMP_DIR, exist_ok=True)

r = redis.from_url(REDIS_URL, decode_responses=True)

def push_to_redis(item):
    try:
        r.rpush(QUEUE, json.dumps(item, default=str))
    except Exception as e:
        print("Redis push error:", e)

def extract_from_anchor(anchor):
    """Extract tweet metadata from anchor elements"""
    try:
        href = anchor.get_attribute("href") or ""
        if "/status/" not in href:
            return None
        tweet_id = href.split("/status/")[-1].split("?")[0]
        script = """
            (el) => {
                let art = el.closest('article') || el.closest('div[data-testid="tweet"]');
                if (art) {
                    let textNode = art.querySelector('div[lang]') || art;
                    let text = textNode ? textNode.innerText : '';
                    let timeEl = art.querySelector('time');
                    let ts = timeEl ? timeEl.getAttribute('datetime') : null;
                    let handle = null;
                    let profile = art.querySelector('a[href*="/"]');
                    if (profile) {
                        let p = profile.getAttribute('href') || '';
                        if (p.startsWith('/')) {
                            handle = p.split('/')[1] || null;
                        }
                    }
                    return {text: text, ts: ts, handle: handle};
                }
                return {text: el.innerText || '', ts: null, handle: null};
            }
        """
        data = anchor.evaluate(script)
        return {
            "tweet_id": tweet_id,
            "text": (data.get("text") or "").strip(),
            "timestamp": data.get("ts"),
            "user_handle": data.get("handle")
        }
    except Exception:
        return None

# ---------------- Cookie helpers ----------------
COOKIE_FILE = "twitter_cookies.json"

def save_cookies(context):
    cookies = context.cookies()
    with open(COOKIE_FILE, "w", encoding="utf-8") as f:
        json.dump(cookies, f, indent=2)

def load_cookies(context):
    if os.path.exists(COOKIE_FILE):
        with open(COOKIE_FILE, "r", encoding="utf-8") as f:
            cookies = json.load(f)
        if cookies:
            context.add_cookies(cookies)

# ---------------- Collector ----------------
def collect_mobile(query: str, limit: int = 200, headless: bool = True, max_scrolls: int = 80, per_scroll_sleep=(0.4, 0.9)):
    url = f"https://twitter.com/search?q={quote_plus(query)}&f=live"
    collected = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=headless, args=["--no-sandbox"])
        context = browser.new_context(
            user_agent = os.getenv("PLAYWRIGHT_USER_AGENT", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"),
            locale = "en-US"
        )
        load_cookies(context)
        page = context.new_page()
        page.set_default_timeout(30000)

        try:
            page.goto(url, wait_until="load")
        except Exception as e:
            print("Page.goto failed:", e)
            try:
                page.screenshot(path=os.path.join(TMP_DIR, f"goto-fail-{int(time.time())}.png"), full_page=True)
                with open(os.path.join(TMP_DIR, f"goto-fail-{int(time.time())}.html"), "w", encoding="utf-8") as fh:
                    fh.write(page.content())
            except Exception:
                pass
            browser.close()
            return []

        scrolls = 0
        last_count = 0
        while len(collected) < limit and scrolls < max_scrolls:
            anchors = page.query_selector_all('a[href*="/status/"]')
            for a in anchors:
                info = extract_from_anchor(a)
                if not info:
                    continue
                tid = info.get("tweet_id")
                if not tid or tid in collected:
                    continue
                obj = {
                    "tweet_id": tid,
                    "user_handle": info.get("user_handle"),
                    "username": None,
                    "timestamp": info.get("timestamp"),
                    "text": info.get("text") or "",
                    "source": "playwright",
                    "ingest_time": datetime.utcnow().isoformat() + "Z"
                }
                collected[tid] = obj
                push_to_redis(obj)
                if len(collected) >= limit:
                    break

            if not anchors:
                time.sleep(1.0)

            page.evaluate("window.scrollBy(0, window.innerHeight * 0.9);")
            time.sleep(random.uniform(*per_scroll_sleep))
            scrolls += 1

            if len(collected) == last_count:
                time.sleep(0.8)
            last_count = len(collected)

        if not collected:
            fname = os.path.join(TMP_DIR, f"mobile-timeout-{int(time.time())}")
            try:
                page.screenshot(path=fname + ".png", full_page=True)
                with open(fname + ".html", "w", encoding="utf-8") as fh:
                    fh.write(page.content())
                print(f"[debug] saved screenshot/html to {fname}.(png|html)")
            except Exception as e:
                print("Could not write debug files:", e)

        save_cookies(context)
        browser.close()

    print(f"Mobile collector: collected {len(collected)} tweets for query={query}")
    return list(collected.values())

# ---------------- Main ----------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", required=True)
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--headless", action="store_true", help="run headless if provided")
    parser.add_argument("--max-scrolls", type=int, default=80)
    parser.add_argument("--login", action="store_true", help="open twitter for manual login and save cookies")
    args = parser.parse_args()

    if args.login:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=False)
            context = browser.new_context()
            page = context.new_page()
            page.goto("https://twitter.com/login")
            print(">>> Please log in manually. Leave this tab open until you're done.")
            input(">>> Press ENTER here in the terminal *after* you have logged in successfully...")
            save_cookies(context)
            browser.close()
        sys.exit(0)

    collect_mobile(args.query, args.limit, headless=args.headless, max_scrolls=args.max_scrolls)

