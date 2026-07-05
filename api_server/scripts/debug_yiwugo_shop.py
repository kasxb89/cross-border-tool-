"""
快速调试：直接打开展示的商铺页面，检查 __INITIAL_STATE__ 提取
"""
import asyncio, sys, os, json, re
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from playwright.async_api import async_playwright
from utils.scraper import browser

async def main():
    print("Starting Chrome CDP...")
    chrome = browser.start_chrome()
    await asyncio.sleep(3)

    async with async_playwright() as p:
        b = await p.chromium.connect_over_cdp(browser.get_cdp_url())
        page = b.contexts[0].pages[0] if b.contexts[0].pages else await b.contexts[0].new_page()

        # 测试1：正确的商铺 URL（来自V4成功打开的）
        test_urls = [
            "https://www.yiwugo.com/hu/730751.html",
            "https://www.yiwugo.com/hu/021808809.html",  # 原始搜索提取的
            "https://www.yiwugo.com/hu/21808809.html",    # 去掉前导零
        ]

        for url in test_urls:
            print(f"\n{'='*50}")
            print(f"TEST: {url}")
            print(f"{'='*50}")
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                print(f"  URL: {page.url[:120]}")
                print(f"  Title: {await page.title()}")

                await asyncio.sleep(3)

                # 检查 __INITIAL_STATE__
                state_raw = await page.evaluate("""
                    () => {
                        for (const s of document.querySelectorAll('script')) {
                            const txt = s.textContent || '';
                            if (txt.includes('__INITIAL_STATE__')) {
                                return {found: true, length: txt.length, preview: txt.substring(0, 500)};
                            }
                        }
                        return {found: false};
                    }
                """)
                print(f"  __INITIAL_STATE__ found: {state_raw.get('found')}")
                if state_raw.get('found'):
                    print(f"    length: {state_raw['length']}")
                    print(f"    preview: {state_raw['preview'][:300]}")

                # 检查是否有 productListData
                has_products = await page.evaluate("""
                    () => {
                        for (const s of document.querySelectorAll('script')) {
                            const txt = s.textContent || '';
                            if (txt.includes('productListData')) {
                                return {found: true, preview: txt.substring(txt.indexOf('productListData')-50, txt.indexOf('productListData')+300)};
                            }
                            if (txt.includes('productdetaillist')) {
                                return {found: true, preview: txt.substring(txt.indexOf('productdetaillist')-50, txt.indexOf('productdetaillist')+300)};
                            }
                        }
                        return {found: false};
                    }
                """)
                print(f"  productListData: {has_products.get('found')}")
                if has_products.get('found'):
                    print(f"    {has_products['preview'][:300]}")

                # 检查页面主要内容
                body_preview = await page.evaluate("() => document.body.innerText.substring(0, 500)")
                print(f"  Body preview: {body_preview[:300]}")

            except Exception as e:
                print(f"  ERROR: {e}")

    browser.stop_chrome(chrome)
    print("\nDone!")

if __name__ == "__main__":
    asyncio.run(main())
