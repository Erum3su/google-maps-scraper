#!/usr/bin/env python3
"""
单页商业网站生成器
根据商家信息生成现代化单页 HTML 网站，无需后端，移动端优先。
"""
import json
import sys
from pathlib import Path
from typing import Optional

# ── 行业配色方案 ───────────────────────────────────────

COLOR_SCHEMES = {
    "餐厅": {
        "primary": "#e85d04", "secondary": "#f48c06", "bg": "#fff8f0",
        "text": "#2d1b00", "hero_gradient": "linear-gradient(135deg, #e85d04 0%, #dc2f02 100%)",
        "accent": "#ffba08",
    },
    "咖啡": {
        "primary": "#6f4e37", "secondary": "#a0522d", "bg": "#faf3e6",
        "text": "#3e2723", "hero_gradient": "linear-gradient(135deg, #6f4e37 0%, #3e2723 100%)",
        "accent": "#d4a574",
    },
    "牙医": {
        "primary": "#0077b6", "secondary": "#00b4d8", "bg": "#f0f9ff",
        "text": "#03045e", "hero_gradient": "linear-gradient(135deg, #0077b6 0%, #023e8a 100%)",
        "accent": "#90e0ef",
    },
    "医疗": {
        "primary": "#0077b6", "secondary": "#00b4d8", "bg": "#f0f9ff",
        "text": "#03045e", "hero_gradient": "linear-gradient(135deg, #0077b6 0%, #023e8a 100%)",
        "accent": "#90e0ef",
    },
    "法律": {
        "primary": "#1a1a2e", "secondary": "#16213e", "bg": "#f8f9fa",
        "text": "#1a1a2e", "hero_gradient": "linear-gradient(135deg, #1a1a2e 0%, #0f3460 100%)",
        "accent": "#c9a96e",
    },
    "健身": {
        "primary": "#2d6a4f", "secondary": "#40916c", "bg": "#f0fdf4",
        "text": "#1b4332", "hero_gradient": "linear-gradient(135deg, #2d6a4f 0%, #1b4332 100%)",
        "accent": "#95d5b2",
    },
    "酒店": {
        "primary": "#6c584c", "secondary": "#a98467", "bg": "#fefae0",
        "text": "#283618", "hero_gradient": "linear-gradient(135deg, #6c584c 0%, #283618 100%)",
        "accent": "#d4a373",
    },
    "default": {
        "primary": "#2563eb", "secondary": "#3b82f6", "bg": "#f8fafc",
        "text": "#1e293b", "hero_gradient": "linear-gradient(135deg, #2563eb 0%, #1e40af 100%)",
        "accent": "#93c5fd",
    },
}

SERVICE_TEMPLATES = {
    "餐厅": [
        {"icon": "🍽️", "title": "精致用餐", "desc": "主厨精选当季食材，为您打造难忘的味觉体验。"},
        {"icon": "🎉", "title": "私人宴会", "desc": "承接各类生日、商务宴请，提供定制化菜单服务。"},
        {"icon": "🚗", "title": "外卖配送", "desc": "支持主流外卖平台下单，30分钟内新鲜送达。"},
    ],
    "牙医": [
        {"icon": "🦷", "title": "牙齿美容", "desc": "冷光美白、瓷贴面，还您自信笑容。"},
        {"icon": "🔧", "title": "种植修复", "desc": "微创种植技术，恢复咀嚼功能与美观。"},
        {"icon": "🩺", "title": "口腔检查", "desc": "数字化全景扫描，早发现早治疗。"},
    ],
    "医疗": [
        {"icon": "🩺", "title": "专家门诊", "desc": "资深医师团队，提供权威诊疗方案。"},
        {"icon": "🔬", "title": "精准检测", "desc": "引进国际先进设备，快速准确出具报告。"},
        {"icon": "💊", "title": "康复指导", "desc": "术后跟踪管理，个性化康复计划。"},
    ],
    "法律": [
        {"icon": "⚖️", "title": "法律咨询", "desc": "专业律师团队为您解答各类法律问题。"},
        {"icon": "📋", "title": "合同审查", "desc": "严谨把控每一份合同的风险条款。"},
        {"icon": "🏛️", "title": "诉讼代理", "desc": "全程代理出庭，全力维护您的合法权益。"},
    ],
    "健身": [
        {"icon": "🏋️", "title": "私教训练", "desc": "一对一专属教练，科学制定训练计划。"},
        {"icon": "🧘", "title": "团课课程", "desc": "瑜伽、搏击、动感单车等丰富课程。"},
        {"icon": "📊", "title": "体测分析", "desc": "智能体测设备，精准追踪身体数据。"},
    ],
    "default": [
        {"icon": "⭐", "title": "专业服务", "desc": "多年行业经验，为您提供高质量服务。"},
        {"icon": "💡", "title": "定制方案", "desc": "根据您的需求量身打造最佳解决方案。"},
        {"icon": "🤝", "title": "贴心售后", "desc": "7x24 小时支持，让您后顾无忧。"},
    ],
}

CTA_TEXTS = {
    "餐厅": "立即订位",
    "牙医": "预约就诊",
    "医疗": "预约挂号",
    "法律": "免费咨询",
    "健身": "免费体验",
    "default": "立即预约",
}

def get_scheme(category_str: str = "") -> dict:
    """根据行业类别匹配配色方案"""
    if not category_str:
        return COLOR_SCHEMES["default"]
    for key in ["牙", "餐厅", "咖啡", "医疗", "法律", "健身", "酒店"]:
        if key in category_str:
            if key == "牙":
                return COLOR_SCHEMES["牙医"]
            return COLOR_SCHEMES.get(key, COLOR_SCHEMES["default"])
    return COLOR_SCHEMES["default"]


def get_services(category_str: str = "") -> list[dict]:
    """根据行业匹配服务模板"""
    for key in ["牙", "餐厅", "咖啡", "医疗", "法律", "健身"]:
        if key in category_str:
            if key == "牙":
                return SERVICE_TEMPLATES["牙医"]
            return SERVICE_TEMPLATES.get(key, SERVICE_TEMPLATES["default"])
    return SERVICE_TEMPLATES["default"]


def get_cta(category_str: str = "") -> str:
    """获取 CTA 按钮文字"""
    for key in ["牙", "餐厅", "医疗", "法律", "健身"]:
        if key in category_str:
            if key == "牙":
                return CTA_TEXTS["牙医"]
            return CTA_TEXTS.get(key, CTA_TEXTS["default"])
    return CTA_TEXTS["default"]


# ── HTML 模板 ──────────────────────────────────────────

HTML_TEMPLATE = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="description" content="{name} - {category}">
<title>{name} | {category}</title>
<style>
/* ── Reset & Base ── */
*,*::before,*::after{{box-sizing:border-box;margin:0;padding:0}}
html{{scroll-behavior:smooth;font-size:16px}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,"Noto Sans SC",sans-serif;color:{text};background:{bg};line-height:1.6;overflow-x:hidden}}

/* ── Nav ── */
.nav{{position:fixed;top:0;left:0;right:0;z-index:1000;background:rgba(255,255,255,.95);backdrop-filter:blur(10px);box-shadow:0 1px 3px rgba(0,0,0,.08);padding:0 1.5rem}}
.nav-inner{{max-width:1200px;margin:0 auto;display:flex;align-items:center;justify-content:space-between;height:64px}}
.nav-logo{{font-size:1.25rem;font-weight:700;color:{primary};text-decoration:none}}
.nav-links{{display:flex;gap:2rem;list-style:none}}
.nav-links a{{text-decoration:none;color:{text};font-weight:500;font-size:.9rem;transition:color .2s}}
.nav-links a:hover{{color:{primary}}}
@media (max-width:768px){{.nav-links{{gap:1rem;font-size:.8rem}}}}

/* ── Hero ── */
.hero{{min-height:80vh;display:flex;align-items:center;justify-content:center;text-align:center;background:{hero_gradient};color:#fff;padding:6rem 1.5rem 4rem;position:relative;overflow:hidden}}
.hero::after{{content:"";position:absolute;inset:0;background:radial-gradient(circle at 20% 80%,rgba(255,255,255,.08) 0%,transparent 50%)}}
.hero-content{{position:relative;z-index:1;max-width:800px}}
.hero h1{{font-size:clamp(2rem,5vw,3.5rem);font-weight:800;margin-bottom:1rem;line-height:1.2}}
.hero p{{font-size:clamp(1rem,2vw,1.25rem);opacity:.9;margin-bottom:2rem;max-width:600px;margin-left:auto;margin-right:auto}}
.hero .cta{{display:inline-block;background:{accent};color:#1a1a2e;padding:.9rem 2.5rem;border-radius:50px;font-weight:700;font-size:1.1rem;text-decoration:none;transition:transform .2s,box-shadow .2s}}
.hero .cta:hover{{transform:translateY(-2px);box-shadow:0 8px 25px rgba(0,0,0,.2)}}
.hero-badge{{display:inline-block;background:rgba(255,255,255,.15);border-radius:50px;padding:.5rem 1.5rem;margin-bottom:1.5rem;font-size:.9rem}}

/* ── Sections ── */
.section{{padding:5rem 1.5rem}}
.section-inner{{max-width:1200px;margin:0 auto}}
.section-title{{text-align:center;font-size:clamp(1.5rem,3vw,2.2rem);font-weight:700;margin-bottom:.5rem}}
.section-sub{{text-align:center;color:#6b7280;margin-bottom:3rem;font-size:1.05rem}}
.section-dark{{background:#f3f4f6}}

/* ── Services Grid ── */
.services-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:2rem}}
.service-card{{background:#fff;border-radius:16px;padding:2rem;text-align:center;box-shadow:0 2px 12px rgba(0,0,0,.06);transition:transform .2s,box-shadow .2s}}
.service-card:hover{{transform:translateY(-4px);box-shadow:0 8px 30px rgba(0,0,0,.1)}}
.service-icon{{font-size:2.5rem;margin-bottom:1rem}}
.service-card h3{{font-size:1.15rem;margin-bottom:.5rem}}
.service-card p{{color:#6b7280;font-size:.95rem}}

/* ── About ── */
.about-content{{max-width:800px;margin:0 auto;text-align:center}}
.about-content p{{font-size:1.05rem;color:#4b5563;margin-bottom:1rem}}

/* ── Contact ── */
.contact-grid{{display:grid;grid-template-columns:1fr 1fr;gap:3rem;align-items:start}}
@media (max-width:768px){{.contact-grid{{grid-template-columns:1fr}}}}
.contact-info h3{{font-size:1.3rem;margin-bottom:1rem}}
.contact-item{{display:flex;align-items:center;gap:.8rem;margin-bottom:1rem;font-size:1.05rem}}
.contact-item .ico{{font-size:1.3rem;width:40px;height:40px;display:flex;align-items:center;justify-content:center;background:{bg};border-radius:50%}}
.contact-item a{{color:{primary};text-decoration:none}}
.contact-item a:hover{{text-decoration:underline}}

/* ── Map ── */
.map-wrap{{border-radius:16px;overflow:hidden;box-shadow:0 2px 12px rgba(0,0,0,.08);aspect-ratio:16/9;min-height:300px;background:#e5e7eb}}
.map-wrap iframe{{width:100%;height:100%;border:0}}

/* ── Footer ── */
.footer{{background:{primary};color:#fff;text-align:center;padding:2rem 1.5rem;font-size:.9rem;opacity:.85}}

/* ── Responsive ── */
@media (max-width:640px){{
  .hero{{min-height:60vh;padding:5rem 1rem 3rem}}
  .section{{padding:3rem 1rem}}
}}
</style>
</head>
<body>

<!-- Nav -->
<nav class="nav">
  <div class="nav-inner">
    <a href="#" class="nav-logo">{name}</a>
    <ul class="nav-links">
      <li><a href="#services">服务</a></li>
      <li><a href="#about">关于</a></li>
      <li><a href="#contact">联系</a></li>
    </ul>
  </div>
</nav>

<!-- Hero -->
<section class="hero">
  <div class="hero-content">
    <div class="hero-badge">⭐ {category} · 专业服务</div>
    <h1>{name}</h1>
    <p>{description}</p>
    <a href="#contact" class="cta">{cta_text}</a>
  </div>
</section>

<!-- Services -->
<section class="section" id="services">
  <div class="section-inner">
    <h2 class="section-title">我们的服务</h2>
    <p class="section-sub">用心做好每一件事</p>
    <div class="services-grid">
      {services_html}
    </div>
  </div>
</section>

<!-- About -->
<section class="section section-dark" id="about">
  <div class="section-inner about-content">
    <h2 class="section-title">关于我们</h2>
    <p>{description}</p>
    <p>📍 {address}</p>
  </div>
</section>

<!-- Contact -->
<section class="section" id="contact">
  <div class="section-inner">
    <h2 class="section-title">联系我们</h2>
    <p class="section-sub">期待为您服务</p>
    <div class="contact-grid">
      <div class="contact-info">
        <h3>联系方式</h3>
        <div class="contact-item"><span class="ico">📍</span> {address}</div>
        <div class="contact-item"><span class="ico">📞</span> <a href="tel:{phone}">{phone_display}</a></div>
        <div class="contact-item"><span class="ico">🌐</span> <a href="{website}" target="_blank">{website_short}</a></div>
        {rating_html}
      </div>
      <div class="map-wrap">
        <div style="width:100%;height:100%;display:flex;align-items:center;justify-content:center;color:#9ca3af;font-size:.95rem;flex-direction:column;gap:.5rem">
          <span style="font-size:3rem">🗺️</span>
          <span>{address}</span>
          <a href="https://www.google.com/maps/search/?api=1&query={encoded_address}"
             target="_blank"
             style="color:{primary};text-decoration:none;font-weight:600;margin-top:.5rem">
            在 Google Maps 中查看 →
          </a>
        </div>
      </div>
    </div>
  </div>
</section>

<!-- Footer -->
<footer class="footer">
  <p>&copy; 2026 {name}. All rights reserved.</p>
</footer>

</body>
</html>'''


# ── 生成逻辑 ────────────────────────────────────────────

def generate_site(
    name: str,
    category: str = "",
    address: str = "",
    phone: str = "",
    website: str = "",
    description: str = "",
    rating: float | None = None,
    output_dir: str = "output/sites",
) -> str:
    """生成单页 HTML，返回文件路径"""
    scheme = get_scheme(category)
    services = get_services(category)
    cta_text = get_cta(category)

    # 服务卡片 HTML
    services_html = ""
    for svc in services:
        services_html += (
            f'<div class="service-card">'
            f'<div class="service-icon">{svc["icon"]}</div>'
            f'<h3>{svc["title"]}</h3>'
            f'<p>{svc["desc"]}</p>'
            f'</div>\n'
        )

    # 评分
    rating_html = ""
    if rating:
        stars = "⭐" * int(rating) + ("☆" if rating % 1 >= 0.5 else "")
        rating_html = f'<div class="contact-item"><span class="ico">⭐</span> Google 评分: {rating} {stars}</div>'

    # 电话显示格式
    phone_display = phone if phone else "请致电咨询"
    website_short = website.replace("https://", "").replace("http://", "").rstrip("/") if website else ""
    website_short = website_short[:50] + ("…" if len(website_short) > 50 else "")

    # 地址编码
    import urllib.parse
    encoded_address = urllib.parse.quote(address or name, safe="")

    # 默认描述
    if not description:
        description = f"{name} 是一家专业的{category or '服务'}机构，致力于为客户提供优质服务。"

    # 渲染模板
    html = HTML_TEMPLATE.format(
        name=name,
        category=category or "本地商家",
        address=address or "上海市",
        phone=phone or "",
        phone_display=phone_display,
        website=website or "#",
        website_short=website_short or "暂无网站",
        description=description,
        cta_text=cta_text,
        services_html=services_html,
        rating_html=rating_html,
        encoded_address=encoded_address,
        **scheme,
    )

    # 保存
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    safe_name = "".join(c for c in name if c.isalnum() or c in " -_")[:30].strip()
    filepath = output_path / f"{safe_name}.html"
    filepath.write_text(html, encoding="utf-8")

    return str(filepath)


# ── 命令行 ─────────────────────────────────────────────

def main():
    if len(sys.argv) < 2:
        print("用法: python site_generator.py <商家JSON文件>")
        print("       python site_generator.py --json '{\"name\":\"XX餐厅\",\"category\":\"餐厅\",...}'")
        sys.exit(1)

    if sys.argv[1] == "--json":
        data = json.loads(sys.argv[2])
        businesses = [data] if isinstance(data, dict) else data
    else:
        with open(sys.argv[1], encoding="utf-8") as f:
            data = json.load(f)
        businesses = data if isinstance(data, list) else [data]

    for biz in businesses:
        path = generate_site(
            name=biz.get("name", "未命名商家"),
            category=biz.get("categories", [biz.get("category", "")])[0]
            if isinstance(biz.get("categories"), list) and biz["categories"]
            else biz.get("category", ""),
            address=biz.get("address", ""),
            phone=biz.get("phone", ""),
            website=biz.get("website", ""),
            description=biz.get("description", ""),
            rating=biz.get("google_rating"),
        )
        print(f"✅ {biz.get('name', 'Unknown')}: {path}")


if __name__ == "__main__":
    main()
