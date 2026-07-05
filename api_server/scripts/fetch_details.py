"""
独立脚本：遍历商品，点击进入详情页，提取完整数据并入库
用法：cd api_server && python -u scripts/fetch_details.py
"""
import asyncio, sys, os, json, re, random, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from playwright.async_api import async_playwright
import asyncpg
from config import get_settings
from utils.scraper import browser, search, detail, navigation
from utils.human_behavior import human_scroll

# ====== 配置 ======
KEYWORD = "充电宝"       # 从哪个关键词的商品取详情
MAX_PRODUCTS = 3          # 测试用，每次最多处理几个


async def main():
    settings = get_settings()
    pool = await asyncpg.create_pool(dsn=settings.database_url, min_size=1, max_size=3)

    # 取需要详情的商品
    async with pool.acquire() as conn:
        products = await conn.fetch("""
            SELECT id, source_id, source_url, category, title FROM products_1688
            WHERE category = $1 AND source_url IS NOT NULL
            ORDER BY id LIMIT $2
        """, KEYWORD, MAX_PRODUCTS)
    print(f"Products to process: {len(products)}")

    if not products:
        print("No products found. Run scripts/search.py first.")
        await pool.close()
        return

    print("Starting Chrome CDP...")
    chrome = browser.start_chrome()
    await asyncio.sleep(3)

    updated = 0
    failed = 0

    async with async_playwright() as p:
        b = await p.chromium.connect_over_cdp(browser.get_cdp_url())
        page = b.contexts[0].pages[0] if b.contexts[0].pages else await b.contexts[0].new_page()

        # 先打开搜索结果页（作为起点，方便点击）
        search_url = (
            f"https://s.1688.com/selloffer/offer_search.htm"
            f"?keywords={urllib.parse.quote(KEYWORD)}&beginPage=1&pageSize=40"
        )
        await navigation.human_goto(page, search_url)
        await search.browse_results(page)
        await human_scroll(page, "up")
        await human_scroll(page, "up")

        for i, prod in enumerate(products):
            pid = prod["id"]
            sid = prod["source_id"]
            title = prod.get("title", "")[:50]

            print(f"\n--- [{i+1}/{len(products)}] id={pid} sid={sid} ---")
            print(f"  {title}")

            try:
                # === 点击商品卡片进入详情页 ===
                clicked = await search.click_product_card(page, sid)
                if not clicked:
                    # fallback: 直接跳转
                    url = prod.get("source_url", "")
                    if url:
                        await navigation.human_goto(page, url)
                    else:
                        print("  skip: no URL")
                        failed += 1
                        continue

                print(f"  detail page loaded")

                # === 浏览详情页 ===
                await detail.browse_detail(page)

                # === 提取数据 ===
                data = await detail.extract_all(page)

                pmin = data.get("price_min") or 10.0
                pmax = data.get("price_max") or 20.0
                moq = data.get("min_order") or 2

                print(f"  price: {pmin}-{pmax}  moq: {moq}")
                print(f"  shipping: {data.get('shipping_address', '?')}")
                print(f"  attrs: {len(data.get('product_attributes', {}))}  specs: {len(data.get('specs', []))}")
                print(f"  imgs: {len(data.get('images', []))}  stock: {data.get('stock', '?')}")
                print(f"  desc: {len(data.get('description', ''))} chars")

                # === 组装 raw_data ===
                raw = {
                    "shipping_address": data.get("shipping_address", ""),
                    "product_attributes": data.get("product_attributes", {}),
                    "stock": data.get("stock"),
                    "description": data.get("description", ""),
                    "detail_specs": data.get("specs", []),
                }

                # === 更新数据库 ===
                async with pool.acquire() as conn:
                    await conn.execute(
                        """UPDATE products_1688 SET
                           price_min=$1, price_max=$2, min_order=$3,
                           images=$4::jsonb, specs=$5::jsonb,
                           raw_data=COALESCE(raw_data,'{}'::jsonb)||$6::jsonb,
                           updated_at=NOW()
                           WHERE id=$7""",
                        pmin, pmax, moq,
                        json.dumps(data.get("images", []), ensure_ascii=False),
                        json.dumps(data.get("specs", []), ensure_ascii=False),
                        json.dumps(raw, ensure_ascii=False),
                        pid,
                    )
                updated += 1
                print(f"  ✅ SAVED")

            except Exception as e:
                failed += 1
                import traceback
                print(f"  ❌ FAIL: {e}")
                traceback.print_exc()

            # === 回搜索结果页 ===
            if i < len(products) - 1:
                wait = random.uniform(2.0, 4.0)
                print(f"  (back to search, {wait:.0f}s...)")
                await asyncio.sleep(wait)
                await navigation.go_back(page)
                # 如果还在详情页，直接跳转
                if "detail" in page.url:
                    await navigation.human_goto(page, search_url)
                await search.browse_results(page)
                await human_scroll(page, "up")
                await human_scroll(page, "up")

    browser.stop_chrome(chrome)
    await pool.close()
    print(f"\nDone! updated={updated} failed={failed}")


if __name__ == "__main__":
    asyncio.run(main())
