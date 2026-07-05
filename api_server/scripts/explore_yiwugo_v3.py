"""
探索义乌购 V3 — 监听 XHR/API 调用 + 等待 JS 渲染 + 尝试不同入口
"""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from playwright.async_api import async_playwright
from utils.scraper import browser, navigation
from utils.human_behavior import human_rand_delay, human_scroll

SCREENSHOT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "screenshots")
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

async def screenshot(page, name):
    path = os.path.join(SCREENSHOT_DIR, name)
    await page.screenshot(path=path)
    print(f"  [SCREENSHOT] {name}")

async def main():
    print("Starting Chrome CDP...")
    chrome = browser.start_chrome()
    await asyncio.sleep(3)

    # 收集所有 XHR/Fetch 请求
    api_calls = []

    async with async_playwright() as p:
        b = await p.chromium.connect_over_cdp(browser.get_cdp_url())
        page = b.contexts[0].pages[0] if b.contexts[0].pages else await b.contexts[0].new_page()

        # 监听网络请求
        page.on("request", lambda req: (
            api_calls.append({"url": req.url[:200], "method": req.method, "type": req.resource_type})
            if req.resource_type in ("xhr", "fetch") or "api" in req.url.lower() or "search" in req.url.lower()
            else None
        ))

        # ====== 方法1: 搜索页 + 长时间等待 JS 渲染 ======
        print("\n" + "="*60)
        print("METHOD 1: 搜索 '玩具' + 等 JS 渲染")
        print("="*60)
        api_calls.clear()
        await navigation.human_goto(page, "https://www.yiwugo.com/search/search.html?keyword=%E7%8E%A9%E5%85%B7")
        print(f"  URL: {page.url[:120]}")

        # 等足够久让 JS 加载
        for i in range(6):
            await human_scroll(page, "down")
            await human_rand_delay(1.0, 2.0)

        await screenshot(page, "yiwugo_v3_search_toy.png")

        # 检查 API calls
        print(f"  API calls captured: {len(api_calls)}")
        for ac in api_calls:
            print(f"    [{ac['type']}] {ac['method']} {ac['url'][:150]}")

        # 重新提取页面内容
        content = await page.evaluate("""
            () => {
                const result = {};

                // 所有文本块
                const texts = [];
                for (const el of document.querySelectorAll('li, .item, .product, [class*="card"], .list-item')) {
                    const t = el.textContent.trim();
                    if (t.length > 20 && t.length < 300) {
                        texts.push({cls: el.className?.substring(0,60)||'', text: t.substring(0,180)});
                        if (texts.length >= 15) break;
                    }
                }
                result.itemTexts = texts;

                // 所有链接
                const links = [];
                for (const a of document.querySelectorAll('a')) {
                    const h = a.href || '';
                    if (h && !h.startsWith('javascript') && !h.includes('yiwugo.com/#') && !h.includes('javascript:') && h.includes('yiwugo.com')) {
                        const t = (a.textContent || '').trim();
                        if (t.length > 3 && h.length > 30) {
                            links.push({text: t.substring(0,60), href: h.substring(0,200), cls: a.className?.substring(0,60)||''});
                            if (links.length >= 15) break;
                        }
                    }
                }
                result.links = links;

                // 搜 JSON 数据
                result.scripts = [];
                for (const s of document.querySelectorAll('script')) {
                    const txt = s.textContent || '';
                    if (txt.includes('product') || txt.includes('item')) {
                        result.scripts.push(txt.substring(0, 500));
                        if (result.scripts.length >= 3) break;
                    }
                }

                return result;
            }
        """)

        print(f"\n  Items found: {len(content['itemTexts'])}")
        for item in content['itemTexts'][:8]:
            print(f"    [{item['cls'][:40]}] {item['text'][:120]}")

        print(f"\n  Product links found: {len(content['links'])}")
        for link in content['links'][:8]:
            print(f"    [{link['cls'][:40]}] {link['text'][:50]}")
            print(f"     -> {link['href'][:150]}")

        print(f"\n  Script data blocks: {len(content['scripts'])}")

        # ====== 方法2: 商品列表页 ======
        print("\n" + "="*60)
        print("METHOD 2: 商品列表页 (product_list)")
        print("="*60)
        api_calls.clear()
        await navigation.human_goto(page, "https://www.yiwugo.com/product_list/i_1.html")
        await human_rand_delay(3.0, 5.0)
        for _ in range(4):
            await human_scroll(page, "down")
            await human_rand_delay(0.8, 1.5)

        await screenshot(page, "yiwugo_v3_product_list.png")
        print(f"  URL: {page.url[:120]}")
        print(f"  API calls: {len(api_calls)}")
        for ac in api_calls:
            print(f"    [{ac['type']}] {ac['method']} {ac['url'][:150]}")

        # 提取商品
        items2 = await page.evaluate("""
            () => {
                const result = [];
                for (const el of document.querySelectorAll('li, .item, .product, [class*="card"], div')) {
                    const t = el.textContent.trim();
                    const a = el.querySelector('a');
                    if (t.length > 30 && t.length < 300 && a && a.href && !a.href.endsWith('.html') === false) {
                        result.push({
                            text: t.substring(0, 200),
                            href: a.href?.substring(0, 200),
                        });
                        if (result.length >= 10) break;
                    }
                }
                return result;
            }
        """)
        print(f"  Product items: {len(items2)}")
        for item in items2:
            print(f"    {item['text'][:120]}")
            print(f"    -> {item.get('href','?')[:150]}")

        # ====== 方法3: 关键字品类页面 ======
        print("\n" + "="*60)
        print("METHOD 3: 品类分类页面")
        print("="*60)
        api_calls.clear()
        # 义乌购分类ID: 玩具=1011, 饰品=1001, 电子=1014 等
        await navigation.human_goto(page, "https://www.yiwugo.com/search/search.html?keyword=%E8%80%B3%E6%9C%BA&page=1")
        await human_rand_delay(3.0, 5.0)
        for _ in range(5):
            await human_scroll(page, "down")
            await human_rand_delay(0.5, 1.0)

        await screenshot(page, "yiwugo_v3_search_earphone.png")
        print(f"  URL: {page.url[:120]}")
        print(f"  API calls: {len(api_calls)}")
        for ac in api_calls:
            print(f"    [{ac['type']}] {ac['method']} {ac['url'][:150]}")

        # 最后一次全量提取
        final = await page.evaluate("""
            () => {
                // 搜全部可见文本
                const body = document.body.innerText;
                // 提取看起来像商品的行
                const lines = body.split('\\n').filter(l => l.trim().length > 5);
                return {totalLines: lines.length, sample: lines.slice(0, 50)};
            }
        """)
        print(f"\n  Body text lines: {final['totalLines']}")
        for line in final['sample'][:30]:
            print(f"    |{line[:130]}|")

    browser.stop_chrome(chrome)
    print("\n========== 探索完成！ ==========")


if __name__ == "__main__":
    asyncio.run(main())
