#!/usr/bin/env python3
"""
Stock investment backtest simulator.
Supports: lump-sum buy, DCA (定期定额), with dividend reinvestment.
Outputs: metrics JSON + matplotlib charts.
"""

import argparse
import json
import os
import sys
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd


def load_price_data(csv_path: str) -> pd.DataFrame:
    df = pd.read_csv(csv_path, parse_dates=["date"])
    df = df.sort_values("date").reset_index(drop=True)
    return df


def load_dividends(div_path: str, price_df: pd.DataFrame) -> pd.DataFrame:
    """Load and filter dividends within the price date range."""
    if not div_path or not os.path.exists(div_path):
        return pd.DataFrame(columns=["date", "dividend"])
    div_df = pd.read_csv(div_path, parse_dates=["date"])
    if div_df.empty:
        return div_df
    start = price_df["date"].min()
    end = price_df["date"].max()
    div_df = div_df[(div_df["date"] >= start) & (div_df["date"] <= end)]
    return div_df.sort_values("date").reset_index(drop=True)


def simulate_lump_sum(price_df: pd.DataFrame, div_df: pd.DataFrame,
                      buy_date: str, invest_amount: float = 100000,
                      dividend_reinvest: bool = True) -> dict:
    """One-time purchase simulation."""
    buy_dt = pd.to_datetime(buy_date)
    mask = price_df["date"] >= buy_dt
    df = price_df[mask].copy().reset_index(drop=True)
    if df.empty:
        return {"error": f"No data on or after {buy_date}"}

    buy_price = df["close"].iloc[0]
    shares = invest_amount / buy_price
    cash_dividends = 0.0
    actual_buy_date = df["date"].iloc[0]

    # Track portfolio value over time
    records = []
    div_idx = 0
    for _, row in df.iterrows():
        date = row["date"]
        price = row["close"]

        # Check for dividend on this date
        day_div = 0.0
        while div_idx < len(div_df) and div_df["date"].iloc[div_idx] <= date:
            if div_df["date"].iloc[div_idx] == date:
                day_div = div_df["dividend"].iloc[div_idx]
            div_idx += 1

        if day_div > 0:
            if dividend_reinvest:
                new_shares = (shares * day_div) / price
                shares += new_shares
            else:
                cash_dividends += shares * day_div

        portfolio_value = shares * price + (0 if dividend_reinvest else cash_dividends)
        records.append({
            "date": date,
            "price": price,
            "shares": shares,
            "portfolio_value": portfolio_value,
            "cumulative_dividends": cash_dividends,
        })

    result_df = pd.DataFrame(records)
    final_value = result_df["portfolio_value"].iloc[-1]
    total_return = (final_value - invest_amount) / invest_amount

    # Calculate max drawdown
    peak = result_df["portfolio_value"].expanding().max()
    drawdown = (result_df["portfolio_value"] - peak) / peak
    max_drawdown = drawdown.min()

    # Annualized return
    days = (result_df["date"].iloc[-1] - result_df["date"].iloc[0]).days
    years = days / 365.25
    annualized = (1 + total_return) ** (1 / years) - 1 if years > 0 else 0

    # Sharpe ratio (simplified, risk-free = 2%)
    daily_returns = result_df["portfolio_value"].pct_change().dropna()
    if len(daily_returns) > 1:
        sharpe = (daily_returns.mean() - 0.02/252) / daily_returns.std() * np.sqrt(252)
    else:
        sharpe = 0

    return {
        "strategy": "lump_sum",
        "buy_date": str(actual_buy_date.strftime("%Y-%m-%d")),
        "invest_amount": invest_amount,
        "buy_price": float(buy_price),
        "final_value": float(final_value),
        "total_return": float(total_return),
        "annualized_return": float(annualized),
        "max_drawdown": float(max_drawdown),
        "sharpe_ratio": float(sharpe),
        "total_dividends": float(cash_dividends),
        "years_held": float(years),
        "records": result_df.to_dict("records"),
    }


def simulate_dca(price_df: pd.DataFrame, div_df: pd.DataFrame,
                 start_date: str, end_date: str = None,
                 monthly_amount: float = 10000,
                 frequency: str = "monthly",
                 dividend_reinvest: bool = True) -> dict:
    """Dollar-cost averaging (定期定额) simulation."""
    start_dt = pd.to_datetime(start_date)
    end_dt = pd.to_datetime(end_date) if end_date else price_df["date"].max()

    mask = (price_df["date"] >= start_dt) & (price_df["date"] <= end_dt)
    df = price_df[mask].copy().reset_index(drop=True)
    if df.empty:
        return {"error": f"No data in range {start_date} ~ {end_date}"}

    total_invested = 0.0
    shares = 0.0
    cash_dividends = 0.0
    records = []

    # Determine buy dates (monthly: first trading day of each month)
    buy_dates = set()
    current = start_dt
    while current <= end_dt:
        buy_dates.add((current.year, current.month))
        if frequency == "monthly":
            current = pd.Timestamp(current.year, current.month, 1) + pd.DateOffset(months=1)
        elif frequency == "weekly":
            current += pd.Timedelta(weeks=1)
        else:
            current += pd.DateOffset(months=1)

    invested_months = set()
    div_idx = 0

    for _, row in df.iterrows():
        date = row["date"]
        price = row["close"]
        ym = (date.year, date.month)

        # Buy on first trading day of each month
        if ym in buy_dates and ym not in invested_months:
            new_shares = monthly_amount / price
            shares += new_shares
            total_invested += monthly_amount
            invested_months.add(ym)

        # Dividend
        day_div = 0.0
        while div_idx < len(div_df) and div_df["date"].iloc[div_idx] <= date:
            if div_df["date"].iloc[div_idx] == date:
                day_div = div_df["dividend"].iloc[div_idx]
            div_idx += 1

        if day_div > 0:
            if dividend_reinvest:
                new_shares = (shares * day_div) / price
                shares += new_shares
            else:
                cash_dividends += shares * day_div

        portfolio_value = shares * price + (0 if dividend_reinvest else cash_dividends)
        records.append({
            "date": date,
            "price": price,
            "shares": shares,
            "portfolio_value": portfolio_value,
            "total_invested": total_invested,
            "cumulative_dividends": cash_dividends,
        })

    result_df = pd.DataFrame(records)
    final_value = result_df["portfolio_value"].iloc[-1]
    total_return = (final_value - total_invested) / total_invested if total_invested > 0 else 0

    # Max drawdown
    peak = result_df["portfolio_value"].expanding().max()
    drawdown = (result_df["portfolio_value"] - peak) / peak
    max_drawdown = drawdown.min()

    # Annualized
    days = (result_df["date"].iloc[-1] - result_df["date"].iloc[0]).days
    years = days / 365.25
    annualized = (1 + total_return) ** (1 / years) - 1 if years > 0 and total_return > -1 else 0

    # Sharpe
    daily_returns = result_df["portfolio_value"].pct_change().dropna()
    if len(daily_returns) > 1:
        sharpe = (daily_returns.mean() - 0.02/252) / daily_returns.std() * np.sqrt(252)
    else:
        sharpe = 0

    # IRR (simplified: use final return as approximation)
    num_periods = len(invested_months)
    avg_holding_years = years / 2 if years > 0 else 0.5  # avg investment period

    return {
        "strategy": "dca",
        "start_date": str(df["date"].iloc[0].strftime("%Y-%m-%d")),
        "end_date": str(df["date"].iloc[-1].strftime("%Y-%m-%d")),
        "monthly_amount": monthly_amount,
        "frequency": frequency,
        "total_invested": float(total_invested),
        "final_value": float(final_value),
        "total_return": float(total_return),
        "annualized_return": float(annualized),
        "max_drawdown": float(max_drawdown),
        "sharpe_ratio": float(sharpe),
        "total_dividends": float(cash_dividends),
        "investment_periods": num_periods,
        "years_held": float(years),
        "records": result_df.to_dict("records"),
    }


def simulate_benchmark(price_df: pd.DataFrame, start_date: str, end_date: str = None,
                       invest_amount: float = 100000) -> pd.DataFrame:
    """Simple buy-and-hold benchmark (for index comparison)."""
    start_dt = pd.to_datetime(start_date)
    end_dt = pd.to_datetime(end_date) if end_date else price_df["date"].max()

    mask = (price_df["date"] >= start_dt) & (price_df["date"] <= end_dt)
    df = price_df[mask].copy().reset_index(drop=True)
    if df.empty or len(df) < 2:
        return pd.DataFrame()

    start_price = df["close"].iloc[0]
    df["benchmark_value"] = invest_amount * (df["close"] / start_price)
    return df[["date", "benchmark_value"]]


def generate_charts(results: list, benchmark_df: pd.DataFrame, output_dir: str, symbol: str):
    """Generate comparison charts."""
    os.makedirs(output_dir, exist_ok=True)
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    colors = {"lump_sum": "#2563EB", "dca": "#16A34A", "benchmark": "#9CA3AF"}

    # Chart 1: Portfolio value over time
    fig, ax = plt.subplots(figsize=(12, 6))
    for r in results:
        if "error" in r:
            continue
        recs = r["records"]
        dates = [rec["date"] if isinstance(rec["date"], str) else str(rec["date"])[:10] for rec in recs]
        values = [rec["portfolio_value"] for rec in recs]
        label = "Lump Sum" if r["strategy"] == "lump_sum" else "DCA"
        ax.plot(dates, values, label=label, color=colors.get(r["strategy"], "#000"), linewidth=1.5)

    if not benchmark_df.empty:
        bdates = [str(d)[:10] for d in benchmark_df["date"]]
        bvals = benchmark_df["benchmark_value"].tolist()
        ax.plot(bdates, bvals, label="Benchmark", color=colors["benchmark"], linewidth=1, linestyle="--")

    ax.set_title(f"Investment Simulation: {symbol}", fontsize=14, fontweight="bold")
    ax.set_xlabel("Date")
    ax.set_ylabel("Portfolio Value (CNY/HKD)")
    ax.legend()
    ax.grid(True, alpha=0.3)
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    fig.autofmt_xdate()
    plt.tight_layout()
    path1 = os.path.join(output_dir, f"{symbol.replace('.', '_')}_portfolio.png")
    fig.savefig(path1, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Chart: {path1}")

    # Chart 2: Drawdown
    fig, ax = plt.subplots(figsize=(12, 4))
    for r in results:
        if "error" in r:
            continue
        recs = r["records"]
        dates = [rec["date"] if isinstance(rec["date"], str) else str(rec["date"])[:10] for rec in recs]
        values = pd.Series([rec["portfolio_value"] for rec in recs])
        peak = values.expanding().max()
        dd = (values - peak) / peak * 100
        label = "Lump Sum" if r["strategy"] == "lump_sum" else "DCA"
        ax.fill_between(range(len(dd)), dd, 0, alpha=0.3, label=label)
        ax.plot(range(len(dd)), dd, linewidth=1)

    ax.set_title(f"Drawdown: {symbol}", fontsize=14, fontweight="bold")
    ax.set_ylabel("Drawdown (%)")
    ax.legend()
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    path2 = os.path.join(output_dir, f"{symbol.replace('.', '_')}_drawdown.png")
    fig.savefig(path2, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Chart: {path2}")

    # Chart 3: Monthly returns heatmap for each strategy
    for r in results:
        if "error" in r:
            continue
        recs = r["records"]
        if not recs:
            continue
        df = pd.DataFrame(recs)
        df["date"] = pd.to_datetime(df["date"])
        df["month"] = df["date"].dt.to_period("M")
        monthly = df.groupby("month").agg(
            first_val=("portfolio_value", "first"),
            last_val=("portfolio_value", "last")
        )
        monthly["return"] = (monthly["last_val"] / monthly["first_val"] - 1) * 100

        # Create year x month heatmap
        df_heat = pd.DataFrame({
            "year": [p.year for p in monthly.index],
            "month": [p.month for p in monthly.index],
            "return": monthly["return"].values
        })
        pivot = df_heat.pivot(index="year", columns="month", values="return")
        pivot.columns = [f"M{m}" for m in pivot.columns]

        fig, ax = plt.subplots(figsize=(12, max(3, len(pivot) * 0.8)))
        im = ax.imshow(pivot.values, cmap="RdYlGn", aspect="auto", vmin=-15, vmax=15)
        ax.set_xticks(range(len(pivot.columns)))
        ax.set_xticklabels(pivot.columns)
        ax.set_yticks(range(len(pivot.index)))
        ax.set_yticklabels(pivot.index)
        ax.set_title(f"Monthly Returns %: {r['strategy'].upper()} - {symbol}", fontsize=13, fontweight="bold")

        for i in range(len(pivot.index)):
            for j in range(len(pivot.columns)):
                val = pivot.values[i, j]
                if not np.isnan(val):
                    ax.text(j, i, f"{val:.1f}", ha="center", va="center", fontsize=8,
                            color="white" if abs(val) > 10 else "black")

        fig.colorbar(im, ax=ax, label="Return %")
        plt.tight_layout()
        label = r["strategy"]
        path3 = os.path.join(output_dir, f"{symbol.replace('.', '_')}_{label}_heatmap.png")
        fig.savefig(path3, dpi=150, bbox_inches="tight")
        plt.close(fig)
        print(f"  Chart: {path3}")

    return [path1, path2]


def get_result_cache_key(symbol: str, strategy: str, amount: float, monthly_amount: float,
                        buy_date: str, start_date: str, end_date: str, div_reinvest: bool,
                        data_end_date: str) -> str:
    """Generate a deterministic cache key for simulation results."""
    parts = [
        symbol, strategy, str(amount), str(monthly_amount),
        buy_date or "", start_date or "", end_date or "",
        str(div_reinvest), data_end_date
    ]
    return "|".join(parts)


def check_sim_cache(output_dir: str, symbol: str, cache_key: str) -> dict:
    """Check if simulation result already exists in output dir."""
    result_json = os.path.join(output_dir, f"{symbol.replace('.', '_')}_result.json")
    if not os.path.exists(result_json):
        return None
    try:
        with open(result_json, "r") as f:
            cached = json.load(f)
        if cached.get("cache_key") == cache_key:
            return cached
    except Exception:
        pass
    return None


def main():
    parser = argparse.ArgumentParser(description="Stock backtest simulator")
    parser.add_argument("--data", required=True, help="Price data CSV path")
    parser.add_argument("--dividends", default=None, help="Dividend data CSV path")
    parser.add_argument("--benchmark", default=None, help="Benchmark index data CSV path")
    parser.add_argument("--strategy", choices=["lump_sum", "dca", "both"], default="both")
    parser.add_argument("--buy-date", help="Lump sum buy date (YYYY-MM-DD)")
    parser.add_argument("--start-date", help="DCA start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", help="End date (YYYY-MM-DD)")
    parser.add_argument("--amount", type=float, default=100000, help="Lump sum amount")
    parser.add_argument("--monthly-amount", type=float, default=10000, help="DCA monthly amount")
    parser.add_argument("--no-dividend-reinvest", action="store_true", help="Don't reinvest dividends")
    parser.add_argument("--output-dir", default="/tmp/backtest_output", help="Output directory")
    parser.add_argument("--symbol", default="STOCK", help="Symbol for chart labels")
    parser.add_argument("--force", action="store_true", help="Force re-simulation, ignore cache")
    args = parser.parse_args()

    price_df = load_price_data(args.data)
    div_df = load_dividends(args.dividends, price_df)

    # Check simulation cache
    data_end_date = price_df["date"].iloc[-1].strftime("%Y-%m-%d")
    cache_key = get_result_cache_key(
        args.symbol, args.strategy, args.amount, args.monthly_amount,
        args.buy_date, args.start_date, args.end_date,
        not args.no_dividend_reinvest, data_end_date
    )

    if not args.force:
        cached_result = check_sim_cache(args.output_dir, args.symbol, cache_key)
        if cached_result:
            print(f"  ✅ Simulation cache hit! Same parameters, same data end date.")
            print(f"  Reusing previous result from: {args.output_dir}")
            for s in cached_result.get("strategies", []):
                print(f"  {s.get('strategy', '?')}: return={s.get('total_return', 0)*100:.2f}%")
            # Print the cached result path
            result_json = os.path.join(args.output_dir, f"{args.symbol.replace('.', '_')}_result.json")
            print(f"\nResults (cached): {result_json}")
            return

    print(f"Price data: {len(price_df)} rows")
    print(f"Dividends: {len(div_df)} records")
    print(f"Date range: {price_df['date'].iloc[0]} ~ {price_df['date'].iloc[-1]}")

    os.makedirs(args.output_dir, exist_ok=True)
    results = []

    # Lump sum
    if args.strategy in ("lump_sum", "both"):
        buy_date = args.buy_date or str(price_df["date"].iloc[0].strftime("%Y-%m-%d"))
        print(f"\n--- Lump Sum Simulation ---")
        print(f"  Buy date: {buy_date}, Amount: {args.amount:,.0f}")
        ls = simulate_lump_sum(price_df, div_df, buy_date, args.amount,
                               dividend_reinvest=not args.no_dividend_reinvest)
        if "error" not in ls:
            print(f"  Final value: {ls['final_value']:,.2f}")
            print(f"  Total return: {ls['total_return']*100:.2f}%")
            print(f"  Annualized: {ls['annualized_return']*100:.2f}%")
            print(f"  Max drawdown: {ls['max_drawdown']*100:.2f}%")
            print(f"  Sharpe: {ls['sharpe_ratio']:.2f}")
        results.append(ls)

    # DCA
    if args.strategy in ("dca", "both"):
        start_date = args.start_date or str(price_df["date"].iloc[0].strftime("%Y-%m-%d"))
        print(f"\n--- DCA Simulation ---")
        print(f"  Start: {start_date}, Monthly: {args.monthly_amount:,.0f}")
        dca = simulate_dca(price_df, div_df, start_date, args.end_date,
                           args.monthly_amount, dividend_reinvest=not args.no_dividend_reinvest)
        if "error" not in dca:
            print(f"  Total invested: {dca['total_invested']:,.2f}")
            print(f"  Final value: {dca['final_value']:,.2f}")
            print(f"  Total return: {dca['total_return']*100:.2f}%")
            print(f"  Annualized: {dca['annualized_return']*100:.2f}%")
            print(f"  Max drawdown: {dca['max_drawdown']*100:.2f}%")
            print(f"  Sharpe: {dca['sharpe_ratio']:.2f}")
        results.append(dca)

    # Benchmark
    benchmark_df = pd.DataFrame()
    if args.benchmark and os.path.exists(args.benchmark):
        bench_df = load_price_data(args.benchmark)
        if not bench_df.empty:
            start = args.start_date or args.buy_date or str(price_df["date"].iloc[0].strftime("%Y-%m-%d"))
            benchmark_df = simulate_benchmark(bench_df, start, args.end_date, args.amount)

    # Generate charts
    chart_paths = generate_charts(results, benchmark_df, args.output_dir, args.symbol)

    # Save results JSON (without records to keep it small)
    summary_results = []
    for r in results:
        s = {k: v for k, v in r.items() if k != "records"}
        summary_results.append(s)

    result_json = {
        "symbol": args.symbol,
        "strategies": summary_results,
        "charts": chart_paths,
        "cache_key": cache_key,
        "simulated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    json_path = os.path.join(args.output_dir, f"{args.symbol.replace('.', '_')}_result.json")
    with open(json_path, "w") as f:
        json.dump(result_json, f, indent=2, ensure_ascii=False, default=str)
    print(f"\nResults: {json_path}")


if __name__ == "__main__":
    main()
