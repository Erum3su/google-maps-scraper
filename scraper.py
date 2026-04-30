#!/usr/bin/env python3
"""
Google Maps 本地商家信息采集器
基于 Apify crawler-google-places Actor，通过 REST API 直接调用。
"""

import json
import os
import sys
import time
import urllib.request
from pathlib import Path

# ── 配置 ──────────────────────────────────────────────
def _get_token():
    """获取 Apify token（环境变量或 .env 文件）"""
    token = os.environ.get("APIFY_TOKEN", "")
    if not token:
        env_path = Path.home() / ".hermes" / ".env"
        if env_path.exists():
            for line in env_path.read_text().splitlines():
                if line.startswith("APIFY_TOKEN="):
                    token = line.split("=", 1)[1].strip()
                    break
    return token

APIFY_TOKEN = _get_token()
APIFY_API = "https://api.apify.com/v2"
ACTOR_ID = "compass~crawler-google-places"

# 排除的连锁品牌（名称关键字，不区分大小写）
EXCLUDE_CHAINS = [
    "starbucks", "mcdonald's", "麦当劳", "星巴克",
    "subway", "kfc", "burger king", "burgerking",
    "pizza hut", "pizzahut", "wendy's", "taco bell",
    "domino", "chipotle", "dunkin", "tim hortons",
    "costa coffee", "costa", "必胜客",
    "7-eleven", "seven eleven", "全家", "family mart",
    "lawson", "罗森", "circle k",
]


def _api(method: str, path: str, body: dict | None = None) -> dict:
    """调用 Apify REST API"""
    url = f"{APIFY_API}{path}?token={APIFY_TOKEN}"
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json") if data else None
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def scrape_businesses(
    search_query: str,
    location: str,
    max_results: int = 100,
    language: str = "zh-CN",
) -> list[dict]:
    """调用 Apify Google Maps Scraper 采集商家信息"""
    print(f"🔍 搜索: {search_query} @ {location}")
    print(f"📊 目标数量: {max_results}")

    run_input = {
        "searchStringsArray": [search_query],
        "locationQuery": location,
        "maxCrawledPlacesPerSearch": max_results,
        "language": language,
        "maxImages": 0,
        "maxReviews": 0,
    }

    # 启动 run
    run = _api("POST", f"/acts/{ACTOR_ID}/runs", run_input)
    run_id = run["data"]["id"]
    dataset_id = run["data"]["defaultDatasetId"]
    print(f"  Run ID: {run_id}")

    # 等待完成
    for i in range(60):
        status = _api("GET", f"/actor-runs/{run_id}")["data"]["status"]
        if status in ("SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"):
            print(f"  状态: {status} ({i * 3}s)")
            break
        time.sleep(3)

    if status != "SUCCEEDED":
        raise RuntimeError(f"Apify run 失败: {status}")

    # 获取结果
    items = _api("GET", f"/datasets/{dataset_id}/items")
    print(f"✅ 采集完成: 共 {len(items)} 条原始数据")
    return items


def extract_fields(raw_item: dict) -> dict | None:
    """从原始数据中提取目标字段"""
    website = raw_item.get("website") or ""
    if not website:
        return None  # 必须有网站

    name = raw_item.get("title") or ""
    if not name:
        return None

    # 排除连锁品牌
    name_lower = name.lower()
    for chain in EXCLUDE_CHAINS:
        if chain in name_lower:
            print(f"  ⏭ 排除连锁: {name}")
            return None

    phone = raw_item.get("phoneUnformatted") or raw_item.get("phone") or ""
    address = raw_item.get("address") or ""

    # 营业状态
    if raw_item.get("permanentlyClosed"):
        business_status = "永久关闭"
    elif raw_item.get("temporarilyClosed"):
        business_status = "暂时关闭"
    else:
        business_status = "正常营业"

    rating = raw_item.get("totalScore")

    return {
        "name": name.strip(),
        "website": website.strip(),
        "phone": phone.strip() if phone else None,
        "address": address.strip(),
        "business_status": business_status,
        "google_rating": rating,
        "categories": raw_item.get("categories", []),
    }


def process_results(raw_results: list[dict]) -> list[dict]:
    """处理：提取字段 + 去重 + 过滤"""
    processed = []
    seen = set()

    for item in raw_results:
        extracted = extract_fields(item)
        if not extracted:
            continue
        key = extracted["website"].lower()
        if key in seen:
            continue
        seen.add(key)
        processed.append(extracted)

    print(f"📋 有效结果: {len(processed)} 条（已排除连锁 & 无网站商家）")
    return processed


def save_json(data: list[dict], output_path: str):
    """保存 JSON"""
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"💾 已保存: {output_path}")


def main():
    if len(sys.argv) < 3:
        print("用法: python scraper.py <搜索关键词> <城市> [数量]")
        print('示例: python scraper.py "牙医诊所" "上海" 1')
        sys.exit(1)

    search_query = sys.argv[1]
    location = sys.argv[2]
    max_results = int(sys.argv[3]) if len(sys.argv) > 3 else 100

    _dir = Path(__file__).parent / "output"
    _dir.mkdir(exist_ok=True)

    raw = scrape_businesses(search_query, location, max_results)
    processed = process_results(raw)

    filename = f"{search_query}_{location}_{len(processed)}条.json"
    save_json(processed, str(_dir / filename))

    # 预览
    print(f"\n── 预览 ──")
    for item in processed[:5]:
        print(f"  🏪 {item['name']}")
        print(f"     🌐 {item['website']}")
        print(f"     ⭐ {item['google_rating']}  |  📍 {item['address'][:60]}")
        print()


if __name__ == "__main__":
    main()
