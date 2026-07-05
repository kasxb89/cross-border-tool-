"""
1688 搜索页交互：打字搜索、浏览结果、提取商品链接
"""
import re
import random
import urllib.parse
from utils.human_behavior import (
    human_rand_delay, human_click_selector,
    human_wander, human_type_in, human_scroll,
)


async def search_keyword(page, keyword: str) -> bool:
    """
    在 1688 首页搜索关键词。
    方式：打开首页 → 点搜索框 → 人类打字 → 回车 → 等结果。
    返回 True 表示到达搜索结果页。
    """
    # 回到首页
    from utils.scraper.navigation import human_goto
    await human_goto(page, "https://www.1688.com/")
    await human_rand_delay(1.0, 2.5)

    # 点搜索框
    await human_click_selector(page, "#alisearch-input", offset_range=(-0.25, 0.25))
    await human_rand_delay(0.2, 0.5)

    # 人类打字
    await human_type_in(page, "#alisearch-input", keyword, min_delay=40, max_delay=130)
    await human_rand_delay(0.3, 0.8)

    # 偶尔鼠标游荡
    if random.random() < 0.4:
        await human_wander(page)
        await human_click_selector(page, "#alisearch-input", offset_range=(-0.2, 0.2))

    await page.keyboard.press("Enter")
    await human_rand_delay(0.3, 0.6)

    # 等搜索结果加载，轮询 URL
    for _ in range(20):
        cur = page.url
        if "offer_search" in cur or "selloffer" in cur:
            return True
        if "punish" in cur:
            print("  ⚠ x5sec verification...")
        await asyncio.sleep(random.uniform(1.5, 3.0))

    # Fallback：直接跳转搜索 URL
    cur = page.url
    print(f"  search failed, current URL: {cur[:80]}")
    if "offer_search" not in cur and "selloffer" not in cur:
        fallback_url = (
            f"https://s.1688.com/selloffer/offer_search.htm"
            f"?keywords={urllib.parse.quote(keyword)}&beginPage=1&pageSize=40"
        )
        from utils.scraper.navigation import human_goto as _goto
        await _goto(page, fallback_url)
        # 等结果
        for _ in range(10):
            if "offer_search" in page.url or "selloffer" in page.url:
                return True
            await asyncio.sleep(random.uniform(1.0, 2.0))

    return "offer_search" in page.url or "selloffer" in page.url


async def browse_results(page):
    """模拟人类浏览搜索结果"""
    import random
    from utils.human_behavior import human_rand_delay, human_wander, human_scroll

    await human_rand_delay(0.8, 2.0)
    await human_wander(page)

    for _ in range(random.randint(3, 6)):
        await human_scroll(page, "down")
        await human_rand_delay(0.4, 1.5)
        if random.random() < 0.3:
            await human_wander(page)
            await human_rand_delay(0.5, 1.8)

    if random.random() < 0.4:
        await human_scroll(page, "up")
        await human_rand_delay(0.3, 0.8)

    await human_scroll(page, "down")
    await human_rand_delay(0.3, 0.8)


async def extract_search_results(page):
    """从搜索结果页提取商品列表，返回 [{title, href, img, price}]"""
    items = await page.evaluate("""
        () => {
            const results = [], seen = new Set();
            for (const link of document.querySelectorAll('a')) {
                const href = link.href || '';
                if (!href || seen.has(href)) continue;
                if (!href.includes('detail.m.1688.com') && !href.includes('detail.1688.com')) continue;
                if (!href.includes('offerId')) continue;
                seen.add(href);

                let title = link.getAttribute('title') || link.getAttribute('aria-label') || '';
                if (!title || title.length < 5) {
                    let card = link.closest('[class*="offer"]') || link.closest('[class*="card"]') || link.parentElement?.parentElement;
                    for (const cls of ['title','subject','name','desc']) {
                        const el = (card||document).querySelector('[class*="'+cls+'"]');
                        if (el && el.textContent.trim().length > 5) {
                            title = el.textContent.trim().substring(0,150);
                            break;
                        }
                    }
                    if (!title || title.length < 5) title = link.textContent.trim().substring(0,150);
                }

                let img = '';
                const card = link.closest('[class*="offer"]') || link;
                const imgEl = card.querySelector('img');
                if (imgEl) img = imgEl.src || imgEl.getAttribute('data-src') || '';

                let pt = '';
                const pEl = card.querySelector('[class*="price"]');
                if (pEl) pt = pEl.textContent.trim() || '';

                results.push({
                    title: title.substring(0,150) || 'x',
                    href: href,
                    img: img,
                    price: pt
                });
                if (results.length >= 40) break;
            }
            return results;
        }
    """)
    return items


async def click_product_card(page, offer_id: str) -> bool:
    """
    在搜索结果页找到指定商品卡片并点击进入详情页。
    用 offerId 定位链接，scrollIntoView 确保可见，然后人类点击。
    """
    # 先滚动让卡片可见
    found = await page.evaluate(f"""
        () => {{
            for (const a of document.querySelectorAll('a')) {{
                if (a.href && a.href.includes('{offer_id}')) {{
                    let card = a.closest('[class*="offer"]') || a.closest('[class*="card"]') || a;
                    card.scrollIntoView({{behavior: 'smooth', block: 'center'}});
                    return true;
                }}
            }}
            return false;
        }}
    """)
    if not found:
        return False

    await human_rand_delay(0.3, 0.6)

    # 人类点击链接
    selector = f'a[href*="{offer_id}"]'
    try:
        await human_click_selector(page, selector, offset_range=(-0.25, 0.25))
    except Exception:
        return False

    # 等详情页加载
    for _ in range(15):
        cur = page.url
        if "detail" in cur or "offer" in cur:
            await human_rand_delay(1.0, 2.0)
            return True
        await asyncio.sleep(random.uniform(0.5, 1.0))

    return False


# asyncio is used in search_keyword
import asyncio
