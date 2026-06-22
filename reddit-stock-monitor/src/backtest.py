"""
Backtest: given a list of (ticker, first_spike_date, entry_price) pairs,
compute returns vs S&P 500 over the same period.

Based on the AltIndex article methodology:
- Equal-weight each position at its first spike date
- Compare to SPY over the same window
"""

from datetime import datetime, date
import yfinance as yf
import pandas as pd
from rich.console import Console
from rich.table import Table
from rich import box

console = Console()

# The 7 Reddit-flagged winners from the article (as a starting example dataset)
ARTICLE_SIGNALS = [
    {"ticker": "MU",   "first_spike": "2025-06-21", "entry_price": 122},
    {"ticker": "SNDK", "first_spike": "2026-01-03", "entry_price": 255},
    {"ticker": "BE",   "first_spike": "2025-10-28", "entry_price": 126},
    {"ticker": "WDC",  "first_spike": "2025-10-31", "entry_price": 140},
    {"ticker": "PL",   "first_spike": "2025-10-09", "entry_price": 15.18},
    {"ticker": "ONDS", "first_spike": "2025-08-17", "entry_price": 3.82},
    {"ticker": "AAOI", "first_spike": "2026-03-11", "entry_price": 109},
]


def get_price(ticker: str, on_date: str) -> float | None:
    try:
        hist = yf.download(ticker, start=on_date, period="5d", auto_adjust=True, progress=False)
        if hist.empty:
            return None
        return float(hist["Close"].iloc[0])
    except Exception:
        return None


def get_current_price(ticker: str) -> float | None:
    try:
        return float(yf.Ticker(ticker).fast_info.last_price)
    except Exception:
        return None


def run_backtest(signals: list[dict] | None = None):
    signals = signals or ARTICLE_SIGNALS
    console.rule("[bold]Backtest: Reddit Signals vs S&P 500[/bold]")

    table = Table(box=box.ROUNDED, header_style="bold cyan")
    table.add_column("Ticker", style="bold yellow", width=8)
    table.add_column("Entry Date", width=12)
    table.add_column("Entry $", justify="right", width=10)
    table.add_column("Current $", justify="right", width=10)
    table.add_column("Return", justify="right", width=10)
    table.add_column("SPY Same Period", justify="right", width=16)
    table.add_column("Alpha", justify="right", width=10)

    returns = []
    for sig in signals:
        ticker = sig["ticker"]
        entry_date = sig["first_spike"]
        entry_price = sig.get("entry_price") or get_price(ticker, entry_date)
        if entry_price is None:
            console.print(f"[red]Could not get price for {ticker} on {entry_date}[/red]")
            continue

        current = get_current_price(ticker)
        if current is None:
            console.print(f"[red]Could not get current price for {ticker}[/red]")
            continue

        ret = (current - entry_price) / entry_price * 100

        # SPY over same window
        spy_entry = get_price("SPY", entry_date)
        spy_current = get_current_price("SPY")
        spy_ret = ((spy_current - spy_entry) / spy_entry * 100) if spy_entry and spy_current else None

        alpha = (ret - spy_ret) if spy_ret is not None else None

        def fmt_pct(v):
            if v is None:
                return "[dim]—[/dim]"
            color = "green" if v >= 0 else "red"
            return f"[{color}]{v:+.1f}%[/]"

        table.add_row(
            ticker,
            entry_date,
            f"${entry_price:.2f}",
            f"${current:.2f}",
            fmt_pct(ret),
            fmt_pct(spy_ret),
            fmt_pct(alpha),
        )
        returns.append(ret)

    if returns:
        avg = sum(returns) / len(returns)
        spy_now = get_current_price("SPY")
        # Approximate SPY baseline as equal-weight of entry dates
        table.add_section()
        table.add_row(
            "[bold]AVG[/bold]", "", "", "", f"[bold green]{avg:+.1f}%[/bold green]", "", ""
        )

    console.print(table)
    if returns:
        console.print(f"\n  Equal-weighted avg return: [bold green]{avg:.1f}%[/bold green]")
        console.print("  (Compare to S&P 500 ~17% per the article)\n")
