# Google Maps Scraper + Wayback Checker

Google Maps 本地商家信息采集 + Wayback Machine 网站时效检测。

## 模块

### 1. `scraper.py` — 商家信息采集

```bash
python3 scraper.py "牙医诊所" "上海" 100
python3 scraper.py "dental clinic" "Taipei" 20
```

输出字段：名称、网站、电话、地址、营业状态、Google 评分、分类。自动排除连锁品牌（星巴克、麦当劳等）和无网站商家。

### 2. `wayback_checker.py` — 网站时效检测

```bash
python3 wayback_checker.py https://example.com https://test.com
python3 wayback_checker.py --file urls.txt
```

输出字段：URL、最后快照日期、是否过时（<2020）、HTTP 状态、优先级评分。

**优先级规则：**
- 🔴 高 = 过时 + 在线（最需替换的商家）
- 🟡 中 = 过时 + 不在线
- 🟢 低 = 不过时 + 在线
- ⚪ 无 = 其他

### 配置

在 `.env` 中设置：

```
APIFY_TOKEN=apify_api_xxx
```

## 限制

- Google Maps 中国区数据网站字段普遍缺失（建议用台湾/海外城市）
- Wayback Machine API 有严格限流，建议 3-5 秒间隔 + IP 轮换
