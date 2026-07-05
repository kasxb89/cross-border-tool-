"""
义乌购搜索入库脚本
流程：DB关键词 → 搜索商铺 → 进商铺提取商品列表 → 进详情页 → 入库
用法：cd api_server && python -u scripts/yiwugo_search.py
"""
import asyncio
import sys
import os
import json
import random

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from playwright.async_api import async_playwright
import asyncpg
from config import get_settings
from utils.scraper import browser, navigation
from utils.scraper.yiwugo_search import search_shop, browse_shop_results, extract_shop_list
from utils.scraper.yiwugo_detail import (
    open_shop_page, extract_shop_products,
    open_product_detail, extract_product_detail,
)
from utils.human_behavior import human_rand_delay, human_scroll

# ====== 配置 ======
MAX_SHOPS_PER_KEYWORD = 5    # 每个关键词最多进几个商铺
MAX_PRODUCTS_PER_SHOP = 20   # 每个商铺最多取几个商品
FETCH_DETAIL = True           # 是否进入商品详情页
TIMEOUT_SHOP = 45000          # 商铺页面超时


async def main():
    settings = get_settings()
    pool = await asyncpg.create_pool(dsn=settings.database_url, min_size=1, max_size=3)

    # 从数据库读取关键词
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT keyword, pages FROM keywords WHERE is_active = TRUE AND channel = 'yiwu' ORDER BY id"
        )
    keywords = [(r["keyword"], r["pages"]) for r in rows]
    print(f"Loaded {len(keywords)} yiwu keywords from DB")

    if not keywords:
        print("No active yiwu keywords in DB! Use POST /api/keywords to add some.")
        await pool.close()
        return

    print("Starting Chrome CDP...")
    chrome = browser.start_chrome()
    await asyncio.sleep(3)

    total_saved = 0

    async with async_playwright() as p:
        b = await p.chromium.connect_over_cdp(browser.get_cdp_url())
        page = b.contexts[0].pages[0] if b.contexts[0].pages else await b.contexts[0].new_page()

        for kw, pages in keywords:
            print(f"\n{'='*50}")
            print(f"SEARCH: {kw}")
            print(f"{'='*50}")

            try:
                # 1. 搜索商铺
                ok = await search_shop(page, kw)
                if not ok:
                    print(f"  search failed, skip")
                    continue

                await browse_shop_results(page)
                shops = await extract_shop_list(page)
                print(f"  shops found: {len(shops)}")

                if not shops:
                    print(f"  no shops, skip")
                    continue

                # 限制商铺数
                shops = shops[:MAX_SHOPS_PER_KEYWORD]
                kw_saved = 0

                # 2. 遍历商铺
                for si, shop in enumerate(shops):
                    shop_url = shop.get("shop_url", "")
                    shop_id = shop.get("shop_id", "")
                    shop_name = shop.get("shop_name", "")[:40]

                    if not shop_url:
                        continue

                    print(f"\n  --- Shop [{si+1}/{len(shops)}] {shop_name} ---")

                    try:
                        await open_shop_page(page, shop_url)

                        # 3. 提取商品列表（过滤关键词相关）
                        products = await extract_shop_products(page, keyword=kw)

                        if not products:
                            # 不相关，跳过
                            print(f"    no matching products for '{kw}'")
                            continue

                        print(f"    matching products: {len(products)}")
                        products = products[:MAX_PRODUCTS_PER_SHOP]

                        # 4. 遍历商品，进详情页
                        for pi, prod in enumerate(products):
                            pid = prod.get("product_id", "")
                            if not pid:
                                continue

                            print(f"    [{pi+1}/{len(products)}] {prod['title'][:50]}")

                            detail_images = []
                            description = ""
                            shipping_address = ""
                            stock = None
                            specs = []

                            if FETCH_DETAIL:
                                try:
                                    await open_product_detail(page, pid)

                                    # 浏览详情页
                                    for _ in range(random.randint(2, 4)):
                                        await human_scroll(page, "down")
                                        await human_rand_delay(0.3, 0.7)

                                    detail = await extract_product_detail(page)
                                    detail_images = detail.get("images", [])
                                    description = detail.get("description", "")
                                    shipping_address = detail.get("shipping_address", "")
                                    stock = detail.get("stock")
                                    specs = detail.get("specs", [])

                                    print(f"      imgs:{len(detail_images)} desc:{len(description)} addr:{shipping_address[:20]}")

                                except Exception as e:
                                    print(f"      detail error: {e}")

                            # 5. 组装数据入库
                            images = detail_images if detail_images else (
                                [prod["image"]] if prod.get("image") else []
                            )
                            # 也加上第二张图
                            if prod.get("image2") and prod["image2"] not in images:
                                images.append(prod["image2"])

                            source_url = f"https://www.yiwugo.com/product/detail/{pid}.html"
                            raw = {
                                "shop_name": shop_name,
                                "shop_url": shop_url,
                                "shop_id": shop_id,
                                "shipping_address": shipping_address,
                                "stock": stock,
                                "description": description,
                                "detail_specs": specs,
                                "metric": prod.get("metric", ""),
                                "sale_count": prod.get("sale_count", 0),
                            }

                            try:
                                async with pool.acquire() as conn:
                                    await conn.fetchrow(
                                        """INSERT INTO products_1688
                                           (source_id, title, price_min, price_max, min_order,
                                            category, specs, images, source_url, raw_data)
                                           VALUES ($1,$2,$3,$4,$5,$6,$7::jsonb,$8::jsonb,$9,$10::jsonb)
                                           ON CONFLICT (source_id) DO UPDATE SET
                                           title=EXCLUDED.title, price_min=EXCLUDED.price_min,
                                           price_max=EXCLUDED.price_max, min_order=EXCLUDED.min_order,
                                           images=EXCLUDED.images,
                                           raw_data=COALESCE(products_1688.raw_data,'{}'::jsonb)||EXCLUDED.raw_data,
                                           updated_at=NOW()""",
                                        f"yiwu_{pid}",
                                        prod["title"][:200],
                                        prod["price_min"],
                                        prod["price_max"],
                                        prod.get("min_order") or 1,
                                        kw,
                                        json.dumps(specs, ensure_ascii=False),
                                        json.dumps(images, ensure_ascii=False),
                                        source_url,
                                        json.dumps(raw, ensure_ascii=False),
                                    )
                                kw_saved += 1
                                total_saved += 1
                                print(f"      SAVED")

                            except Exception as e:
                                print(f"      db error: {e}")

                            # 商品间隔
                            await human_rand_delay(0.5, 1.5)

                        # 回到搜索结果或直接下一个商铺
                        await human_rand_delay(1.0, 2.0)

                    except Exception as e:
                        import traceback
                        print(f"    shop error: {e}")
                        traceback.print_exc()

                print(f"  keyword '{kw}' saved: {kw_saved}")

                # 每 3 个关键词长休息
                await human_rand_delay(3.0, 6.0)

            except Exception as e:
                print(f"  keyword error: {e}")
                import traceback
                traceback.print_exc()

    browser.stop_chrome(chrome)
    await pool.close()
    print(f"\n{'='*50}")
    print(f"DONE! Total saved: {total_saved}")
    print(f"{'='*50}")


if __name__ == "__main__":
    asyncio.run(main())
