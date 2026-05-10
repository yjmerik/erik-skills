---
name: financial-report-analyzer
description: |
  上市公司财务报告分析工具。根据公司名称，自动搜集年报/季报数据，整理关键财务指标，生成分析图表和投资摘要。支持增量更新和缓存复用。

  **触发场景**：
  (1) 用户提到"分析某公司的财务"、"年报分析"、"季报"、"财报"、"上市公司分析"
  (2) 用户给出公司名并要求财务数据、营收趋势、盈利能力分析
  (3) 用户需要财务图表、杜邦分析、财务比率、估值指标
  (4) 关键词：年报、季报、财报、10-K、10-Q、财务分析、营收、净利润、ROE、PE
---

# 上市公司财务报告分析

## 缓存机制

### 索引文件位置
`~/.openclaw/workspace/financial-analysis-index.json`

### 索引结构
```json
{
  "companies": {
    "小米集团": {
      "aliases": ["Xiaomi", "1810.HK", "小米"],
      "stock_code": "1810.HK",
      "exchange": "HKEX",
      "industry": "消费电子/智能汽车",
      "last_analyzed": "2026-05-08",
      "latest_fiscal_year": 2025,
      "doc_id": "WMxhdoFQHo0668xVWVYcNN9hnHh",
      "doc_url": "https://www.feishu.cn/docx/WMxhdoFQHo0668xVWVYcNN9hnHh",
      "financial_data": {
        "years": ["2020","2021","2022","2023","2024","2025"],
        "revenue": [2459,3283,2800,2710,3659,4573],
        "net_income": [130,193,25,175,237,416]
      },
      "chart_dir": "/tmp/xiaomi_charts"
    }
  }
}
```

### 增量更新流程

1. **首次分析** → 完整搜集 → 写入索引 → 生成文档
2. **再次请求同一公司**：
   - 读取索引，找到对应条目
   - 用 `kimi_search` 只搜索该公司**最新一期**财报数据
   - 对比 `latest_fiscal_year`：
     - **无新数据** → 直接返回已有文档链接 + 提示"数据未更新"
     - **有新数据** → 增量追加到已有 financial_data → 重新生成图表 → 更新飞书文档（或新建）
3. **强制全量更新** → 用户说"重新分析"或"刷新"时忽略缓存，走完整流程

### 增量搜索关键词模板
- `{公司名} {最新年份+1} 年报 营收 净利润`
- `{stock_code} FY{year} annual report revenue`

## 工作流程

### 第零步：查缓存

1. 读取 `~/.openclaw/workspace/financial-analysis-index.json`
2. 模糊匹配公司名（支持别名、股票代码、英文名）
3. 如果命中缓存：
   - 搜索该公司最新财报，判断是否有增量数据
   - 无增量 → 返回已有文档，回复用户"无新数据"
   - 有增量 → 跳到第三步，仅追加新数据
4. 未命中 → 走完整流程

### 第一步：识别公司

1. 从用户消息中提取公司名称
2. 用 `kimi_search` 搜索该公司的：上市交易所、股票代码、行业分类
3. 确定 IR（投资者关系）网站或数据源

### 第二步：搜集财务数据

按数据源优先级：

**A股公司**：
- 巨潮资讯网 (cninfo.com.cn)：搜索「公司名 + 年报」
- 东方财富/同花顺：获取财务摘要
- 使用 `kimi_search` + `kimi_fetch` 抓取关键财务数据

**港股公司**：
- 港交所披露易 (hkexnews.hk)
- 公司 IR 页面
- StockAnalysis / Yahoo Finance

**美股公司**：
- SEC EDGAR (sec.gov/cgi-bin/browse-edgar)
- 公司 IR 页面
- Macrotrends.net（历史财务数据）

**搜集的数据项**（至少最近5年）：

| 指标 | 说明 |
|------|------|
| 营业收入 | 年度 |
| 净利润 | 年度 |
| 毛利率 | (%) |
| 净利率 | (%) |
| ROE | 净资产收益率 |
| 资产负债率 | (%) |
| 经营现金流 | 亿元 |
| EPS | 每股收益 |
| 自由现金流 | 经营CF - 资本支出 |
| 研发费用 | (如适用) |

### 第三步：生成分析图表

使用 `scripts/generate_charts.py`：

```bash
python3 scripts/generate_charts.py --data '<JSON或文件路径>' --output-dir /tmp/<company>_charts --company '<公司名>'
```

输入数据格式同缓存索引中的 `financial_data` 结构。

生成 5 张图表：revenue_profit / profitability / cashflow / solvency / summary_dashboard

### 第四步：撰写分析报告

基于数据生成文字分析，包含：

1. **公司概况** — 一句话介绍 + 行业 + 上市信息
2. **营收趋势分析** — CAGR、增长驱动因素
3. **盈利能力分析** — 利润率变化、ROE 杜邦拆解
4. **现金流质量** — 经营CF/净利润比值（>1 为优）
5. **财务健康度** — 负债率、流动性评估
6. **关键发现** — 3-5 条核心结论
7. **风险提示** — 主要财务风险点

### 第五步：输出交付

1. `feishu_create_doc` 创建文档
2. `feishu_doc_media` 上传图表
3. 回复用户文档链接
4. **更新索引文件**：写入公司名、别名、股票代码、doc_id、financial_data、latest_fiscal_year

### 增量更新时的交付

- 创建新文档（标题加版本号，如"小米集团财务分析 v2"）
- 或直接告知用户新增数据摘要 + 新文档链接
- 更新索引中的 doc_id 和 financial_data

## 数据不足的处理

如果搜索无法获取完整数据：
1. 在回复中明确标注哪些数据已确认、哪些是估算/缺失
2. 用已有数据生成可生成的图表
3. 建议用户提供具体数据来源（如公司年报PDF）

## 注意事项

- 所有金额单位统一为**亿元（人民币）**或**亿美元**，标注清楚
- 百分比保留1位小数
- 年份对齐：如果某年数据缺失，图表中该点留空
- 分析报告保持客观，不做投资建议，加风险提示
- 图表配色使用专业商务风格（蓝灰色系）
- **索引文件是核心持久化层**，每次分析完成后必须更新
- 别名匹配要宽松：支持"小米"、"小米集团"、"Xiaomi"、"1810"都能命中
