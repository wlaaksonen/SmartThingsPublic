"""
Spike detector: loads mention history and flags tickers whose daily mention
count has spiked significantly above their rolling baseline.

Spike definition: today's count > baseline_mean + N * baseline_std,
and the percentage increase vs baseline exceeds a threshold.
"""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from collections import defaultdict

import numpy as np
import pandas as pd


BASELINE_DAYS = 14      # rolling window for baseline
MIN_BASELINE_DAYS = 3   # minimum days of history needed
ZSCORE_THRESHOLD = 2.5  # standard deviations above mean
PCT_THRESHOLD = 150     # minimum % increase above baseline mean
MIN_TODAY_MENTIONS = 5  # ignore tickers with very low absolute counts


def load_mentions(data_dir: str = "data", lookback_days: int = 30) -> pd.DataFrame:
    """Load all JSONL mention files from the past N days into a DataFrame."""
    records = []
    cutoff = datetime.now(tz=timezone.utc) - timedelta(days=lookback_days)
    for path in sorted(Path(data_dir).glob("mentions_*.jsonl")):
        try:
            date_str = path.stem.replace("mentions_", "")
            file_date = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            if file_date < cutoff:
                continue
            with open(path) as f:
                for line in f:
                    line = line.strip()
                    if line:
                        records.append(json.loads(line))
        except Exception:
            continue
    if not records:
        return pd.DataFrame()
    df = pd.DataFrame(records)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    df["date"] = df["timestamp"].dt.date
    return df


def compute_daily_counts(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate mention counts per ticker per day."""
    if df.empty:
        return pd.DataFrame()
    counts = (
        df.groupby(["ticker", "date"])
        .size()
        .reset_index(name="mentions")
    )
    counts["date"] = pd.to_datetime(counts["date"])
    return counts


def detect_spikes(
    data_dir: str = "data",
    zscore_threshold: float = ZSCORE_THRESHOLD,
    pct_threshold: float = PCT_THRESHOLD,
    min_mentions: int = MIN_TODAY_MENTIONS,
) -> list[dict]:
    """
    Return list of spike events for today compared to the baseline window.
    Each event: {ticker, today_mentions, baseline_mean, zscore, pct_increase, spike_date}
    """
    df = load_mentions(data_dir, lookback_days=BASELINE_DAYS + 2)
    if df.empty:
        return []

    counts = compute_daily_counts(df)
    today = pd.Timestamp.now(tz="UTC").normalize().date()
    today_ts = pd.Timestamp(today)
    baseline_start = today_ts - pd.Timedelta(days=BASELINE_DAYS)

    spikes = []
    for ticker, group in counts.groupby("ticker"):
        today_row = group[group["date"] == today_ts]
        if today_row.empty:
            continue
        today_count = int(today_row["mentions"].iloc[0])
        if today_count < min_mentions:
            continue

        baseline = group[(group["date"] >= baseline_start) & (group["date"] < today_ts)]
        if len(baseline) < MIN_BASELINE_DAYS:
            continue

        mean = baseline["mentions"].mean()
        std = baseline["mentions"].std()
        if std == 0 or np.isnan(std):
            # No variance in baseline — any mention today is noteworthy if count >= threshold
            if today_count >= min_mentions * 3:
                spikes.append({
                    "ticker": ticker,
                    "today_mentions": today_count,
                    "baseline_mean": round(mean, 2),
                    "baseline_std": 0,
                    "zscore": float("inf"),
                    "pct_increase": float("inf"),
                    "spike_date": str(today),
                })
            continue

        zscore = (today_count - mean) / std
        pct_increase = ((today_count - mean) / mean * 100) if mean > 0 else float("inf")

        if zscore >= zscore_threshold and pct_increase >= pct_threshold:
            spikes.append({
                "ticker": ticker,
                "today_mentions": today_count,
                "baseline_mean": round(mean, 2),
                "baseline_std": round(std, 2),
                "zscore": round(zscore, 2),
                "pct_increase": round(pct_increase, 1),
                "spike_date": str(today),
            })

    spikes.sort(key=lambda x: x["zscore"] if x["zscore"] != float("inf") else 999, reverse=True)
    return spikes


def mention_history(ticker: str, data_dir: str = "data", days: int = 30) -> pd.DataFrame:
    """Return daily mention counts for a single ticker over the past N days."""
    df = load_mentions(data_dir, lookback_days=days)
    if df.empty:
        return pd.DataFrame(columns=["date", "mentions"])
    ticker_df = df[df["ticker"] == ticker.upper()]
    if ticker_df.empty:
        return pd.DataFrame(columns=["date", "mentions"])
    counts = compute_daily_counts(ticker_df)
    return counts[["date", "mentions"]].sort_values("date")
