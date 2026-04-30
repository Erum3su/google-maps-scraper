#!/usr/bin/env python3
"""
网站截图对比器
旧网站（Wayback Machine）vs 新网站（生成的 HTML），并排对比。
"""
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

VIEWPORT = {"width": 1440, "height": 900}
OUTPUT_DIR = Path(__file__).parent / "output" / "comparisons"


async def screenshot_url(browser, url: str, output_path: str, timeout: int = 30) -> bool:
    """截取网页全页截图"""
    page = await browser.new_page(viewport=VIEWPORT)
    try:
        await page.goto(url, wait_until="networkidle", timeout=timeout * 1000)
        await page.screenshot(path=output_path, full_page=True)
        return True
    except Exception as e:
        print(f"  ⚠ {url[:60]}: {e}")
        return False
    finally:
        await page.close()


async def screenshot_html(browser, html_path: str, output_path: str, timeout: int = 15) -> bool:
    """截取本地 HTML"""
    abs_uri = Path(html_path).resolve().as_uri()
    return await screenshot_url(browser, abs_uri, output_path, timeout)


def create_comparison(
    old_path: str,
    new_path: str,
    output_path: str,
    title: str = "",
    old_date: str = "",
):
    """拼接对比图"""
    from PIL import Image, ImageDraw, ImageFont

    old_img = Image.open(old_path).convert("RGB")
    new_img = Image.open(new_path).convert("RGB")

    max_h = max(old_img.height, new_img.height)
    old_w, new_w = old_img.width, new_img.width
    title_h = 80 if title else 0
    total_w = old_w + new_w
    total_h = max_h + title_h

    canvas = Image.new("RGB", (total_w, total_h), "#1a1a2e")
    draw = ImageDraw.Draw(canvas)

    # 字体
    try:
        font_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
        font_date = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
        font_label = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 42)
    except Exception:
        font_title = font_date = font_label = ImageFont.load_default()

    # 标题
    if title:
        bbox = draw.textbbox((0, 0), title, font=font_title)
        tw = bbox[2] - bbox[0]
        draw.text(((total_w - tw) // 2, 12), title, fill="#ffffff", font=font_title)
        if old_date:
            date_text = f"Wayback 快照: {old_date}"
            bbox2 = draw.textbbox((0, 0), date_text, font=font_date)
            dw = bbox2[2] - bbox2[0]
            draw.text(((total_w - dw) // 2, 50), date_text, fill="#94a3b8", font=font_date)

    # 粘贴
    canvas.paste(old_img, (0, title_h))
    canvas.paste(new_img, (old_w, title_h))

    # 水印
    draw.text((20, title_h + 15), "BEFORE", fill="#ef4444", font=font_label)
    draw.text((old_w + 20, title_h + 15), "AFTER", fill="#22c55e", font=font_label)

    # 分隔线
    for y in range(title_h, total_h, 4):
        draw.rectangle([old_w - 1, y, old_w + 1, y + 2], fill="#ffffff")

    canvas.save(output_path, quality=90)
    return True


def find_wayback_url(original_url: str, year: str = "2019") -> str:
    """构造 Wayback 快照 URL"""
    results_path = Path(__file__).parent / "output" / "wayback_results.json"
    if results_path.exists():
        results = json.loads(results_path.read_text())
        for r in results:
            if r.get("url") == original_url or original_url in r.get("url", ""):
                snap = r.get("last_snapshot_date")
                if snap:
                    ts = snap.replace("-", "")
                    return f"https://web.archive.org/web/{ts}/{original_url}"
    return f"https://web.archive.org/web/{year}/{original_url}"


async def compare_sites(
    name: str,
    original_url: str,
    new_html_path: str,
    output_dir: str = "",
) -> dict:
    """完整对比流程"""
    from playwright.async_api import async_playwright

    out = Path(output_dir) if output_dir else OUTPUT_DIR
    out.mkdir(parents=True, exist_ok=True)

    safe = "".join(c for c in name if c.isalnum() or c in " -_")[:30].strip()
    old_png = str(out / f"{safe}_old.png")
    new_png = str(out / f"{safe}_new.png")
    comparison_png = str(out / f"{safe}_comparison.png")

    wayback_url = find_wayback_url(original_url)
    wayback_date = wayback_url.split("/web/")[1][:10] if "/web/" in wayback_url else ""

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)

        # Step 1: 旧站截图
        print(f"📸 旧站: {wayback_url[:80]}...")
        old_ok = await screenshot_url(browser, wayback_url, old_png, timeout=30)

        # Step 2: 新站截图
        print(f"📸 新站: {new_html_path}")
        new_ok = await screenshot_html(browser, new_html_path, new_png, timeout=15)

        await browser.close()

    # Step 3: 拼图
    if old_ok and new_ok:
        create_comparison(old_png, new_png, comparison_png, title=name, old_date=wayback_date)
        print(f"✅ 对比图: {comparison_png}")
    else:
        comparison_png = ""
        print("⚠ 截图不完整")

    return {
        "name": name,
        "wayback_url": wayback_url,
        "old_screenshot": old_png if old_ok else None,
        "new_screenshot": new_png if new_ok else None,
        "comparison": comparison_png or None,
    }


def main():
    if len(sys.argv) < 3:
        print("用法: python screenshot_compare.py <名称> <原始URL> <HTML路径>")
        sys.exit(1)

    result = asyncio.run(compare_sites(
        name=sys.argv[1],
        original_url=sys.argv[2],
        new_html_path=sys.argv[3],
    ))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
