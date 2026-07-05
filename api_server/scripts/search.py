"""
独立脚本：搜索 1688 商品并入库
用法：cd api_server && python -u scripts/search.py
"""
import asyncio, sys, os, json, re, random
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from playwright.async_api import async_playwright
import asyncpg
from config import get_settings
from utils.scraper import browser, search, navigation
from utils.scraper.detail import extract_offer_id, parse_price
from utils.human_behavior import human_scroll

async def main():
    settings = get_settings()
    pool = await asyncpg.create_pool(dsn=settings.database_url, min_size=1, max_size=3)

    print("Starting Chrome CDP...")
    chrome = browser.start_chrome()
    await asyncio.sleep(3)

    # 从数据库读取关键词
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT keyword, pages FROM keywords WHERE is_active = TRUE AND channel = '1688' ORDER BY id")
    keywords = [(r["keyword"], r["pages"]) for r in rows]
    print(f"Loaded {len(keywords)} keywords from DB")
    if not keywords:
        print("No active keywords in DB!")
        return

    total = 0

    async with async_playwright() as p:
        b = await p.chromium.connect_over_cdp(browser.get_cdp_url())
        page = b.contexts[0].pages[0] if b.contexts[0].pages else await b.contexts[0].new_page()

        # 登录检查
        await navigation.human_goto(page, "https://www.1688.com/")
        if "login" in page.url.lower():
            await page.goto("https://login.1688.com/member/signin.htm", timeout=30000)
            print(">>> PLEASE LOGIN IN BROWSER <<<")
            for i in range(60):
                await asyncio.sleep(5)
                if "login" not in page.url.lower() and "signin" not in page.url.lower():
                    print("Login OK!")
                    break
                if i % 6 == 5:
                    print(f"  waiting... ({(i+1)*5}s)")
        else:
            print("Already logged in")

        for kw, pages in keywords:
            print(f"\n=== Search: {kw} ===")
            try:
                ok = await search.search_keyword(page, kw)
                if not ok:
                    print("  search failed, skip")
                    continue

                await search.browse_results(page)
                await human_scroll(page, "up")
                await human_scroll(page, "up")

                items = await search.extract_search_results(page)
                print(f"  found {len(items)} results")

                saved = 0
                for item in items:
                    if not item.get("title") or item["title"] == "x":
                        continue
                    sid = extract_offer_id(item.get("href", ""))
                    if not sid:
                        continue

                    pmin, pmax = parse_price(item)

                    try:
                        async with pool.acquire() as conn:
                            await conn.fetchrow(
                                """INSERT INTO products_1688 (source_id, title, price_min, price_max, min_order,
                                   category, specs, images, source_url, raw_data)
                                   VALUES ($1,$2,$3,$4,$5,$6,$7::jsonb,$8::jsonb,$9,$10::jsonb)
                                   ON CONFLICT (source_id) DO UPDATE SET
                                   title=EXCLUDED.title, price_min=EXCLUDED.price_min,
                                   price_max=EXCLUDED.price_max,
                                   min_order=EXCLUDED.min_order, updated_at=NOW()""",
                                sid, item["title"][:200], pmin, pmax, 2, kw,
                                json.dumps({}, ensure_ascii=False),
                                json.dumps([item.get("img", "")] if item.get("img") else [], ensure_ascii=False),
                                item.get("href", ""),
                                json.dumps(item, ensure_ascii=False),
                            )
                        saved += 1
                    except Exception:
                        pass

                total += saved
                print(f"  saved: {saved}")
            except Exception as e:
                print(f"  error: {e}")

    browser.stop_chrome(chrome)
    await pool.close()
    print(f"\nDone! Total saved: {total}")


if __name__ == "__main__":
    asyncio.run(main())
