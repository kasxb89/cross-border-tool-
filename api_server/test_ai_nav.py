"""测试 AI 视觉导航：截图 → qwen2.5-vl 分析 → 点击"""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from playwright.async_api import async_playwright
from utils.scraper import browser as chrome_mgr
from utils.ai_navigator import analyze_page, click_product_by_ai, analyze_detail_page
from utils.human_behavior import human_rand_delay

SEARCH_URL = "https://s.1688.com/selloffer/offer_search.htm?keywords=%E5%85%85%E7%94%B5%E5%AE%9D&beginPage=1&pageSize=20"


async def main():
    print("Starting Chrome CDP...")
    proc = chrome_mgr.start_chrome()
    await asyncio.sleep(3)

    async with async_playwright() as p:
        b = await p.chromium.connect_over_cdp(chrome_mgr.get_cdp_url())
        page = b.contexts[0].pages[0] if b.contexts[0].pages else await b.contexts[0].new_page()

        # ==== 搜索页 ====
        print(f"\n{'='*60}")
        print("STEP 1: AI Analyzes Search Page")
        print(f"{'='*60}")
        await page.goto(SEARCH_URL, wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(5)

        analysis = await analyze_page(page)
        print(f"\n  Page: {analysis['page_type']}")
        print(f"  Shows: {analysis['what_page_shows'][:200]}")
        print(f"  Products: {analysis['product_count']} visible")
        print(f"  How to enter: {analysis['how_to_enter'][:150]}")
        print(f"  CSS hint: {analysis['css_suggestion'][:100]}")

        # ==== AI 点击商品 ====
        print(f"\n{'='*60}")
        print("STEP 2: AI-guided Click on Product")
        print(f"{'='*60}")
        clicked = await click_product_by_ai(page, product_index=0)
        print(f"  Click success: {clicked}")
        print(f"  Current URL: {page.url[:120]}")

        if "detail" not in page.url:
            print("\n  FAILED to enter detail page!")
            chrome_mgr.stop_chrome(proc)
            return

        # ==== 详情页分析 ====
        print(f"\n{'='*60}")
        print("STEP 3: AI Analyzes Detail Page")
        print(f"{'='*60}")
        detail = await analyze_detail_page(page)
        print(f"\n  Title: {detail.get('product_title_chinese', '?')[:60]}")
        print(f"  Price: {detail.get('price_range', '?')}")
        print(f"  MOQ: {detail.get('min_order', '?')}")
        print(f"  Ships from: {detail.get('shipping_from', '?')}")
        print(f"  Stock: {detail.get('stock_available', '?')}")
        print(f"  Confidence: {detail.get('confidence', '?')}")
        print(f"  Shipping info location: {detail.get('where_is_shipping_info', '?')}")
        print(f"  Stock info location: {detail.get('where_is_stock_info', '?')}")
        attrs = detail.get('attributes_visible', {})
        if attrs:
            print(f"  Attributes: {len(attrs)} fields")
            for k, v in list(attrs.items())[:5]:
                print(f"    {k}: {v}")
        desc = detail.get('description_visible', '')
        if desc:
            print(f"  Description: {len(desc)} chars")

    chrome_mgr.stop_chrome(proc)
    print(f"\n{'='*60}")
    print("TEST COMPLETE")
    print(f"{'='*60}")


if __name__ == "__main__":
    asyncio.run(main())
