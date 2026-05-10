#!/usr/bin/env python3
"""
Batch process all CSI 300 stocks: fetch data, simulate, create Feishu docs.
Outputs one doc per stock + a master summary doc with all links.

Usage: python3 batch_csi300.py [--workers 3] [--limit 10] [--skip N]
"""

import argparse
import json
import os
import subprocess
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

import akshare as ak
import pandas as pd

SKILL_DIR = os.path.dirname(os.path.abspath(__file__))
FETCH_SCRIPT = os.path.join(SKILL_DIR, "fetch_data.py")
SIM_SCRIPT = os.path.join(SKILL_DIR, "simulate.py")
CACHE_DIR = os.path.join(SKILL_DIR, "..", "cache")

# Output tracking
RESULTS_FILE = os.path.join(SKILL_DIR, "..", "batch_results.json")
PROGRESS_FILE = os.path.join(SKILL_DIR, "..", "batch_progress.json")


def get_csi300_list() -> pd.DataFrame:
    """Fetch CSI 300 constituent stocks."""
    df = ak.index_stock_cons_csindex(symbol="000300")
    return df


def resolve_symbol(code: str, exchange: str) -> str:
    """Convert to standard symbol format: 600519.SH / 000001.SZ / 688981.SH"""
    code = code.strip()
    if "上海" in exchange:
        return f"{code}.SH"
    elif "深圳" in exchange:
        return f"{code}.SZ"
    else:
        # Fallback: guess by code prefix
        if code.startswith("6") or code.startswith("688"):
            return f"{code}.SH"
        else:
            return f"{code}.SZ"


def run_cmd(cmd: list, timeout: int = 120) -> tuple:
    """Run a command and return (success, stdout, stderr)."""
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout
        )
        return result.returncode == 0, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return False, "", "Timeout"
    except Exception as e:
        return False, "", str(e)


def process_stock(symbol: str, name: str, idx: int, total: int) -> dict:
    """Process a single stock: fetch → simulate → return results."""
    start_time = time.time()
    result = {
        "symbol": symbol,
        "name": name,
        "status": "pending",
        "error": None,
        "doc_id": None,
        "doc_url": None,
    }

    print(f"[{idx+1}/{total}] Processing {name} ({symbol})...")

    # Step 1: Fetch data
    ok, out, err = run_cmd(
        ["python3", FETCH_SCRIPT, symbol, "--years", "5"],
        timeout=90
    )
    if not ok:
        result["status"] = "fetch_failed"
        result["error"] = err[:200]
        print(f"  ❌ Fetch failed: {err[:100]}")
        return result

    # Step 2: Run simulation
    safe = symbol.replace(".", "_")
    output_dir = f"/tmp/backtest_batch/{safe}"
    os.makedirs(output_dir, exist_ok=True)

    ok, out, err = run_cmd(
        [
            "python3", SIM_SCRIPT,
            "--data", os.path.join(CACHE_DIR, f"{safe}.csv"),
            "--strategy", "both",
            "--amount", "100000",
            "--monthly-amount", "10000",
            "--symbol", symbol,
            "--output-dir", output_dir,
        ],
        timeout=60
    )
    if not ok:
        result["status"] = "sim_failed"
        result["error"] = err[:200]
        print(f"  ❌ Sim failed: {err[:100]}")
        return result

    # Step 3: Parse results
    result_json_path = os.path.join(output_dir, f"{safe}_result.json")
    if not os.path.exists(result_json_path):
        result["status"] = "no_result"
        result["error"] = "Result JSON not found"
        return result

    with open(result_json_path, "r") as f:
        sim_data = json.load(f)

    strategies = sim_data.get("strategies", [])
    lump = next((s for s in strategies if s["strategy"] == "lump_sum"), {})
    dca = next((s for s in strategies if s["strategy"] == "dca"), {})

    result["lump_sum"] = lump
    result["dca"] = dca
    result["charts"] = sim_data.get("charts", [])
    result["output_dir"] = output_dir
    result["status"] = "sim_done"

    elapsed = time.time() - start_time
    print(f"  ✅ Done ({elapsed:.1f}s) — Lump: {lump.get('total_return', 0)*100:.1f}% / DCA: {dca.get('total_return', 0)*100:.1f}%")

    return result


def main():
    parser = argparse.ArgumentParser(description="Batch process CSI 300 stocks")
    parser.add_argument("--workers", type=int, default=3, help="Parallel workers")
    parser.add_argument("--limit", type=int, default=0, help="Limit number of stocks (0=all)")
    parser.add_argument("--skip", type=int, default=0, help="Skip first N stocks")
    parser.add_argument("--resume", action="store_true", help="Resume from previous batch")
    args = parser.parse_args()

    print("=" * 60)
    print(f"CSI 300 Batch Backtest — {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 60)

    # Get stock list
    print("Fetching CSI 300 constituent list...")
    stocks_df = get_csi300_list()
    print(f"Total: {len(stocks_df)} stocks")

    # Build task list
    tasks = []
    for _, row in stocks_df.iterrows():
        code = str(row["成分券代码"]).strip()
        name = str(row["成分券名称"]).strip()
        exchange = str(row["交易所"]).strip()
        symbol = resolve_symbol(code, exchange)
        tasks.append((symbol, name))

    # Apply skip/limit
    if args.skip:
        tasks = tasks[args.skip:]
    if args.limit:
        tasks = tasks[:args.limit]

    print(f"Processing: {len(tasks)} stocks (skip={args.skip}, limit={args.limit})")

    # Resume support
    done_symbols = set()
    if args.resume and os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE, "r") as f:
            progress = json.load(f)
        done_symbols = {r["symbol"] for r in progress.get("results", []) if r["status"] == "sim_done"}
        print(f"Resume: {len(done_symbols)} already done, {len(tasks) - len(done_symbols)} remaining")

    results = []
    total = len(tasks)

    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {}
        for idx, (symbol, name) in enumerate(tasks):
            if symbol in done_symbols:
                continue
            f = executor.submit(process_stock, symbol, name, idx, total)
            futures[f] = (symbol, name)

        for f in as_completed(futures):
            result = f.result()
            results.append(result)

            # Save progress incrementally
            progress = {"last_updated": datetime.now().isoformat(), "results": results}
            with open(PROGRESS_FILE, "w") as pf:
                json.dump(progress, pf, ensure_ascii=False, indent=1)

    # Merge with previously done results if resuming
    if args.resume and os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE, "r") as f:
            old_progress = json.load(f)
        old_results = old_progress.get("results", [])
        old_by_symbol = {r["symbol"]: r for r in old_results}
        for r in results:
            old_by_symbol[r["symbol"]] = r
        results = list(old_by_symbol.values())

    # Save final results
    final = {
        "total": len(results),
        "sim_done": sum(1 for r in results if r["status"] == "sim_done"),
        "failed": sum(1 for r in results if r["status"] != "sim_done"),
        "last_updated": datetime.now().isoformat(),
        "results": results,
    }
    with open(RESULTS_FILE, "w") as f:
        json.dump(final, f, ensure_ascii=False, indent=1)

    print(f"\n{'='*60}")
    print(f"Batch complete: {final['sim_done']} success, {final['failed']} failed")
    print(f"Results saved to: {RESULTS_FILE}")
    print(f"Next step: Run doc generation script to create Feishu docs")


if __name__ == "__main__":
    main()
