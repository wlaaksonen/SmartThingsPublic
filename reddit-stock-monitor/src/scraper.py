"""
Reddit scraper: pulls posts and comments from stock-related subreddits,
extracts ticker mentions, and stores them with timestamps.
"""

import re
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from collections import defaultdict

import praw
from dotenv import load_dotenv

load_dotenv()

SUBREDDITS = [
    "wallstreetbets",
    "stocks",
    "investing",
    "StockMarket",
    "options",
    "pennystocks",
]

# Regex: match $TICKER or standalone uppercase 1-5 letter words that look like tickers.
# We filter against a known-bad list of common English words.
TICKER_RE = re.compile(r'\$([A-Z]{1,5})\b|(?<![a-z])([A-Z]{2,5})(?![a-z])\b')

COMMON_WORDS = {
    "I", "A", "THE", "AND", "OR", "BUT", "IN", "ON", "AT", "TO", "FOR",
    "OF", "IS", "IT", "BE", "DO", "AN", "AS", "BY", "MY", "WE", "HE",
    "SHE", "NO", "SO", "UP", "IF", "ALL", "ARE", "NOT", "YOU", "CAN",
    "US", "HAS", "HAD", "WAS", "GET", "ITS", "OUT", "ONE", "NEW", "HOW",
    "OLD", "OUR", "TWO", "WAY", "WHO", "DID", "NOW", "DAY", "ANY",
    "IMO", "FAQ", "TIL", "EPS", "ETF", "IPO", "YOY", "QOQ", "CEO",
    "CFO", "CTO", "COO", "SEC", "FDIC", "FOMC", "GDP", "CPI", "PE",
    "EV", "AI", "IT", "IT", "DD", "RH", "ATH", "ATL", "ER", "OTC",
    "PDT", "PUT", "CALL", "OTM", "ITM", "ATM", "IV", "YTD", "YE",
    "EDIT", "TLDR", "TBH", "IDK", "FYI", "LOL", "OMG", "LFG", "YOLO",
    "FOMO", "HODL", "DCA", "SP", "NYSE", "USD", "EUR", "CAD", "AUD",
}


def get_reddit_client():
    return praw.Reddit(
        client_id=os.environ["REDDIT_CLIENT_ID"],
        client_secret=os.environ["REDDIT_CLIENT_SECRET"],
        user_agent=os.environ.get("REDDIT_USER_AGENT", "StockMonitor/1.0"),
    )


def extract_tickers(text: str) -> set[str]:
    tickers = set()
    for m in TICKER_RE.finditer(text or ""):
        ticker = m.group(1) or m.group(2)
        if ticker and ticker not in COMMON_WORDS and len(ticker) >= 2:
            tickers.add(ticker)
    return tickers


def scrape_subreddit(reddit, subreddit_name: str, limit: int = 100) -> list[dict]:
    """Fetch hot + new posts and their top-level comments."""
    records = []
    sub = reddit.subreddit(subreddit_name)

    for post in list(sub.hot(limit=limit // 2)) + list(sub.new(limit=limit // 2)):
        text = f"{post.title} {post.selftext}"
        tickers = extract_tickers(text)
        if not tickers:
            continue
        ts = datetime.fromtimestamp(post.created_utc, tz=timezone.utc).isoformat()
        for ticker in tickers:
            records.append({
                "ticker": ticker,
                "subreddit": subreddit_name,
                "source": "post",
                "post_id": post.id,
                "score": post.score,
                "upvote_ratio": post.upvote_ratio,
                "num_comments": post.num_comments,
                "timestamp": ts,
                "title": post.title[:200],
            })

        post.comments.replace_more(limit=0)
        for comment in post.comments.list()[:20]:
            c_tickers = extract_tickers(comment.body)
            if not c_tickers:
                continue
            c_ts = datetime.fromtimestamp(comment.created_utc, tz=timezone.utc).isoformat()
            for ticker in c_tickers:
                records.append({
                    "ticker": ticker,
                    "subreddit": subreddit_name,
                    "source": "comment",
                    "post_id": post.id,
                    "score": comment.score,
                    "upvote_ratio": None,
                    "num_comments": None,
                    "timestamp": c_ts,
                    "title": post.title[:200],
                })

    return records


def run_scrape(data_dir: str = "data", subreddits: list[str] | None = None, limit: int = 100):
    Path(data_dir).mkdir(parents=True, exist_ok=True)
    reddit = get_reddit_client()
    targets = subreddits or SUBREDDITS

    all_records = []
    for sub in targets:
        print(f"  Scraping r/{sub}...")
        try:
            records = scrape_subreddit(reddit, sub, limit=limit)
            all_records.extend(records)
            print(f"    → {len(records)} ticker-mentions found")
        except Exception as e:
            print(f"    ✗ Error: {e}")
        time.sleep(1)

    # Append to daily log
    date_str = datetime.now(tz=timezone.utc).strftime("%Y-%m-%d")
    out_path = Path(data_dir) / f"mentions_{date_str}.jsonl"
    with open(out_path, "a") as f:
        for r in all_records:
            f.write(json.dumps(r) + "\n")

    print(f"\nSaved {len(all_records)} records → {out_path}")
    return all_records
