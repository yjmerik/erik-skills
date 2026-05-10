# 财务分析关键指标参考

## 盈利能力指标
| 指标 | 计算公式 | 健康范围 | 说明 |
|------|---------|---------|------|
| Gross Margin | 毛利/营收 | 行业差异大，越高越好 | 反映产品定价能力和成本控制 |
| Net Margin | 净利润/营收 | >10% 较好 | 最终盈利能力的体现 |
| ROE | 净利润/股东权益 | >15% 优秀 | 股东回报率，巴菲特最看重的指标 |
| ROA | 净利润/总资产 | >5% 较好 | 资产使用效率 |

## 成长性指标
| 指标 | 计算公式 | 说明 |
|------|---------|------|
| Revenue CAGR | (末年/首年)^(1/年数) - 1 | 营收复合增长率 |
| Net Income CAGR | 同上 | 利润复合增长率 |
| YoY Growth | (本期-上期)/上期 | 同比增长率 |

## 偿债能力指标
| 指标 | 计算公式 | 健康范围 | 说明 |
|------|---------|---------|------|
| Debt-to-Asset | 总负债/总资产 | <60% 安全 | 资产负债率 |
| Current Ratio | 流动资产/流动负债 | >1.5 | 短期偿债能力 |
| Interest Coverage | EBIT/利息支出 | >3 | 利息保障倍数 |

## 现金流指标
| 指标 | 计算公式 | 说明 |
|------|---------|------|
| OCF/NI | 经营现金流/净利润 | >1 说明利润质量高 |
| FCF | 经营CF - 资本支出 | 企业真实可支配现金 |
| CapEx Ratio | 资本支出/经营CF | 反映再投资力度 |

## 估值指标（如能获取股价数据）
| 指标 | 计算公式 | 说明 |
|------|---------|------|
| PE | 股价/EPS | 估值水平 |
| PB | 股价/每股净资产 | 市净率 |
| PS | 市值/营收 | 市销率 |
| EV/EBITDA | 企业价值/EBITDA | 更全面的估值 |

## 数据来源速查

### A股
- 巨潮资讯网: http://www.cninfo.com.cn
- 东方财富: https://data.eastmoney.com
- 同花顺: https://stockpage.10jqka.com.cn

### 美股
- SEC EDGAR: https://www.sec.gov/cgi-bin/browse-edgar
- Macrotrends: https://www.macrotrends.net/stocks
- Yahoo Finance: https://finance.yahoo.com

### 港股
- 披露易: https://www.hkexnews.hk
- 港交所: https://www.hkex.com.hk

## 杜邦分析拆解

ROE = Net Margin × Asset Turnover × Equity Multiplier

```
ROE
├── Net Margin (净利润率) = NI / Revenue
├── Asset Turnover (资产周转率) = Revenue / Total Assets  
└── Equity Multiplier (权益乘数) = Total Assets / Equity
```

用于分析 ROE 的驱动因素是来自盈利能力、运营效率还是杠杆。
