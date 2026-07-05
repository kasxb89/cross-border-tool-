"""
AI 视觉导航器：截图 → qwen2.5-vl 分析 → DOM 查询定位 → 点击
不用硬编码 CSS 选择器，让 AI 看截图理解页面后指挥点击
"""
import asyncio
import base64
import io
import json
import os
from pathlib import Path
from PIL import Image
from utils.remote_ai_client import _curl, VISION_MODEL


async def screenshot(page) -> str:
    """截取当前页面"""
    ss_dir = Path(os.path.dirname(os.path.dirname(__file__))) / "screenshots"
    ss_dir.mkdir(parents=True, exist_ok=True)
    path = str(ss_dir / f"page_{int(asyncio.get_event_loop().time()*1000)}.png")
    await page.screenshot(path=path, full_page=False)
    return path


async def _encode_screenshot(filepath: str, max_size: int = 1200) -> str:
    if not os.path.isfile(filepath):
        return ""
    img = Image.open(filepath).convert("RGB")
    w, h = img.size
    if max(w, h) > max_size:
        ratio = max_size / max(w, h)
        img = img.resize((int(w * ratio), int(h * ratio)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


async def analyze_page(page) -> dict:
    """截图 → qwen2.5-vl 分析 → 返回页面理解和操作指南"""
    ss_path = await screenshot(page)
    b64 = await _encode_screenshot(ss_path)

    try:
        messages = [
            {"role": "system", "content": "You are a web scraping assistant. Analyze 1688 (Alibaba China) page screenshots. Return valid JSON only."},
            {"role": "user", "content": [
                {"type": "text", "text": f"""Analyze this 1688 page screenshot.

Current URL: {page.url}

Return JSON:
{{
  "page_type": "search_results | product_detail | login | captcha | homepage | other",
  "what_page_shows": "Chinese+English description of what's visible",
  "products_visible": true/false,
  "estimated_product_count": 0-60,
  "description_of_product_cards": "How does each product card look? Image position? Title position? Price visible?",
  "how_to_enter_detail": "What HTML element should be clicked to enter a product detail page? (e.g. the product image, the title link, the entire card)",
  "css_selector_suggestion": "Your best guess at a CSS selector to find product links (e.g. 'a[href*=\\\"detail\\\"]' or '.offer-card a')",
  "recommended_action": "What the robot should click next"
}}

Be specific about what you SEE. Don't guess selectors you can't verify."""},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
            ]}
        ]

        body = {"model": VISION_MODEL, "messages": messages, "temperature": 0.2, "max_tokens": 800}
        result = _curl("POST", "/v1/chat/completions", body)
        raw = result["choices"][0]["message"]["content"]
        analysis = _parse_json(raw, {})
    except Exception as e:
        analysis = {"error": str(e), "page_type": "unknown"}

    return {
        "screenshot": ss_path,
        "url": page.url,
        "page_type": analysis.get("page_type", "unknown"),
        "what_page_shows": analysis.get("what_page_shows", ""),
        "products_visible": analysis.get("products_visible", False),
        "product_count": analysis.get("estimated_product_count", 0),
        "card_description": analysis.get("description_of_product_cards", ""),
        "how_to_enter": analysis.get("how_to_enter_detail", ""),
        "css_suggestion": analysis.get("css_selector_suggestion", ""),
        "recommended_action": analysis.get("recommended_action", ""),
    }


async def click_product_by_ai(page, product_index: int = 0) -> bool:
    """
    AI 分析搜索结果页 → DOM 查询定位商品链接 → 人类点击
    """
    analysis = await analyze_page(page)

    if analysis["page_type"] != "search_results":
        print(f"  [AI] not search results: {analysis['page_type']}")
        return False

    print(f"  [AI] {analysis['what_page_shows'][:100]}...")
    print(f"  [AI] {analysis['product_count']} products visible")
    print(f"  [AI] enter by: {analysis['how_to_enter'][:100]}")

    # 用 AI 建议的 CSS 选择器找商品链接
    css_suggestion = analysis.get("css_suggestion", "")

    # 在页面上找商品详情链接
    links = await page.evaluate("""
        (suggestion) => {
            const links = [];
            const seen = new Set();

            // 先试 AI 建议的选择器
            if (suggestion) {
                try {
                    const els = document.querySelectorAll(suggestion);
                    for (const el of els) {
                        const href = el.href || el.getAttribute('href') || '';
                        if (href && !seen.has(href)) {
                            seen.add(href);
                            links.push({href: href, text: (el.textContent||'').trim().substring(0,60)});
                        }
                    }
                    if (links.length > 0) return links;
                } catch(e) {}
            }

            // 通用方法：找所有包含 offerId 的 detail 链接
            for (const a of document.querySelectorAll('a')) {
                const href = a.href || '';
                if (!href || seen.has(href)) continue;
                // 排除相似搜索、店铺、公司页面
                if (href.includes('similar_search') || href.includes('company_search') || href.includes('factory_search')) continue;
                const hasDetail = href.includes('detail.m.1688.com') || href.includes('detail.1688.com');
                const hasOffer = href.includes('/offer/') && !href.includes('offer_search');
                if (hasDetail || hasOffer) {
                    if (href.includes('offerId') || hasOffer) {
                        seen.add(href);
                        let text = (a.textContent||'').trim().substring(0, 60);
                        const card = a.closest('[class*="offer"]') || a.closest('[class*="card"]');
                        if (card) {
                            const titleEl = card.querySelector('[class*="title"], [class*="subject"], [class*="name"]');
                            if (titleEl && titleEl.textContent.trim().length > 5) {
                                text = titleEl.textContent.trim().substring(0, 60);
                            }
                        }
                        links.push({href: href, text: text});
                    }
                }
            }
            return links.slice(0, 20);
        }
    """, css_suggestion)

    if not links:
        print(f"  [AI] no product links found on page")
        # 打印页面链接帮助调试
        all_links = await page.evaluate("""
            () => {
                const l = [];
                for (const a of document.querySelectorAll('a[href]')) {
                    const h = a.href || '';
                    if (h && h.includes('1688.com')) l.push(h.substring(0,100));
                }
                return l.slice(0, 10);
            }
        """)
        print(f"  page links: {all_links}")
        return False

    if product_index >= len(links):
        product_index = 0

    target = links[product_index]
    print(f"  [AI] clicking product {product_index}: {target['text'][:50]}")

    # 人类点击
    from utils.human_behavior import human_click_selector, human_rand_delay

    # 用 offerId 构造选择器（最可靠）
    import re
    oid_match = re.search(r"offerId=(\d+)", target["href"])
    clicked = False
    if oid_match:
        offer_id = oid_match.group(1)
        # 诊断：检查元素是否存在、是否可见
        el_info = await page.evaluate(f"""
            () => {{
                const el = document.querySelector('a[href*="offerId={offer_id}"]');
                if (!el) return {{found: false, allLinks: [...document.querySelectorAll('a')].filter(a => a.href.includes('{offer_id}')).length}};
                const rect = el.getBoundingClientRect();
                return {{
                    found: true,
                    tag: el.tagName,
                    visible: rect.width > 0 && rect.height > 0,
                    x: rect.x, y: rect.y, w: rect.width, h: rect.height,
                    href: el.href.substring(0, 100),
                    clickable: window.getComputedStyle(el).pointerEvents !== 'none'
                }};
            }}
        """)
        print(f"  element info: {json.dumps(el_info)}")

        if el_info.get("found") and el_info.get("visible"):
            await page.evaluate(f"""
                () => {{
                    const el = document.querySelector('a[href*="offerId={offer_id}"]');
                    el.scrollIntoView({{behavior: 'smooth', block: 'center'}});
                }}
            """)
            await human_rand_delay(0.5, 0.8)

            try:
                # 用 Playwright 直接点击
                selector = f'a[href*="offerId={offer_id}"]'
                await page.click(selector, timeout=10000, force=True)
                clicked = True
                print(f"  force clicked via Playwright")
            except Exception as e:
                print(f"  Playwright click failed: {e}")

            # 如果 URL 没变，尝试 JavaScript 直接跳转
            if "detail" not in page.url:
                await page.evaluate(f"""
                    () => {{
                        const el = document.querySelector('a[href*="offerId={offer_id}"]');
                        if (el && el.href) window.location.href = el.href;
                    }}
                """)
                await human_rand_delay(2, 3)
                clicked = "detail" in page.url
                print(f"  JS navigation: {clicked}")

    if not clicked:
        try:
            print(f"  fallback: navigating to {target['href'][:80]}")
            await page.goto(target["href"], wait_until="domcontentloaded", timeout=30000)
            clicked = True
        except Exception as e:
            print(f"  goto failed: {e}")

    if clicked:
        await human_rand_delay(1.5, 3.0)

    return "detail" in page.url


async def analyze_detail_page(page) -> dict:
    """AI 分析详情页，找出发货地址、库存等在页面上哪里"""
    analysis = await analyze_page(page)

    # 用 AI 理解详情页后提取数据
    ss_path = analysis["screenshot"]
    b64 = await _encode_screenshot(ss_path)

    try:
        messages = [
            {"role": "system", "content": "You are a data extraction assistant for 1688 product detail pages. Return valid JSON only."},
            {"role": "user", "content": [
                {"type": "text", "text": """Look at this 1688 product detail page screenshot.

Current URL: """ + page.url + """

Return JSON with data you can SEE on the page:
{
  "product_title_chinese": "the product name in Chinese",
  "price_range": "e.g. 5.00-15.00 CNY",
  "min_order": "e.g. 2 pieces minimum",
  "shipping_from": "e.g. 广东深圳 — city/province if visible",
  "stock_available": "e.g. 9999 pieces — if visible",
  "attributes_visible": {"key": "value", ...},
  "description_visible": "visible text about the product",
  "where_is_shipping_info": "describe WHERE on the page the shipping address is displayed (top/middle/bottom/left/right/not visible)",
  "where_is_stock_info": "describe WHERE stock quantity is displayed or 'not visible'",
  "confidence": 0.0-1.0
}"""},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
            ]}
        ]

        body = {"model": VISION_MODEL, "messages": messages, "temperature": 0.1, "max_tokens": 600}
        result = _curl("POST", "/v1/chat/completions", body)
        raw = result["choices"][0]["message"]["content"]
        detail = _parse_json(raw, {})
    except Exception as e:
        detail = {"error": str(e)}

    detail["page_analysis"] = analysis
    return detail


def _parse_json(content: str, default=None):
    import re
    cleaned = content.strip()
    if cleaned.startswith("```"):
        parts = cleaned.split("```")
        cleaned = parts[1] if len(parts) >= 2 else cleaned
        if cleaned.startswith("json"):
            cleaned = cleaned[4:]
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        m = re.search(r'\{.*\}', cleaned, re.DOTALL)
        if m:
            try:
                return json.loads(m.group())
            except json.JSONDecodeError:
                pass
    return default if default is not None else {}
