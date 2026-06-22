"""
Rich terminal dashboard: shows current spikes, portfolio performance,
and mention history for individual tickers.
"""

from datetime import datetime, timezone

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.columns import Columns
from rich import box

from spike_detector import detect_spikes, mention_history
from portfolio import get_performance, load_portfolio

console = Console()


def _color_pct(val: float) -> str:
    if val == float("inf"):
        return "[bold cyan]∞%[/]"
    color = "green" if val >= 0 else "red"
    return f"[{color}]{val:+.1f}%[/]"


def _color_zscore(z: float) -> str:
    if z == float("inf"):
        return "[bold magenta]∞[/]"
    if z >= 4:
        return f"[bold red]{z:.1f}[/]"
    if z >= 2.5:
        return f"[yellow]{z:.1f}[/]"
    return f"{z:.1f}"


def show_spikes(data_dir: str = "data"):
    spikes = detect_spikes(data_dir=data_dir)

    table = Table(
        title="[bold]Reddit Spike Alerts[/bold]",
        box=box.ROUNDED,
        show_header=True,
        header_style="bold cyan",
    )
    table.add_column("Ticker", style="bold white", width=8)
    table.add_column("Today", justify="right", width=8)
    table.add_column("Baseline", justify="right", width=10)
    table.add_column("Z-Score", justify="right", width=9)
    table.add_column("% Spike", justify="right", width=10)
    table.add_column("Date", width=12)

    if not spikes:
        table.add_row("[dim]No spikes detected today[/dim]", "", "", "", "", "")
    else:
        for s in spikes:
            table.add_row(
                f"[bold yellow]{s['ticker']}[/bold yellow]",
                str(s["today_mentions"]),
                f"{s['baseline_mean']:.1f} ± {s['baseline_std']:.1f}",
                _color_zscore(s["zscore"]),
                _color_pct(s["pct_increase"]) if s["pct_increase"] != float("inf") else "[bold cyan]new[/]",
                s["spike_date"],
            )

    console.print(table)
    return spikes


def show_portfolio(portfolio_path: str = "data/portfolio.json"):
    df, cash = get_performance(portfolio_path)

    table = Table(
        title="[bold]Reddit Portfolio[/bold]",
        box=box.ROUNDED,
        show_header=True,
        header_style="bold magenta",
    )
    table.add_column("Ticker", style="bold white", width=8)
    table.add_column("Entry Date", width=12)
    table.add_column("Entry $", justify="right", width=10)
    table.add_column("Current $", justify="right", width=10)
    table.add_column("Shares", justify="right", width=8)
    table.add_column("Cost", justify="right", width=10)
    table.add_column("Value", justify="right", width=10)
    table.add_column("Gain $", justify="right", width=10)
    table.add_column("Gain %", justify="right", width=10)
    table.add_column("Z at Entry", justify="right", width=10)

    if df.empty:
        table.add_row("[dim]No positions yet[/dim]", *[""] * 9)
    else:
        total_cost = 0
        total_value = 0
        total_gain = 0
        for _, row in df.iterrows():
            table.add_row(
                f"[bold yellow]{row['Ticker']}[/bold yellow]",
                str(row["Entry Date"]),
                f"${row['Entry $']:.2f}",
                f"${row['Current $']:.2f}",
                str(row["Shares"]),
                f"${row['Cost']:.2f}",
                f"${row['Value']:.2f}",
                f"${row['Gain $']:+.2f}",
                _color_pct(row["Gain %"]),
                str(row["Z-Score"]),
            )
            total_cost += row["Cost"]
            total_value += row["Value"]
            total_gain += row["Gain $"]

        if len(df) > 1:
            total_pct = ((total_value - total_cost) / total_cost * 100) if total_cost else 0
            table.add_section()
            table.add_row(
                "[bold]TOTAL[/bold]", "", "", "", "",
                f"[bold]${total_cost:.2f}[/bold]",
                f"[bold]${total_value:.2f}[/bold]",
                f"[bold]${total_gain:+.2f}[/bold]",
                _color_pct(total_pct),
                "",
            )

    console.print(table)
    console.print(f"  [dim]Cash on hand: [bold]${cash:,.2f}[/bold][/dim]\n")


def show_ticker_history(ticker: str, data_dir: str = "data", days: int = 30):
    hist = mention_history(ticker, data_dir=data_dir, days=days)
    if hist.empty:
        console.print(f"[dim]No mention history for {ticker}[/dim]")
        return

    table = Table(
        title=f"[bold]{ticker} — Mention History ({days}d)[/bold]",
        box=box.SIMPLE,
        show_header=True,
        header_style="bold cyan",
    )
    table.add_column("Date", width=12)
    table.add_column("Mentions", justify="right", width=10)
    table.add_column("Bar", width=40)

    max_val = hist["mentions"].max()
    for _, row in hist.iterrows():
        bar_len = int((row["mentions"] / max_val) * 36) if max_val else 0
        bar = "█" * bar_len
        color = "green" if row["mentions"] > hist["mentions"].mean() * 1.5 else "white"
        table.add_row(str(row["date"])[:10], str(int(row["mentions"])), f"[{color}]{bar}[/]")

    console.print(table)
