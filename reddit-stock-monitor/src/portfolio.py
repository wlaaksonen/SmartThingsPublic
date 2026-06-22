"""
Portfolio tracker: simulates buying a stock at the price on the spike date
and tracks current P&L using yfinance.
"""

import json
import os
from datetime import datetime, date, timezone
from pathlib import Path

import yfinance as yf
import pandas as pd


PORTFOLIO_FILE = "data/portfolio.json"


def load_portfolio(path: str = PORTFOLIO_FILE) -> dict:
    if Path(path).exists():
        with open(path) as f:
            return json.load(f)
    return {"positions": [], "cash": float(os.environ.get("PORTFOLIO_CASH", 10000))}


def save_portfolio(portfolio: dict, path: str = PORTFOLIO_FILE):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(portfolio, f, indent=2)


def get_price_on_date(ticker: str, target_date: str) -> float | None:
    """Fetch closing price for ticker on a given date (YYYY-MM-DD)."""
    try:
        hist = yf.download(ticker, start=target_date, end=None, period="5d", auto_adjust=True, progress=False)
        if hist.empty:
            return None
        return float(hist["Close"].iloc[0])
    except Exception:
        return None


def get_current_price(ticker: str) -> float | None:
    try:
        info = yf.Ticker(ticker).fast_info
        return float(info.last_price)
    except Exception:
        return None


def add_position(
    ticker: str,
    spike_date: str,
    spike_score: float,
    shares: float | None = None,
    price_override: float | None = None,
    alloc_per_signal: float = 1000.0,
    path: str = PORTFOLIO_FILE,
):
    """
    Add a new position triggered by a Reddit spike.
    Buys at closing price on spike_date (or price_override).
    Allocates alloc_per_signal dollars unless shares is specified.
    """
    portfolio = load_portfolio(path)

    # Check if position already exists for this ticker+date
    for p in portfolio["positions"]:
        if p["ticker"] == ticker.upper() and p["entry_date"] == spike_date:
            print(f"Position for {ticker} on {spike_date} already exists.")
            return

    entry_price = price_override or get_price_on_date(ticker, spike_date)
    if entry_price is None:
        print(f"Could not fetch price for {ticker} on {spike_date}. Skipping.")
        return

    if shares is None:
        shares = round(alloc_per_signal / entry_price, 4)

    cost = round(shares * entry_price, 2)
    if cost > portfolio["cash"]:
        print(f"Not enough cash (${portfolio['cash']:.2f}) for {ticker} (${cost:.2f}). Skipping.")
        return

    portfolio["cash"] -= cost
    portfolio["positions"].append({
        "ticker": ticker.upper(),
        "entry_date": spike_date,
        "entry_price": round(entry_price, 4),
        "shares": shares,
        "cost_basis": cost,
        "spike_zscore": spike_score,
        "added_at": datetime.now(tz=timezone.utc).isoformat(),
    })
    save_portfolio(portfolio, path)
    print(f"Added {shares} shares of {ticker} @ ${entry_price:.2f} (cost ${cost:.2f})")


def remove_position(ticker: str, path: str = PORTFOLIO_FILE):
    portfolio = load_portfolio(path)
    before = len(portfolio["positions"])
    portfolio["positions"] = [p for p in portfolio["positions"] if p["ticker"] != ticker.upper()]
    if len(portfolio["positions"]) < before:
        save_portfolio(portfolio, path)
        print(f"Removed all positions for {ticker}")
    else:
        print(f"No position found for {ticker}")


def get_performance(path: str = PORTFOLIO_FILE) -> pd.DataFrame:
    """Return a DataFrame of all positions with current P&L."""
    portfolio = load_portfolio(path)
    rows = []
    for p in portfolio["positions"]:
        current = get_current_price(p["ticker"])
        if current is None:
            current = p["entry_price"]
        gain = current - p["entry_price"]
        pct = (gain / p["entry_price"]) * 100
        market_val = round(current * p["shares"], 2)
        rows.append({
            "Ticker": p["ticker"],
            "Entry Date": p["entry_date"],
            "Entry $": p["entry_price"],
            "Current $": round(current, 2),
            "Shares": p["shares"],
            "Cost": p["cost_basis"],
            "Value": market_val,
            "Gain $": round(gain * p["shares"], 2),
            "Gain %": round(pct, 1),
            "Z-Score": p.get("spike_zscore", "—"),
        })
    df = pd.DataFrame(rows) if rows else pd.DataFrame()
    return df, portfolio["cash"]
