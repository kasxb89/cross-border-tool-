"""
快速调试 extract_shop_products — 确认提取逻辑
"""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from playwright.async_api import async_playwright
from utils.scraper import browser, yiwugo_detail

async def main():
    print("Starting Chrome CDP...")
    chrome = browser.start_chrome()
    await asyncio.sleep(3)

    async with async_playwright() as p:
        b = await p.chromium.connect_over_cdp(browser.get_cdp_url())
        page = b.contexts[0].pages[0] if b.contexts[0].pages else await b.contexts[0].new_page()

        # 打开义乌市讯音电子的商铺
        url = "https://www.yiwugo.com/hu/021808809.html"
        print(f"Opening: {url}")
        await page.goto(url, wait_until="domcontentloaded", timeout=45000)
        await asyncio.sleep(4)

        print(f"URL: {page.url}")
        print(f"Title: {await page.title()}")

        # 手动执行 extract 逻辑，加调试
        raw = await page.evaluate("""
            () => {
                const result = {};
                const scripts = document.querySelectorAll('script');
                result.scriptCount = scripts.length;

                for (let i = 0; i < scripts.length; i++) {
                    const txt = scripts[i].textContent || '';
                    if (txt.includes('__INITIAL_STATE__')) {
                        result.scriptIndex = i;
                        result.scriptLen = txt.length;

                        // 方式1: 原 regex
                        const m1 = txt.match(/__INITIAL_STATE__\s*=\s*(\{.*?\});/s);
                        result.regexMatch1 = !!m1;
                        if (m1) result.regexMatch1Len = m1[1].length;

                        // 方式2: 手动找括号
                        const start = txt.indexOf('{');
                        if (start >= 0) {
                            let depth = 0, end = -1;
                            for (let j = start; j < txt.length; j++) {
                                if (txt[j] === '{') depth++;
                                if (txt[j] === '}') {
                                    depth--;
                                    if (depth === 0) { end = j; break; }
                                }
                            }
                            result.braceStart = start;
                            result.braceEnd = end;
                            if (end > 0) {
                                const jsonStr = txt.substring(start, end + 1);
                                try {
                                    const data = JSON.parse(jsonStr);
                                    result.jsonParsed = true;
                                    result.hasProductListData = 'productListData' in data;
                                    if (data.productListData) {
                                        result.productCount = (data.productListData.productdetaillist || []).length;
                                        result.firstTitle = (data.productListData.productdetaillist || [])[0]?.title || '';
                                    }
                                } catch(e) {
                                    result.jsonError = e.message.substring(0, 100);
                                    result.jsonPreview = jsonStr.substring(0, 200);
                                }
                            }
                        }
                        break;
                    }
                }
                return result;
            }
        """)

        print(f"\nScript analysis:")
        for k, v in raw.items():
            print(f"  {k}: {v}")

        # 用 extract_shop_products 函数测试
        print(f"\n--- yiwugo_detail.extract_shop_products ---")
        products = await yiwugo_detail.extract_shop_products(page, keyword=None)
        print(f"Products (no filter): {len(products)}")
        for p in products[:3]:
            print(f"  {p['title'][:60]}")

        products2 = await yiwugo_detail.extract_shop_products(page, keyword="蓝牙耳机")
        print(f"\nProducts (filter '蓝牙耳机'): {len(products2)}")
        for p in products2[:5]:
            print(f"  {p['title'][:60]}")

    browser.stop_chrome(chrome)
    print("\nDone!")

if __name__ == "__main__":
    asyncio.run(main())
