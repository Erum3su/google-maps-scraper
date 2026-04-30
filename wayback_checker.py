#!/usr/bin/env python3
"""
Wayback Machine 网站时效检测器
检测网站快照日期 + 当前运行状态，标记过时网站。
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

CUTOFF_DATE = datetime(2020, 1, 1, tzinfo=timezone.utc)
MAX_CONCURRENT = 10
TIMEOUT = 15


# 全局速率控制
_WAYBACK_LAST_CALL = 0.0
_WAYBACK_MIN_INTERVAL = 3.0  # 两次请求最小间隔（秒）


def check_wayback(url: str) -> Optional[str]:
    """查询 Wayback Machine 最新快照日期，优先用 CDX API，失败则回退 available API"""
    global _WAYBACK_LAST_CALL

    # 限速
    elapsed = time.time() - _WAYBACK_LAST_CALL
    if elapsed < _WAYBACK_MIN_INTERVAL:
        time.sleep(_WAYBACK_MIN_INTERVAL - elapsed)

    headers = {"User-Agent": "HermesAgent/1.0 (wayback-checker)"}

    # 优先用 CDX API（更稳定，不容易 429）
    for attempt in range(3):
        try:
            cdx_url = (
                f"https://web.archive.org/cdx/search/cdx"
                f"?url={url}&output=json&limit=1&fl=timestamp"
                f"&sort=reverse&filter=statuscode:200"
            )
            _WAYBACK_LAST_CALL = time.time()
            req = urllib.request.Request(cdx_url, headers=headers)
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                data = json.loads(resp.read().decode())
            if len(data) > 1 and len(data[1]) > 0:
                return data[1][0]  # timestamp
            return "NONE"
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(2 ** attempt * 2)
                continue
            break
        except Exception:
            break

    # 回退：available API
    time.sleep(1)
    for attempt in range(2):
        try:
            api_url = f"https://archive.org/wayback/available?url={url}"
            _WAYBACK_LAST_CALL = time.time()
            req = urllib.request.Request(api_url, headers=headers)
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                data = json.loads(resp.read().decode())
            snapshots = data.get("archived_snapshots", {})
            closest = snapshots.get("closest") if snapshots else None
            if closest and closest.get("available"):
                return closest.get("timestamp", "")
            return "NONE"
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(2 ** attempt * 2)
                continue
            break
        except Exception:
            break

    return None


def format_timestamp(ts: Optional[str]) -> Optional[str]:
    """将 Wayback timestamp (20240430120000) 转为 ISO 日期"""
    if not ts or len(ts) < 8:
        return None
    try:
        dt = datetime.strptime(ts[:14] if len(ts) >= 14 else ts[:8].ljust(14, "0"),
                               "%Y%m%d%H%M%S")
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        return ts[:8]


def is_outdated(snapshot_ts: Optional[str]) -> bool:
    """判断快照是否早于 2020-01-01（过时网站）"""
    if not snapshot_ts or len(snapshot_ts) < 8:
        return True  # 无快照也视为过时
    try:
        dt = datetime.strptime(snapshot_ts[:8], "%Y%m%d")
        return dt.replace(tzinfo=timezone.utc) < CUTOFF_DATE
    except ValueError:
        return True


def check_http_status(url: str) -> dict:
    """检测网站当前 HTTP 状态，返回 {status, final_url}"""
    result = {"status": "离线", "final_url": url}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Hermes/1.0"})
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
    except Exception as e:
        result = {"status": "离线", "final_url": url}
    return result


def calc_priority(is_outdated_flag: bool, http_status: str) -> str:
    """计算优先级：过时+在线 = 高"""
    if is_outdated_flag and http_status == "在线":
        return "🔴 高"
    elif is_outdated_flag:
        return "🟡 中"
    elif http_status == "在线":
        return "🟢 低"
    else:
        return "⚪ 无"


def scan_single(url: str, index: int = 0) -> dict:
    """扫描单个网站"""
    snapshot_ts = check_wayback(url)
    snapshot_date = format_timestamp(snapshot_ts)
    outdated = is_outdated(snapshot_ts)
    http_info = check_http_status(url)
    priority = calc_priority(outdated, http_info["status"])

    result = {
        "url": url,
        "last_snapshot_date": snapshot_date,
        "is_outdated": outdated,
        "http_status": http_info["status"],
        "final_url": http_info["final_url"],
        "priority": priority,
    }

    status_icon = "⚠" if outdated else "✓"
    print(f"  [{index}] {status_icon} {priority} | {snapshot_date or '无快照':>10} | {http_info['status']:>6} | {url[:60]}")
    return result


def scan_urls(urls: list[str], max_workers: int = MAX_CONCURRENT) -> list[dict]:
    """并发扫描 URL 列表"""
    print(f"\n📡 扫描 {len(urls)} 个网站（并发 {max_workers}）...\n")
    results = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(scan_single, url, i): url for i, url in enumerate(urls, 1)}
        for future in as_completed(futures):
            try:
                results.append(future.result())
            except Exception as e:
                url = futures[future]
                print(f"  ✗ {url}: {e}")
                results.append({
                    "url": url, "last_snapshot_date": None,
                    "is_outdated": True, "http_status": "错误",
                    "final_url": url, "priority": "⚪ 无"
                })
    return results


def save_results(results: list[dict], output_path: str):
    """保存结果 JSON"""
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"\n💾 已保存: {output_path}")


def print_summary(results: list[dict]):
    """打印汇总"""
    total = len(results)
    outdated_count = sum(1 for r in results if r["is_outdated"])
    online_count = sum(1 for r in results if r["http_status"] == "在线")
    high_priority = sum(1 for r in results if "高" in r["priority"])

    print(f"\n── 汇总 ──")
    print(f"  总数: {total}")
    print(f"  过时: {outdated_count}  |  在线: {online_count}  |  高优先级: {high_priority}")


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
