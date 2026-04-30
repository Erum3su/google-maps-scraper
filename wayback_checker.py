#!/usr/bin/env python3
"""
Wayback Machine 网站时效检测器（基于 Apify wayback-machine-search Actor）
批量检测网站快照日期 + HTTP 状态，标记过时网站。
"""
import json
import sys
import time
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# ── 配置 ──────────────────────────────────────────────
def _get_token():
    token = None
    env_path = Path.home() / ".hermes" / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            if line.startswith("APIFY_TOKEN="):
                token = line.split("=", 1)[1].strip()
                break
    return token

APIFY_TOKEN = _get_token()
APIFY_API = "https://api.apify.com/v2"
ACTOR_ID = "ryanclinton~wayback-machine-search"

CUTOFF_DATE = datetime(2020, 1, 1, tzinfo=timezone.utc)
MAX_HTTP_CONCURRENT = 20
TIMEOUT = 15


# ── Apify API ──────────────────────────────────────────

def _api(method: str, path: str, body: dict | None = None) -> dict:
    """调用 Apify REST API（带重试）"""
    url = f"{APIFY_API}{path}?token={APIFY_TOKEN}"
    data = json.dumps(body).encode() if body else None

    for attempt in range(3):
        try:
            req = urllib.request.Request(url, data=data, method=method)
            if data:
                req.add_header("Content-Type", "application/json")
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            if e.code in (502, 503, 504):
                time.sleep(2 ** attempt)
                continue
            raise
        except Exception:
            if attempt < 2:
                time.sleep(2 ** attempt)
                continue
            raise


def query_wayback_batch(urls: list[str]) -> dict[str, Optional[str]]:
    """
    通过 Apify actor 批量查询 Wayback Machine 最新快照日期。
    返回 {url: lastArchive 或 None}。
    """
    print(f"📡 查询 {len(urls)} 个 URL 的 Wayback 快照...")

    run_input = {"urls": urls}
    run = _api("POST", f"/acts/{ACTOR_ID}/runs", run_input)
    run_id = run["data"]["id"]
    dataset_id = run["data"]["defaultDatasetId"]

    # 等待完成
    for i in range(120):
        status = _api("GET", f"/actor-runs/{run_id}")["data"]["status"]
        if status in ("SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"):
            break
        time.sleep(3)

    if status != "SUCCEEDED":
        print(f"  ⚠ Apify run 失败: {status}")
        return {url: None for url in urls}

    # 解析结果
    items = _api("GET", f"/datasets/{dataset_id}/items")
    result = {url: None for url in urls}

    for item in items:
        coverage = item.get("coverage") or []
        for cov in coverage:
            cov_url = cov.get("queryUrl", "")
            last_archive = cov.get("lastArchive")
            # 匹配我们传入的 URL
            for our_url in urls:
                if our_url.rstrip("/") == cov_url.rstrip("/") or (
                    cov_url in our_url or our_url in cov_url
                ):
                    if last_archive and not result.get(our_url):
                        result[our_url] = last_archive

    return result


# ── 单 URL 检测 ────────────────────────────────────────

def is_outdated(snapshot_date: Optional[str]) -> bool:
    """判断快照是否早于 2020-01-01"""
    if not snapshot_date:
        return True  # 无快照也视为过时
    try:
        # ISO 格式: 2005-08-29T20:11:09Z
        dt = datetime.fromisoformat(snapshot_date.replace("Z", "+00:00"))
        return dt < CUTOFF_DATE
    except (ValueError, TypeError):
        return True


def check_http_status(url: str) -> dict:
    """检测 HTTP 状态"""
    result = {"status": "离线", "final_url": url}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "HermesAgent/1.0"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            code = resp.getcode()
            final = resp.geturl()
            if final != url:
                result = {"status": "重定向", "final_url": final}
            elif 200 <= code < 400:
                result = {"status": "在线", "final_url": final}
            else:
                result = {"status": f"HTTP {code}", "final_url": final}
    except urllib.error.HTTPError as e:
        result = {"status": f"HTTP {e.code}", "final_url": url}
    except Exception:
        pass
    return result


def calc_priority(is_outdated_flag: bool, http_status: str) -> str:
    """优先级：过时+在线 = 最高"""
    if is_outdated_flag and http_status == "在线":
        return "🔴 高"
    elif is_outdated_flag:
        return "🟡 中"
    elif http_status == "在线":
        return "🟢 低"
    return "⚪ 无"


def scan_urls(urls: list[str]) -> list[dict]:
    """完整扫描流程：Wayback 批量 + HTTP 并发"""
    # Step 1: 批量查询 Wayback
    wayback_results = query_wayback_batch(urls)

    # Step 2: 并发 HTTP 检测
    print(f"\n🌐 HTTP 检测 {len(urls)} 个网站（并发 {MAX_HTTP_CONCURRENT}）...\n")

    http_futures = {}
    with ThreadPoolExecutor(max_workers=MAX_HTTP_CONCURRENT) as executor:
        for url in urls:
            http_futures[executor.submit(check_http_status, url)] = url

    http_results = {}
    for future in as_completed(http_futures):
        url = http_futures[future]
        try:
            http_results[url] = future.result()
        except Exception:
            http_results[url] = {"status": "错误", "final_url": url}

    # Step 3: 组装结果
    results = []
    for url in urls:
        last_snapshot = wayback_results.get(url)
        # 格式化日期
        snapshot_date = None
        if last_snapshot:
            try:
                dt = datetime.fromisoformat(last_snapshot.replace("Z", "+00:00"))
                snapshot_date = dt.strftime("%Y-%m-%d")
            except (ValueError, TypeError):
                snapshot_date = last_snapshot[:10] if len(last_snapshot) >= 10 else None

        outdated = is_outdated(last_snapshot)
        http_info = http_results.get(url, {"status": "未知", "final_url": url})
        priority = calc_priority(outdated, http_info["status"])

        results.append({
            "url": url,
            "last_snapshot_date": snapshot_date,
            "is_outdated": outdated,
            "http_status": http_info["status"],
            "final_url": http_info["final_url"],
            "priority": priority,
        })

        status_icon = "⚠" if outdated else "✓"
        print(f"  {status_icon} {priority} | {snapshot_date or '无快照':>10} | "
              f"{http_info['status']:>8} | {url[:60]}")

    return results


# ── 输出 ───────────────────────────────────────────────

def save_results(results: list[dict], output_path: str):
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"\n💾 已保存: {output_path}")


def print_summary(results: list[dict]):
    total = len(results)
    outdated = sum(1 for r in results if r["is_outdated"])
    online = sum(1 for r in results if r["http_status"] == "在线")
    high = sum(1 for r in results if "高" in r["priority"])
    print(f"\n── 汇总 ──")
    print(f"  总数: {total}  过时: {outdated}  在线: {online}  高优先级: {high}")


def main():
    if len(sys.argv) < 2:
        print("用法: python wayback_checker.py <url1> <url2> ...")
        print("       python wayback_checker.py --file urls.txt")
        sys.exit(1)

    urls = []
    if sys.argv[1] == "--file":
        with open(sys.argv[2]) as f:
            urls = [line.strip() for line in f if line.strip() and not line.startswith("#")]
    else:
        urls = sys.argv[1:]

    results = scan_urls(urls)
    save_results(results, str(Path(__file__).parent / "output" / "wayback_results.json"))
    print_summary(results)


if __name__ == "__main__":
    main()
