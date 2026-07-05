"""快速诊断：搜索页到底显示什么"""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from playwright.async_api import async_playwright
from utils.scraper import browser as chrome_mgr
from utils.human_behavior import human_scroll, human_rand_delay
from utils.ai_navigator import analyze_page

async def main():
    proc = chrome_mgr.start_chrome()
    await asyncio.sleep(3)

    async with async_playwright() as p:
        b = await p.chromium.connect_over_cdp(chrome_mgr.get_cdp_url())
        page = b.contexts[0].pages[0] if b.contexts[0].pages else await b.contexts[0].new_page()

        # 先打开首页（更像人）
        print("Opening 1688 homepage...")
        await page.goto("https://www.1688.com/", wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(3)

        # 如果有验证码，等用户手动过
        if "punish" in page.url or "verify" in page.url:
            print("\n*** CAPTCHA detected! Please solve it in the browser ***")
            print("*** Waiting for you to complete verification... ***")
            for i in range(60):
                await asyncio.sleep(3)
                if "punish" not in page.url and "verify" not in page.url:
                    print("CAPTCHA passed!")
                    break
                if i % 10 == 9:
                    print(f"  still waiting... ({(i+1)*3}s)")

        # 直接用搜索URL
        import urllib.parse
        kw_encoded = urllib.parse.quote("充电宝")
        print(f"Going to search URL for: 充电宝")
        await page.goto(f"https://s.1688.com/selloffer/offer_search.htm?keywords={kw_encoded}",
            wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(5)

        # 再查验证码
        if "punish" in page.url:
            print("\n*** CAPTCHA on search page! Please solve it ***")
            for i in range(60):
                await asyncio.sleep(3)
                if "punish" not in page.url:
                    print("CAPTCHA passed!")
                    break

        # 人类浏览
        for _ in range(4):
            await human_scroll(page, "down")
            await human_rand_delay(0.3, 0.8)
        await human_scroll(page, "up")
        await asyncio.sleep(2)

        print(f"URL: {page.url[:120]}")
        print(f"Title: {await page.title()}")

        # 直接看 detail.1688.com 链接的实际 href
        detail_samples = await page.evaluate("""() => {
            var samples = [];
            var links = document.querySelectorAll('a');
            for (var i = 0; i < links.length && samples.length < 15; i++) {
                var h = links[i].href || '';
                if (h.indexOf('detail.1688.com') > -1) {
                    samples.push(h.substring(0, 200));
                }
            }
            return samples;
        }""")
        print(f"\nDetail link samples ({len(detail_samples)}):")
        for h in detail_samples[:10]:
            print(f"  {h}")

        # 也看 offer links
        offer_samples = await page.evaluate("""() => {
            var samples = [];
            var links = document.querySelectorAll('a');
            for (var i = 0; i < links.length && samples.length < 15; i++) {
                var h = links[i].href || '';
                if (h.indexOf('/offer/') > -1 && h.indexOf('offer_search') === -1) {
                    samples.push(h.substring(0, 200));
                }
            }
            return samples;
        }""")
        print(f"\nOffer link samples ({len(offer_samples)}):")
        for h in offer_samples[:10]:
            print(f"  {h}")

        # AI 分析
        print("\n=== AI Analysis ===")
        analysis = await analyze_page(page)
        print(f"  Type: {analysis['page_type']}")
        print(f"  Shows: {analysis['what_page_shows'][:200]}")
        print(f"  Products: {analysis['product_count']}")

    chrome_mgr.stop_chrome(proc)

if __name__ == "__main__":
    asyncio.run(main())
