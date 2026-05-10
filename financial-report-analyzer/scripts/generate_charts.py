#!/usr/bin/env python3
"""
财务分析图表生成器
用法: python3 generate_charts.py --data '<JSON>' --output-dir /tmp/company_charts --company '公司名'
"""

import argparse
import json
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

# 中文字体
plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'SimHei', 'WenQuanYi Micro Hei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False

# 商务配色
COLORS = {
    'blue': '#2563EB',
    'green': '#059669',
    'orange': '#D97706',
    'red': '#DC2626',
    'gray': '#6B7280',
    'light_blue': '#93C5FD',
    'light_green': '#6EE7B7',
    'bg': '#F9FAFB',
    'grid': '#E5E7EB',
}


def load_data(data_str: str) -> dict:
    """Load financial data from JSON string or file path."""
    if os.path.isfile(data_str):
        with open(data_str) as f:
            return json.load(f)
    return json.loads(data_str)


def fmt_billions(val, _):
    """Format y-axis as billions."""
    if abs(val) >= 1000:
        return f'{val/1000:.0f}k'
    return f'{val:.0f}'


def revenue_profit_chart(data: dict, output_dir: str, company: str):
    """Revenue vs Net Income dual-axis chart."""
    years = data['years']
    revenue = data['revenue']
    net_income = data['net_income']
    
    x = np.arange(len(years))
    width = 0.35
    
    fig, ax1 = plt.subplots(figsize=(12, 6))
    fig.patch.set_facecolor(COLORS['bg'])
    ax1.set_facecolor(COLORS['bg'])
    
    bars1 = ax1.bar(x - width/2, revenue, width, label='Revenue', color=COLORS['blue'], alpha=0.85, zorder=3)
    bars2 = ax1.bar(x + width/2, net_income, width, label='Net Income', color=COLORS['green'], alpha=0.85, zorder=3)
    
    # Add value labels on bars
    for bar in bars1:
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width()/2., h + max(revenue)*0.01, f'{h:.0f}',
                ha='center', va='bottom', fontsize=9, color=COLORS['blue'], fontweight='bold')
    for bar in bars2:
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width()/2., h + max(revenue)*0.01, f'{h:.0f}',
                ha='center', va='bottom', fontsize=9, color=COLORS['green'], fontweight='bold')
    
    # Growth rate line on second axis
    ax2 = ax1.twinx()
    rev_growth = [None] + [round((revenue[i] - revenue[i-1]) / revenue[i-1] * 100, 1) for i in range(1, len(revenue))]
    valid_x = [i for i, v in enumerate(rev_growth) if v is not None]
    valid_growth = [v for v in rev_growth if v is not None]
    ax2.plot(valid_x, valid_growth, 'o-', color=COLORS['orange'], linewidth=2, markersize=6, label='Revenue Growth %', zorder=4)
    ax2.set_ylabel('YoY Growth (%)', color=COLORS['orange'], fontsize=11)
    ax2.tick_params(axis='y', labelcolor=COLORS['orange'])
    
    ax1.set_xlabel('Year', fontsize=11)
    ax1.set_ylabel('Amount (100M CNY)', fontsize=11)
    ax1.set_title(f'{company} - Revenue & Net Income Trend', fontsize=14, fontweight='bold', pad=15)
    ax1.set_xticks(x)
    ax1.set_xticklabels(years)
    ax1.grid(axis='y', alpha=0.3, color=COLORS['grid'])
    
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc='upper left', framealpha=0.9)
    
    plt.tight_layout()
    path = os.path.join(output_dir, 'revenue_profit.png')
    fig.savefig(path, dpi=150, bbox_inches='tight', facecolor=COLORS['bg'])
    plt.close(fig)
    print(f'[OK] {path}')
    return path


def profitability_chart(data: dict, output_dir: str, company: str):
    """Profitability metrics line chart."""
    years = data['years']
    
    fig, ax = plt.subplots(figsize=(12, 6))
    fig.patch.set_facecolor(COLORS['bg'])
    ax.set_facecolor(COLORS['bg'])
    
    metrics = [
        ('gross_margin', 'Gross Margin %', COLORS['blue'], 'o'),
        ('net_margin', 'Net Margin %', COLORS['green'], 's'),
        ('roe', 'ROE %', COLORS['orange'], '^'),
    ]
    
    for key, label, color, marker in metrics:
        if key in data and data[key]:
            values = data[key]
            ax.plot(years[:len(values)], values, f'{marker}-', color=color, 
                   linewidth=2.5, markersize=7, label=label, zorder=3)
            for yr, v in zip(years[:len(values)], values):
                ax.annotate(f'{v:.1f}%', (yr, v), textcoords="offset points", 
                          xytext=(0, 10), ha='center', fontsize=8, color=color)
    
    ax.set_xlabel('Year', fontsize=11)
    ax.set_ylabel('Percentage (%)', fontsize=11)
    ax.set_title(f'{company} - Profitability Metrics', fontsize=14, fontweight='bold', pad=15)
    ax.legend(loc='best', framealpha=0.9)
    ax.grid(True, alpha=0.3, color=COLORS['grid'])
    
    plt.tight_layout()
    path = os.path.join(output_dir, 'profitability.png')
    fig.savefig(path, dpi=150, bbox_inches='tight', facecolor=COLORS['bg'])
    plt.close(fig)
    print(f'[OK] {path}')
    return path


def cashflow_chart(data: dict, output_dir: str, company: str):
    """Cash flow analysis chart."""
    years = data['years']
    
    fig, ax = plt.subplots(figsize=(12, 6))
    fig.patch.set_facecolor(COLORS['bg'])
    ax.set_facecolor(COLORS['bg'])
    
    x = np.arange(len(years))
    width = 0.35
    
    op_cf = data.get('operating_cf', [None]*len(years))
    free_cf = data.get('free_cf', [None]*len(years))
    
    # Filter out None values
    op_vals = [v if v is not None else 0 for v in op_cf]
    free_vals = [v if v is not None else 0 for v in free_cf]
    
    bars1 = ax.bar(x - width/2, op_vals, width, label='Operating CF', color=COLORS['blue'], alpha=0.8)
    bars2 = ax.bar(x + width/2, free_vals, width, label='Free CF', color=COLORS['green'], alpha=0.8)
    
    for bar in bars1:
        h = bar.get_height()
        if h != 0:
            ax.text(bar.get_x() + bar.get_width()/2., h + max(op_vals)*0.01, f'{h:.0f}',
                    ha='center', va='bottom', fontsize=8, color=COLORS['blue'])
    for bar in bars2:
        h = bar.get_height()
        if h != 0:
            ax.text(bar.get_x() + bar.get_width()/2., h + max(op_vals)*0.01, f'{h:.0f}',
                    ha='center', va='bottom', fontsize=8, color=COLORS['green'])
    
    # CF quality ratio line
    if 'net_income' in data:
        ni = data['net_income']
        cf_quality = [op_vals[i] / ni[i] if ni[i] and ni[i] != 0 and op_vals[i] else None 
                     for i in range(len(years))]
        valid_x = [i for i, v in enumerate(cf_quality) if v is not None]
        valid_q = [v for v in cf_quality if v is not None]
        if valid_q:
            ax2 = ax.twinx()
            ax2.plot(valid_x, valid_q, 'D-', color=COLORS['orange'], linewidth=2, 
                    markersize=5, label='CF/NI Ratio', zorder=4)
            ax2.axhline(y=1.0, color=COLORS['orange'], linestyle='--', alpha=0.4)
            ax2.set_ylabel('CF/NI Ratio', color=COLORS['orange'], fontsize=11)
            ax2.tick_params(axis='y', labelcolor=COLORS['orange'])
    
    ax.set_xlabel('Year', fontsize=11)
    ax.set_ylabel('Amount (100M CNY)', fontsize=11)
    ax.set_title(f'{company} - Cash Flow Analysis', fontsize=14, fontweight='bold', pad=15)
    ax.set_xticks(x)
    ax.set_xticklabels(years)
    ax.grid(axis='y', alpha=0.3, color=COLORS['grid'])
    
    lines1, labels1 = ax.get_legend_handles_labels()
    if 'net_income' in data:
        lines2, labels2 = ax2.get_legend_handles_labels()
        ax.legend(lines1 + lines2, labels1 + labels2, loc='upper left', framealpha=0.9)
    else:
        ax.legend(loc='upper left', framealpha=0.9)
    
    plt.tight_layout()
    path = os.path.join(output_dir, 'cashflow.png')
    fig.savefig(path, dpi=150, bbox_inches='tight', facecolor=COLORS['bg'])
    plt.close(fig)
    print(f'[OK] {path}')
    return path


def solvency_chart(data: dict, output_dir: str, company: str):
    """Debt ratio trend chart."""
    years = data['years']
    debt_ratio = data.get('debt_ratio', [])
    
    if not debt_ratio or all(v is None for v in debt_ratio):
        print('[SKIP] No debt ratio data')
        return None
    
    fig, ax = plt.subplots(figsize=(12, 5))
    fig.patch.set_facecolor(COLORS['bg'])
    ax.set_facecolor(COLORS['bg'])
    
    valid_years = [years[i] for i in range(len(debt_ratio)) if debt_ratio[i] is not None]
    valid_dr = [v for v in debt_ratio if v is not None]
    
    ax.fill_between(range(len(valid_years)), valid_dr, alpha=0.15, color=COLORS['red'])
    ax.plot(range(len(valid_years)), valid_dr, 'o-', color=COLORS['red'], linewidth=2.5, markersize=8)
    
    for i, (yr, v) in enumerate(zip(valid_years, valid_dr)):
        ax.annotate(f'{v:.1f}%', (i, v), textcoords="offset points", 
                   xytext=(0, 12), ha='center', fontsize=10, fontweight='bold', color=COLORS['red'])
    
    ax.axhline(y=60, color=COLORS['orange'], linestyle='--', alpha=0.5, label='Warning Line (60%)')
    ax.axhline(y=70, color=COLORS['red'], linestyle='--', alpha=0.5, label='Danger Line (70%)')
    
    ax.set_xlabel('Year', fontsize=11)
    ax.set_ylabel('Debt Ratio (%)', fontsize=11)
    ax.set_title(f'{company} - Leverage (Debt-to-Asset Ratio)', fontsize=14, fontweight='bold', pad=15)
    ax.set_xticks(range(len(valid_years)))
    ax.set_xticklabels(valid_years)
    ax.legend(loc='best', framealpha=0.9)
    ax.grid(axis='y', alpha=0.3, color=COLORS['grid'])
    
    plt.tight_layout()
    path = os.path.join(output_dir, 'solvency.png')
    fig.savefig(path, dpi=150, bbox_inches='tight', facecolor=COLORS['bg'])
    plt.close(fig)
    print(f'[OK] {path}')
    return path


def summary_dashboard(data: dict, output_dir: str, company: str):
    """4-panel summary dashboard."""
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    fig.patch.set_facecolor(COLORS['bg'])
    fig.suptitle(f'{company} - Financial Dashboard', fontsize=16, fontweight='bold', y=0.98)
    
    years = data['years']
    x = np.arange(len(years))
    
    # Panel 1: Revenue & Profit
    ax = axes[0, 0]
    ax.set_facecolor(COLORS['bg'])
    width = 0.35
    ax.bar(x - width/2, data['revenue'], width, label='Revenue', color=COLORS['blue'], alpha=0.8)
    ax.bar(x + width/2, data['net_income'], width, label='Net Income', color=COLORS['green'], alpha=0.8)
    ax.set_title('Revenue & Profit', fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(years, fontsize=8)
    ax.legend(fontsize=8)
    ax.grid(axis='y', alpha=0.3)
    
    # Panel 2: Margins
    ax = axes[0, 1]
    ax.set_facecolor(COLORS['bg'])
    if 'gross_margin' in data and data['gross_margin']:
        ax.plot(years[:len(data['gross_margin'])], data['gross_margin'], 'o-', 
               color=COLORS['blue'], linewidth=2, label='Gross Margin', markersize=5)
    if 'net_margin' in data and data['net_margin']:
        ax.plot(years[:len(data['net_margin'])], data['net_margin'], 's-', 
               color=COLORS['green'], linewidth=2, label='Net Margin', markersize=5)
    ax.set_title('Profitability', fontweight='bold')
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)
    
    # Panel 3: Cash Flow
    ax = axes[1, 0]
    ax.set_facecolor(COLORS['bg'])
    if 'operating_cf' in data and data['operating_cf']:
        ax.bar(x - 0.2, [v or 0 for v in data['operating_cf']], 0.4, 
              label='Operating CF', color=COLORS['blue'], alpha=0.8)
    if 'free_cf' in data and data['free_cf']:
        ax.bar(x + 0.2, [v or 0 for v in data['free_cf']], 0.4, 
              label='Free CF', color=COLORS['green'], alpha=0.8)
    ax.set_title('Cash Flow', fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(years, fontsize=8)
    ax.legend(fontsize=8)
    ax.grid(axis='y', alpha=0.3)
    
    # Panel 4: ROE & Debt
    ax = axes[1, 1]
    ax.set_facecolor(COLORS['bg'])
    if 'roe' in data and data['roe']:
        ax.plot(years[:len(data['roe'])], data['roe'], '^-', 
               color=COLORS['orange'], linewidth=2, label='ROE %', markersize=5)
    ax2 = ax.twinx()
    if 'debt_ratio' in data and data['debt_ratio']:
        valid_dr = [v for v in data['debt_ratio'] if v is not None]
        valid_yr = [years[i] for i in range(len(data['debt_ratio'])) if data['debt_ratio'][i] is not None]
        ax2.plot(valid_yr, valid_dr, 'D-', color=COLORS['red'], linewidth=2, 
                label='Debt Ratio %', markersize=5)
        ax2.set_ylabel('Debt Ratio %', color=COLORS['red'], fontsize=9)
        ax2.tick_params(axis='y', labelcolor=COLORS['red'])
    ax.set_title('ROE & Leverage', fontweight='bold')
    ax.set_ylabel('ROE %', color=COLORS['orange'], fontsize=9)
    lines1, labels1 = ax.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(lines1 + lines2, labels1 + labels2, fontsize=8, loc='best')
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    path = os.path.join(output_dir, 'summary_dashboard.png')
    fig.savefig(path, dpi=150, bbox_inches='tight', facecolor=COLORS['bg'])
    plt.close(fig)
    print(f'[OK] {path}')
    return path


def main():
    parser = argparse.ArgumentParser(description='Financial Report Chart Generator')
    parser.add_argument('--data', required=True, help='JSON data string or path to JSON file')
    parser.add_argument('--output-dir', required=True, help='Output directory for charts')
    parser.add_argument('--company', required=True, help='Company name for chart titles')
    args = parser.parse_args()
    
    os.makedirs(args.output_dir, exist_ok=True)
    data = load_data(args.data)
    
    print(f'Generating charts for {args.company}...')
    print(f'Years: {data.get("years", [])}')
    
    generated = []
    
    try:
        p = revenue_profit_chart(data, args.output_dir, args.company)
        if p: generated.append(p)
    except Exception as e:
        print(f'[ERROR] revenue_profit: {e}')
    
    try:
        p = profitability_chart(data, args.output_dir, args.company)
        if p: generated.append(p)
    except Exception as e:
        print(f'[ERROR] profitability: {e}')
    
    try:
        p = cashflow_chart(data, args.output_dir, args.company)
        if p: generated.append(p)
    except Exception as e:
        print(f'[ERROR] cashflow: {e}')
    
    try:
        p = solvency_chart(data, args.output_dir, args.company)
        if p: generated.append(p)
    except Exception as e:
        print(f'[ERROR] solvency: {e}')
    
    try:
        p = summary_dashboard(data, args.output_dir, args.company)
        if p: generated.append(p)
    except Exception as e:
        print(f'[ERROR] summary_dashboard: {e}')
    
    print(f'\nDone! Generated {len(generated)} charts in {args.output_dir}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
