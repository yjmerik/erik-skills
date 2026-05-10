# 数据源参考

## A股数据源

| 优先级 | AKShare函数 | 数据源 | 说明 |
|--------|------------|--------|------|
| 1 | `stock_zh_a_daily(symbol, start_date, end_date, adjust='qfq')` | 新浪 | 最稳定，返回指定日期范围 |
| 2 | `stock_zh_a_hist(symbol, period, start_date, end_date, adjust='qfq')` | 东方财富 | 需要网络直连东方财富 |

### 代码格式
- AKShare格式: `sh600519`, `sz000001`, `bj830799`
- 用户输入格式: `600519.SH`, `000001.SZ`, 或纯数字 `600519`
- 转换函数: `normalize_a_share()`

## 港股数据源

| 优先级 | AKShare函数 | 数据源 | 说明 |
|--------|------------|--------|------|
| 1 | `stock_hk_daily(symbol, adjust='qfq')` | 新浪 | 返回全部历史，本地截取 |
| 2 | `stock_hk_hist(symbol, period, start_date, end_date, adjust='qfq')` | 东方财富 | 需直连 |
| 3 | `yfinance` | Yahoo | 备用，可能被限流 |

### 代码格式
- AKShare格式: `00700`, `09988` (5位数字)
- 用户输入格式: `0700.HK`
- 转换函数: `normalize_hk()`

## 基准指数

| 市场 | 代码 | AKShare函数 |
|------|------|-------------|
| A股 | 沪深300 | `stock_zh_index_daily(symbol='sh000300')` |
| 港股 | 恒生指数 | `stock_hk_index_daily_sina(symbol='HSI')` |

## 前复权说明

`adjust='qfq'` (前复权) 会将历史分红自动折算进股价：
- 分红除权日的价格会自动下调
- 最新价格保持不变
- **总收益率已包含分红再投资收益**

因此不需要额外拉取分红数据进行计算。
