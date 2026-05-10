#!/usr/bin/env python3
"""
Fetch 5-year historical daily OHLCV data for A-share or HK stocks.
Supports incremental updates: only fetches new data since last cached date.

Cache structure:
  cache/<SYMBOL>.csv          — price data
  cache/<SYMBOL>_summary.json — metadata (last_updated, rows, etc.)

If cache exists and is recent (same-day or within lookback), only fetch incremental rows.
If no update needed (market closed, data already up-to-date), return cached data directly.
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta

import akshare as ak
import pandas as pd


CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cache")

# ──── Cache limits ────
CACHE_MAX_AGE_DAYS = 30      # Cache files older than 30 days are expired
CACHE_MAX_SIZE_MB = 200      # Total cache directory max size in MB
CACHE_MAX_FILES = 50         # Max number of cached stock entries (each = csv + json)


def ensure_cache_dir():
    os.makedirs(CACHE_DIR, exist_ok=True)
    cleanup_cache()


def get_cache_size_mb() -> float:
    """Get total cache directory size in MB."""
    total = 0
    if not os.path.exists(CACHE_DIR):
        return 0
    for f in os.listdir(CACHE_DIR):
        fp = os.path.join(CACHE_DIR, f)
        if os.path.isfile(fp):
            total += os.path.getsize(fp)
    return total / (1024 * 1024)


def get_cache_entries() -> list:
    """Get list of cached stock entries sorted by last_updated (oldest first)."""
    entries = []
    if not os.path.exists(CACHE_DIR):
        return entries
    for f in os.listdir(CACHE_DIR):
        if f.endswith("_summary.json"):
            fp = os.path.join(CACHE_DIR, f)
            try:
                with open(fp, "r") as fh:
                    data = json.load(fh)
                entries.append({
                    "symbol": data.get("symbol", ""),
                    "summary_path": fp,
                    "data_path": os.path.join(CACHE_DIR, f.replace("_summary.json", ".csv")),
                    "last_updated_ts": data.get("last_updated_ts", 0),
                    "last_updated": data.get("last_updated", "unknown"),
                })
            except Exception:
                pass
    entries.sort(key=lambda x: x["last_updated_ts"])
    return entries


def cleanup_cache():
    """
    Clean up cache based on three rules:
    1. Delete files older than CACHE_MAX_AGE_DAYS
    2. If total size > CACHE_MAX_SIZE_MB, delete oldest entries until under limit
    3. If number of entries > CACHE_MAX_FILES, delete oldest entries
    """
    if not os.path.exists(CACHE_DIR):
        return

    now = time.time()
    max_age_seconds = CACHE_MAX_AGE_DAYS * 86400
    cleaned = []

    # Rule 1: Delete expired files (by individual file mtime)
    for f in os.listdir(CACHE_DIR):
        fp = os.path.join(CACHE_DIR, f)
        if os.path.isfile(fp):
            file_age = now - os.path.getmtime(fp)
            if file_age > max_age_seconds:
                os.remove(fp)
                cleaned.append(f)

    # Rule 2 & 3: Enforce size and file count limits
    entries = get_cache_entries()
    current_size = get_cache_size_mb()

    while entries and (current_size > CACHE_MAX_SIZE_MB or len(entries) > CACHE_MAX_FILES):
        oldest = entries.pop(0)  # Remove oldest entry
        # Delete both CSV and JSON
        for path_key in ("data_path", "summary_path"):
            p = oldest.get(path_key, "")
            if p and os.path.exists(p):
                file_size = os.path.getsize(p) / (1024 * 1024)
                os.remove(p)
                current_size -= file_size
                cleaned.append(os.path.basename(p))

    if cleaned:
        print(f"  🧹 Cache cleanup: removed {len(cleaned)} file(s) "
              f"(size now {get_cache_size_mb():.1f}MB, {len(get_cache_entries())} entries)")


def cache_path(symbol: str) -> str:
    safe = symbol.replace(".", "_")
    return os.path.join(CACHE_DIR, f"{safe}.csv")


def cache_summary_path(symbol: str) -> str:
    safe = symbol.replace(".", "_")
    return os.path.join(CACHE_DIR, f"{safe}_summary.json")


def detect_market(symbol: str) -> str:
    if symbol.endswith(".HK") or symbol.endswith(".hk"):
        return "hk"
    return "a"


def normalize_a_share(symbol: str) -> str:
    code = symbol.upper()
    if "." in code:
        prefix_code, exchange = code.split(".", 1)
        exchange = exchange.upper()
        if exchange == "SH":
            return f"sh{prefix_code}"
        elif exchange == "SZ":
            return f"sz{prefix_code}"
        elif exchange == "BJ":
            return f"bj{prefix_code}"
        return prefix_code.lower()
    if code.startswith("6"):
        return f"sh{code}"
    elif code.startswith("0") or code.startswith("3"):
        return f"sz{code}"
    elif code.startswith("8") or code.startswith("4"):
        return f"bj{code}"
    return code.lower()


def normalize_hk(symbol: str) -> str:
    code = symbol.upper().replace(".HK", "").replace(".hk", "")
    return code.zfill(5)


def load_cache(symbol: str) -> tuple:
    """Load cached price data and summary. Returns (df, summary_dict) or (None, None)."""
    cp = cache_path(symbol)
    sp = cache_summary_path(symbol)
    if os.path.exists(cp) and os.path.exists(sp):
        df = pd.read_csv(cp, parse_dates=["date"])
        with open(sp, "r") as f:
            summary = json.load(f)
        return df, summary
    return None, None


def save_cache(symbol: str, df: pd.DataFrame, market: str) -> dict:
    """Save price data and summary to cache."""
    cp = cache_path(symbol)
    sp = cache_summary_path(symbol)
    df.to_csv(cp, index=False)

    summary = {
        "symbol": symbol,
        "market": market,
        "start_date": df["date"].iloc[0].strftime("%Y-%m-%d"),
        "end_date": df["date"].iloc[-1].strftime("%Y-%m-%d"),
        "rows": len(df),
        "start_price": float(df["close"].iloc[0]),
        "end_price": float(df["close"].iloc[-1]),
        "data_path": cp,
        "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "last_updated_ts": int(time.time()),
    }
    with open(sp, "w") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    return summary


def is_market_open_now(market: str) -> bool:
    """Check if market might be open right now (rough heuristic)."""
    now = datetime.now()
    weekday = now.weekday()
    if weekday >= 5:  # weekend
        return False
    hour = now.hour
    if market == "a":
        return 9 <= hour < 15
    elif market == "hk":
        return 9 <= hour < 16
    return False


def needs_update(symbol: str) -> tuple:
    """
    Check if cached data needs updating.
    Returns (needs_update: bool, reason: str, cached_df: DataFrame or None)
    
    Logic:
    - No cache → needs full fetch
    - Cache last_updated today and market closed → no update needed
    - Cache last_updated today and market still open → needs incremental
    - Cache older than today → needs incremental
    """
    df, summary = load_cache(symbol)
    if df is None:
        return True, "no_cache", None
    
    market = summary.get("market", "a")
    last_updated_str = summary.get("last_updated", "")
    cached_end = summary.get("end_date", "")
    today = datetime.now().strftime("%Y-%m-%d")
    
    # Cache is from today
    if last_updated_str.startswith(today):
        if not is_market_open_now(market):
            return False, f"cache_current (data up to {cached_end})", df
        else:
            return True, f"market_still_open (cache up to {cached_end})", df
    
    # Cache is older — need incremental update
    return True, f"cache_stale (last: {cached_end})", df


# ──── Data fetchers ────

def fetch_a_share(symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
    ak_code = normalize_a_share(symbol)
    print(f"  Fetching A-share: {ak_code} ({start_date} ~ {end_date})")

    try:
        df = ak.stock_zh_a_daily(symbol=ak_code, start_date=start_date, end_date=end_date, adjust="qfq")
    except Exception as e:
        print(f"  Sina source failed ({e}), trying eastmoney...")
        try:
            df = ak.stock_zh_a_hist(symbol=ak_code, period="daily", start_date=start_date, end_date=end_date, adjust="qfq")
            if df is not None and not df.empty:
                df = df.rename(columns={"日期": "date", "开盘": "open", "收盘": "close", "最高": "high", "最低": "low"})
        except Exception:
            pass

    if df is None or df.empty:
        raise ValueError(f"No data returned for {symbol}")

    col_map = {c: c.lower() for c in df.columns}
    df = df.rename(columns=col_map)
    if "date" not in df.columns:
        df = df.rename(columns={"日期": "date", "开盘": "open", "收盘": "close", "最高": "high", "最低": "low"})
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)
    keep = [c for c in ["date", "open", "close", "high", "low"] if c in df.columns]
    return df[keep]


def fetch_hk(symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
    hk_code = normalize_hk(symbol)
    print(f"  Fetching HK stock: {hk_code} ({start_date} ~ {end_date})")

    # Primary: AKShare stock_hk_daily (returns full history, we filter)
    try:
        df = ak.stock_hk_daily(symbol=hk_code, adjust="qfq")
        if df is not None and not df.empty:
            df["date"] = pd.to_datetime(df["date"])
            start_dt = pd.to_datetime(start_date)
            end_dt = pd.to_datetime(end_date)
            df = df[(df["date"] >= start_dt) & (df["date"] <= end_dt)]
            df = df.sort_values("date").reset_index(drop=True)
            if not df.empty:
                return df[["date", "open", "close", "high", "low"]]
    except Exception as e:
        print(f"  Sina HK source failed: {e}")

    # Fallback: eastmoney
    try:
        df = ak.stock_hk_hist(symbol=hk_code, period="daily", start_date=start_date, end_date=end_date, adjust="qfq")
        if df is not None and not df.empty:
            df = df.rename(columns={"日期": "date", "开盘": "open", "收盘": "close", "最高": "high", "最低": "low"})
            df["date"] = pd.to_datetime(df["date"])
            return df.sort_values("date").reset_index(drop=True)[["date", "open", "close", "high", "low"]]
    except Exception as e:
        print(f"  EM source failed: {e}")

    # Fallback: yfinance
    try:
        import yfinance as yf
        yf_symbol = f"{int(hk_code)}.HK"
        ticker = yf.Ticker(yf_symbol)
        df = ticker.history(start=start_date, end=end_date, auto_adjust=True)
        if df is not None and not df.empty:
            df = df.reset_index().rename(columns={"Date": "date", "Open": "open", "Close": "close", "High": "high", "Low": "low"})
            df["date"] = pd.to_datetime(df["date"])
            return df[["date", "open", "close", "high", "low"]]
    except Exception as e:
        print(f"  yfinance failed: {e}")

    raise ValueError(f"Could not fetch HK data for {symbol}")


def fetch_index(symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
    try:
        if symbol in ("000300", "000300.SH", "sh000300"):
            df = ak.stock_zh_index_daily(symbol="sh000300")
        elif symbol in ("HSI", "hangseng", "^HSI"):
            df = ak.stock_hk_index_daily_sina(symbol="HSI")
        else:
            return pd.DataFrame()

        df["date"] = pd.to_datetime(df["date"])
        start_dt = pd.to_datetime(start_date)
        end_dt = pd.to_datetime(end_date)
        df = df[(df["date"] >= start_dt) & (df["date"] <= end_dt)]
        return df.sort_values("date").reset_index(drop=True)[["date", "close"]]
    except Exception as e:
        print(f"  Warning: index fetch failed ({e})")
        return pd.DataFrame()


# ──── Incremental update logic ────

def incremental_update(symbol: str, cached_df: pd.DataFrame, market: str) -> pd.DataFrame:
    """
    Fetch only new data since the last cached date, then merge.
    Returns the merged DataFrame.
    """
    last_date = cached_df["date"].max()
    today = datetime.now()
    
    # Start from the day after last cached date
    next_day = (last_date + timedelta(days=1)).strftime("%Y%m%d")
    end_date = today.strftime("%Y%m%d")
    
    # If next_day > end_date, no new data to fetch
    if next_day > end_date:
        print(f"  No new days to fetch (cache up to {last_date.strftime('%Y-%m-%d')})")
        return cached_df
    
    print(f"  Incremental fetch: {next_day} ~ {end_date}")
    
    try:
        if market == "hk":
            new_df = fetch_hk(symbol, next_day, end_date)
        else:
            new_df = fetch_a_share(symbol, next_day, end_date)
    except Exception as e:
        print(f"  Incremental fetch failed ({e}), using cache as-is")
        return cached_df
    
    if new_df.empty:
        print(f"  No new data returned, cache unchanged")
        return cached_df
    
    # Merge: remove any overlapping dates (in case of qfq adjustments), keep new data
    merged = pd.concat([cached_df, new_df], ignore_index=True)
    merged = merged.drop_duplicates(subset=["date"], keep="last")
    merged = merged.sort_values("date").reset_index(drop=True)
    
    added = len(merged) - len(cached_df)
    print(f"  Merged: {len(cached_df)} cached + {added} new rows = {len(merged)} total")
    
    return merged


# ──── Main ────

def main():
    parser = argparse.ArgumentParser(description="Fetch stock historical data with incremental updates")
    parser.add_argument("symbol", help="Stock symbol (e.g. 600519.SH, 0700.HK)")
    parser.add_argument("--years", type=int, default=5, help="Years of history (for initial fetch)")
    parser.add_argument("--start", help="Start date YYYYMMDD")
    parser.add_argument("--end", help="End date YYYYMMDD")
    parser.add_argument("--force", action="store_true", help="Force full re-fetch, ignore cache")
    parser.add_argument("--output", help="Output CSV path")
    args = parser.parse_args()

    ensure_cache_dir()

    end_date = args.end or datetime.now().strftime("%Y%m%d")
    if args.start:
        start_date = args.start
    else:
        start_dt = datetime.now() - timedelta(days=args.years * 365)
        start_date = start_dt.strftime("%Y%m%d")

    market = detect_market(args.symbol)

    if args.force:
        # Force full fetch
        print(f"  Force mode: full fetch")
        if market == "hk":
            df = fetch_hk(args.symbol, start_date, end_date)
        else:
            df = fetch_a_share(args.symbol, start_date, end_date)
        summary = save_cache(args.symbol, df, market)
        print(f"  Fetched & cached: {len(df)} rows")
    else:
        # Check if cache exists and is current
        update_needed, reason, cached_df = needs_update(args.symbol)
        
        if not update_needed:
            # Cache is current, use directly
            df = cached_df
            print(f"  ✅ Cache hit: {reason}")
            print(f"  Using cached data: {len(df)} rows")
            summary_path = cache_summary_path(args.symbol)
            with open(summary_path, "r") as f:
                summary = json.load(f)
        elif cached_df is not None:
            # Cache exists but needs incremental update
            print(f"  🔄 Cache needs update: {reason}")
            df = incremental_update(args.symbol, cached_df, market)
            
            # Check if user requested a longer lookback than cached
            cached_start = df["date"].min()
            requested_start = pd.to_datetime(start_date)
            if requested_start < cached_start:
                print(f"  Extending lookback: need data from {requested_start.strftime('%Y-%m-%d')}")
                try:
                    if market == "hk":
                        older = fetch_hk(args.symbol, start_date, (cached_start - timedelta(days=1)).strftime("%Y%m%d"))
                    else:
                        older = fetch_a_share(args.symbol, start_date, (cached_start - timedelta(days=1)).strftime("%Y%m%d"))
                    if not older.empty:
                        df = pd.concat([older, df], ignore_index=True)
                        df = df.drop_duplicates(subset=["date"], keep="last")
                        df = df.sort_values("date").reset_index(drop=True)
                        print(f"  Extended: added {len(older)} older rows, total {len(df)}")
                except Exception as e:
                    print(f"  Lookback extension failed: {e}")
            
            summary = save_cache(args.symbol, df, market)
        else:
            # No cache at all, full fetch
            print(f"  📥 No cache, full fetch: {reason}")
            if market == "hk":
                df = fetch_hk(args.symbol, start_date, end_date)
            else:
                df = fetch_a_share(args.symbol, start_date, end_date)
            summary = save_cache(args.symbol, df, market)
            print(f"  Fetched & cached: {len(df)} rows")

    # Output
    output_path = args.output or cache_path(args.symbol)
    if output_path != cache_path(args.symbol):
        df.to_csv(output_path, index=False)

    # Print summary
    print(f"\n{'='*50}")
    print(f"Symbol: {args.symbol}")
    print(f"Market: {'HK' if market == 'hk' else 'A-share'}")
    print(f"Period: {df['date'].iloc[0].strftime('%Y-%m-%d')} ~ {df['date'].iloc[-1].strftime('%Y-%m-%d')}")
    print(f"Rows: {len(df)}")
    print(f"Start price: {df['close'].iloc[0]:.2f}")
    print(f"End price: {df['close'].iloc[-1]:.2f}")
    print(f"Cache: {cache_path(args.symbol)}")
    print(f"Updated: {summary.get('last_updated', 'N/A')}")

    # Cache stats
    cache_size = get_cache_size_mb()
    cache_entries = len(get_cache_entries())
    print(f"Cache stats: {cache_size:.1f}MB / {CACHE_MAX_SIZE_MB}MB, "
          f"{cache_entries} stocks / {CACHE_MAX_FILES} max, "
          f"TTL: {CACHE_MAX_AGE_DAYS} days")

    summary["data_path"] = cache_path(args.symbol)
    json_path = cache_summary_path(args.symbol)
    with open(json_path, "w") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print(f"\nSummary: {json_path}")


if __name__ == "__main__":
    main()
