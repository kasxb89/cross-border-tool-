"""
截图脚本：依次点击侧边栏菜单截图
"""
import asyncio, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'api_server'))
from playwright.async_api import async_playwright
from utils.scraper import browser as chrome_mgr

FRONTEND = "http://localhost:3000"
DOCS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "docs", "screenshots")
os.makedirs(DOCS_DIR, exist_ok=True)

MENU_ITEMS = [
    ("选品", "01-sourcing"),
    ("商品列表", "02-products"),
    ("AI 改文案", "03-copy"),
    ("AI 定价", "04-pricing"),
    ("AI 生图", "05-genimg"),
    ("上架 eBay", "06-ebay"),
]

async def main():
    print("Starting Chrome...")
    chrome = chrome_mgr.start_chrome()
    await asyncio.sleep(3)

    async with async_playwright() as p:
        b = await p.chromium.connect_over_cdp(chrome_mgr.get_cdp_url())
        page = b.contexts[0].pages[0] if b.contexts[0].pages else await b.contexts[0].new_page()

        await page.goto(FRONTEND, wait_until="networkidle", timeout=30000)
        await asyncio.sleep(2)

        for label, filename in MENU_ITEMS:
            print(f"[{label}] → {filename}.png")
            try:
                # 点击侧边栏菜单项
                await page.click(f'a.nav-item:has-text("{label}")', timeout=5000)
                await asyncio.sleep(2)
                await page.screenshot(path=os.path.join(DOCS_DIR, f"{filename}.png"), full_page=True)
                print(f"  OK")
            except Exception as e:
                print(f"  FAIL: {e}")

    chrome_mgr.stop_chrome(chrome)
    print("Done!")

if __name__ == "__main__":
    asyncio.run(main())
