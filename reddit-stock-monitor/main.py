#!/usr/bin/env python3
"""
Reddit Stock Monitor — CLI entry point.

Usage:
  python main.py scrape              # Pull fresh data from Reddit
  python main.py spikes              # Show today's spike alerts
  python main.py portfolio           # Show portfolio performance
  python main.py buy TICKER DATE     # Add position (date: YYYY-MM-DD)
  python main.py sell TICKER         # Remove position
  python main.py history TICKER      # Mention history chart for a ticker
  python main.py backtest            # Replay article signals vs S&P 500
  python main.py run                 # Scrape + show spikes + portfolio
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from rich.console import Console

console = Console()

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
PORTFOLIO_PATH = os.path.join(DATA_DIR, "portfolio.json")


def cmd_scrape():
    from scraper import run_scrape
    console.rule("[bold cyan]Scraping Reddit[/bold cyan]")
    run_scrape(data_dir=DATA_DIR)


def cmd_spikes():
    from dashboard import show_spikes
    console.rule("[bold yellow]Spike Detection[/bold yellow]")
    return show_spikes(data_dir=DATA_DIR)


def cmd_portfolio():
    from dashboard import show_portfolio
    console.rule("[bold magenta]Portfolio[/bold magenta]")
    show_portfolio(portfolio_path=PORTFOLIO_PATH)


def cmd_buy(ticker: str, spike_date: str, zscore: float = 0.0):
    from portfolio import add_position
    add_position(
        ticker=ticker,
        spike_date=spike_date,
        spike_score=zscore,
        path=PORTFOLIO_PATH,
    )


def cmd_sell(ticker: str):
    from portfolio import remove_position
    remove_position(ticker=ticker, path=PORTFOLIO_PATH)


def cmd_history(ticker: str):
    from dashboard import show_ticker_history
    show_ticker_history(ticker, data_dir=DATA_DIR)


def cmd_run():
    """Full pipeline: scrape → detect spikes → auto-buy → show portfolio."""
    from portfolio import add_position

    cmd_scrape()
    spikes = cmd_spikes()

    if spikes:
        console.print("\n[bold]Auto-buying top spike signals...[/bold]")
        for spike in spikes[:5]:  # top 5 signals
            add_position(
                ticker=spike["ticker"],
                spike_date=spike["spike_date"],
                spike_score=spike["zscore"],
                alloc_per_signal=1000.0,
                path=PORTFOLIO_PATH,
            )

    cmd_portfolio()


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        console.print(__doc__)
        return

    cmd = args[0].lower()

    if cmd == "scrape":
        cmd_scrape()
    elif cmd == "spikes":
        cmd_spikes()
    elif cmd == "portfolio":
        cmd_portfolio()
    elif cmd == "buy":
        if len(args) < 3:
            console.print("[red]Usage: python main.py buy TICKER YYYY-MM-DD [zscore][/red]")
            sys.exit(1)
        zscore = float(args[3]) if len(args) > 3 else 0.0
        cmd_buy(args[1].upper(), args[2], zscore)
    elif cmd == "sell":
        if len(args) < 2:
            console.print("[red]Usage: python main.py sell TICKER[/red]")
            sys.exit(1)
        cmd_sell(args[1].upper())
    elif cmd == "history":
        if len(args) < 2:
            console.print("[red]Usage: python main.py history TICKER[/red]")
            sys.exit(1)
        cmd_history(args[1].upper())
    elif cmd == "backtest":
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))
        from backtest import run_backtest
        run_backtest()
    elif cmd == "run":
        cmd_run()
    else:
        console.print(f"[red]Unknown command: {cmd}[/red]")
        console.print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
