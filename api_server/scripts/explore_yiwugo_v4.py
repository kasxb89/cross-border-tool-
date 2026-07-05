"""
探索义乌购 V4 — 直接调 API + 详情页 + 搜索API
"""
import asyncio, sys, os, json, urllib.parse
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

    async with async_playwright() as p:
        b = await p.chromium.connect_over_cdp(browser.get_cdp_url())
        page = b.contexts[0].pages[0] if b.contexts[0].pages else await b.contexts[0].new_page()

        # ====== Step 1: 先访问首页获取 cookies ======
        print("\n" + "="*60)
        print("STEP 1: 获取 cookies + 拦截 API")
        print("="*60)
        await navigation.human_goto(page, "https://www.yiwugo.com/")
        await human_rand_delay(2.0, 3.0)

        # ====== Step 2: 用 page.evaluate 调 API ======
        print("\n" + "="*60)
        print("STEP 2: 通过浏览器 fetch API 获取商品列表")
        print("="*60)

        # API 1: 商品列表
        resp1 = await page.evaluate("""
            async () => {
                try {
                    const r = await fetch('/api/product/list3.htm?st=0&pageSize=5&appid=6&cpage=1');
                    const text = await r.text();
                    return {status: r.status, text: text.substring(0, 3000)};
                } catch(e) {
                    return {error: e.message};
                }
            }
        """)
        print(f"  Product list API: {resp1.get('status','?')}")
        if 'text' in resp1:
            print(f"  Response: {resp1['text'][:2000]}")

        # API 2: 搜索 API
        # 尝试不同的搜索 API 端点
        search_urls = [
            "/api/search/search.htm?keyword=%E5%85%85%E7%94%B5%E5%AE%9D&pageSize=20&cpage=1",
            "/api/search/list.htm?keyword=%E5%85%85%E7%94%B5%E5%AE%9D&pageSize=20&cpage=1",
            "/api/search/product.htm?keyword=%E5%85%85%E7%94%B5%E5%AE%9D&pageSize=20&cpage=1",
            "/api/search/search3.htm?keyword=%E5%85%85%E7%94%B5%E5%AE%9D&pageSize=20&cpage=1",
        ]
        for surl in search_urls:
            resp = await page.evaluate(f"""
                async () => {{
                    try {{
                        const r = await fetch('{surl}');
                        const text = await r.text();
                        return {{status: r.status, len: text.length, text: text.substring(0, 500)}};
                    }} catch(e) {{
                        return {{error: e.message}};
                    }}
                }}
            """)
            print(f"  {surl}: status={resp.get('status','?')} len={resp.get('len','?')}")
            if resp.get('len', 0) > 100:
                print(f"    -> {resp['text'][:300]}")

        # ====== Step 3: 打开一个详情页 ======
        print("\n" + "="*60)
        print("STEP 3: 详情页 /hu/730751.html")
        print("="*60)
        await navigation.human_goto(page, "https://www.yiwugo.com/hu/730751.html")
        await human_rand_delay(3.0, 5.0)
        for _ in range(4):
            await human_scroll(page, "down")
            await human_rand_delay(0.5, 1.0)
        await screenshot(page, "yiwugo_v4_detail.png")

        detail = await page.evaluate("""
            () => {
                const data = {url: location.href};
                data.title = document.title;

                // 标题
                for (const s of ['h1','h2','[class*="title"]','[class*="name"]','.pro-title','.goods-name']) {
                    const el = document.querySelector(s);
                    if (el && el.textContent.trim().length > 3) {
                        data.heading = el.textContent.trim().substring(0,150);
                        data.headingSelector = s;
                        break;
                    }
                }

                // 价格
                const prices = [];
                for (const el of document.querySelectorAll('[class*="price"], .price, span, em')) {
                    const t = el.textContent.trim();
                    if (t.match(/[¥￥$]?\s*\d+\.?\d*/) && t.length < 30) {
                        prices.push(t);
                        if (prices.length >= 6) break;
                    }
                }
                data.prices = prices;

                // 所有图片（非icon非logo）
                const imgs = [];
                for (const img of document.querySelectorAll('img')) {
                    const src = img.src || '';
                    if (src && src.length > 50 && !src.includes('icon') && !src.includes('logo') && !src.includes('phb') && !src.includes('static')) {
                        imgs.push(src.substring(0, 200));
                        if (imgs.length >= 15) break;
                    }
                }
                data.images = imgs;

                // 规格/属性
                const specs = [];
                for (const el of document.querySelectorAll('[class*="spec"], [class*="attr"], [class*="param"], [class*="sku"], [class*="prop"]')) {
                    const t = el.textContent.trim();
                    if (t.length > 3 && t.length < 200) {
                        specs.push({cls: el.className?.substring(0,50)||'', text: t.substring(0,150)});
                        if (specs.length >= 10) break;
                    }
                }
                data.specs = specs;

                // 描述区域
                const descs = [];
                for (const el of document.querySelectorAll('[class*="desc"], [class*="detail"], [class*="intro"], [class*="content"]')) {
                    const t = el.textContent.trim();
                    if (t.length > 10) {
                        descs.push({cls: el.className?.substring(0,50)||'', text: t.substring(0,200)});
                        if (descs.length >= 5) break;
                    }
                }
                data.descriptions = descs;

                // 详情页 API 调用（如果有的话，在页面源码中找）
                const inlineData = [];
                for (const s of document.querySelectorAll('script')) {
                    const txt = s.textContent || '';
                    if (txt.includes('window.') || txt.includes('data')) {
                        inlineData.push(txt.substring(0, 500));
                        if (inlineData.length >= 3) break;
                    }
                }
                data.inlineScripts = inlineData;

                return data;
            }
        """)

        print(f"  Title: {detail.get('title','?')}")
        print(f"  Heading: {detail.get('heading','?')}")
        print(f"  Prices: {detail.get('prices',[])}")
        print(f"  Images: {len(detail.get('images',[]))}")
        for img in detail.get('images',[])[:5]:
            print(f"    {img[:130]}")
        print(f"  Specs: {len(detail.get('specs',[]))}")
        for s in detail.get('specs',[])[:8]:
            print(f"    [{s['cls'][:40]}] {s['text'][:100]}")
        print(f"  Descriptions: {len(detail.get('descriptions',[]))}")
        for d in detail.get('descriptions',[]):
            print(f"    [{d['cls'][:40]}] {d['text'][:120]}")
        print(f"  Inline scripts: {len(detail.get('inlineScripts',[]))}")
        for s in detail.get('inlineScripts',[]):
            print(f"    {s[:200]}")

        # ====== Step 4: 访问搜索页 + 监听搜索结果 ======
        print("\n" + "="*60)
        print("STEP 4: 搜索页面（从首页搜索框搜 '充电宝'）")
        print("="*60)

        # 回到首页
        await navigation.human_goto(page, "https://www.yiwugo.com/")
        await human_rand_delay(2.0, 3.0)

        # 点搜索框输入
        await page.click('input[placeholder*="搜索"]')
        await asyncio.sleep(0.5)
        await page.fill('input[placeholder*="搜索"]', "充电宝")
        await asyncio.sleep(0.5)
        await page.keyboard.press("Enter")
        await human_rand_delay(5.0, 8.0)  # 等久一点

        await screenshot(page, "yiwugo_v4_search_result2.png")
        print(f"  Search result URL: {page.url[:150]}")

        # 看看页面是否有商品
        body_text = await page.evaluate("() => document.body.innerText")
        lines = [l.strip() for l in body_text.split('\n') if l.strip()]
        print(f"  Body lines: {len(lines)}")
        for l in lines[:30]:
            print(f"    |{l[:150]}|")

        # ====== Step 5: 尝试搜索页 + page= 参数 ======
        print("\n" + "="*60)
        print("STEP 5: 带 page=1 参数搜索")
        print("="*60)
        # 可能搜索页是 SPA，需要 URL 参数
        await navigation.human_goto(page, "https://www.yiwugo.com/search/search.html?keyword=%E5%85%85%E7%94%B5%E5%AE%9D&page=1")
        await human_rand_delay(5.0, 8.0)
        for _ in range(5):
            await human_scroll(page, "down")
            await human_rand_delay(0.5, 1.0)

        # 用 JS 检查是否渲染了商品
        has_products = await page.evaluate("""
            () => {
                const imgs = document.querySelectorAll('img[class*="product"], img[src*="product"], img[src*="ywgimg"]');
                const links = document.querySelectorAll('a[href*="/hu/"]');
                return {productImgs: imgs.length, huLinks: links.length};
            }
        """)
        print(f"  Product images: {has_products['productImgs']}, /hu/ links: {has_products['huLinks']}")

        if has_products['huLinks'] > 0:
            links = await page.evaluate("""
                () => {
                    const result = [];
                    for (const a of document.querySelectorAll('a[href*="/hu/"]')) {
                        const t = (a.textContent || '').trim().substring(0, 100);
                        const h = a.href;
                        const img = a.closest('div')?.querySelector('img');
                        result.push({text: t, href: h?.substring(0, 200), img: img?.src?.substring(0, 200) || ''});
                        if (result.length >= 10) break;
                    }
                    return result;
                }
            """)
            for l in links:
                print(f"    [{l['text'][:60]}] -> {l['href'][:120]}")
                if l['img']:
                    print(f"      img: {l['img'][:100]}")

    browser.stop_chrome(chrome)
    print("\n========== 探索完成！ ==========")


if __name__ == "__main__":
    asyncio.run(main())
