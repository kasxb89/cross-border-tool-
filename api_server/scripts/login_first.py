"""强制打开 1688 登录页，等用户手动登录"""
import asyncio, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from playwright.async_api import async_playwright
from utils.scraper import browser as chrome_mgr, navigation

async def main():
    print("Starting Chrome CDP...")
    proc = chrome_mgr.start_chrome()
    await asyncio.sleep(3)

    async with async_playwright() as p:
        b = await p.chromium.connect_over_cdp(chrome_mgr.get_cdp_url())
        page = b.contexts[0].pages[0] if b.contexts[0].pages else await b.contexts[0].new_page()

        # 强制打开登录页
        print("Opening login page...")
        await page.goto("https://login.1688.com/member/signin.htm", wait_until="domcontentloaded", timeout=60000)
        print("\n" + "="*60)
        print("  PLEASE LOG IN TO 1688 IN THE BROWSER WINDOW")
        print("  登录后会自动检测，完成后可以关闭窗口")
        print("="*60 + "\n")

        # 等登录成功（离开登录页）
        for i in range(120):  # 最多 10 分钟
            await asyncio.sleep(5)
            cur = page.url
            if "login" not in cur.lower() and "signin" not in cur.lower():
                print(f"Login detected! Current: {cur[:80]}")
                break
            if i % 12 == 0 and i > 0:
                print(f"  waiting... ({i*5}s)")

        # 验证：搜索一次测试
        print("\nTesting search...")
        await page.goto("https://s.1688.com/selloffer/offer_search.htm?keywords=%E5%85%85%E7%94%B5%E5%AE%9D&beginPage=1&pageSize=5", wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(8)

        # 截图看结果
        ss = await page.screenshot(path="screenshots/login_test.png")
        print(f"Screenshot saved: screenshots/login_test.png")
        print(f"Current URL: {page.url[:100]}")

        # 检查结果
        import re
        titles = await page.evaluate("""
            () => {
                const titles = [];
                for (const a of document.querySelectorAll('a')) {
                    const h = a.href || '';
                    if (h.includes('detail.1688.com') || h.includes('detail.m.1688.com')) {
                        if (h.includes('offerId')) {
                            titles.push((a.closest('[class*="offer"]')||a).textContent.trim().substring(0,50));
                        }
                    }
                }
                return titles.slice(0, 5);
            }
        """)
        print(f"\nFound {len(titles)} product links:")
        for t in titles:
            print(f"  - {t}")

    print("\nDone! Login state saved.")
    chrome_mgr.stop_chrome(proc)

if __name__ == "__main__":
    asyncio.run(main())
