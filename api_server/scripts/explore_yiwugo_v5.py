"""
探索义乌购 V5 — 搜索页搜索结果提取 + 商铺页面商品API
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

    async with async_playwright() as p:
        b = await p.chromium.connect_over_cdp(browser.get_cdp_url())
        page = b.contexts[0].pages[0] if b.contexts[0].pages else await b.contexts[0].new_page()

        # ====== Step 1: 搜索“蓝牙耳机” + 截取完整搜索结果 ======
        print("\n" + "="*60)
        print("STEP 1: 首页搜索 '蓝牙耳机'")
        print("="*60)
        await navigation.human_goto(page, "https://www.yiwugo.com/")
        await human_rand_delay(2.0, 3.0)

        # 点搜索框输入
        await page.click('input[placeholder*="搜索"]')
        await asyncio.sleep(0.5)
        # 先清空
        await page.fill('input[placeholder*="搜索"]', "")
        await asyncio.sleep(0.3)
        await page.fill('input[placeholder*="搜索"]', "蓝牙耳机")
        await asyncio.sleep(0.5)
        await page.keyboard.press("Enter")
        await human_rand_delay(5.0, 8.0)
        await screenshot(page, "yiwugo_v5_search.png")

        print(f"  URL: {page.url[:150]}")

        # 提取搜索结果的完整结构
        search_result = await page.evaluate("""
            () => {
                const result = {};

                // __INITIAL_STATE__ 数据
                for (const s of document.querySelectorAll('script')) {
                    const txt = s.textContent || '';
                    if (txt.includes('__INITIAL_STATE__')) {
                        try {
                            const jsonStr = txt.match(/__INITIAL_STATE__\s*=\s*(\{.*?\});/s);
                            if (jsonStr) {
                                result.initialState = jsonStr[1].substring(0, 5000);
                            }
                        } catch {}
                    }
                }

                // 页面所有文本块（排除导航等）
                const mainContent = document.querySelector('main, .main, #app, .content, [class*="result"]');
                const target = mainContent || document.body;
                const lines = target.innerText.split('\\n').filter(l => l.trim()).slice(0, 80);
                result.mainText = lines;

                // 找所有链接
                const allLinks = [];
                for (const a of document.querySelectorAll('a')) {
                    const h = a.href || '';
                    if (h && !h.startsWith('javascript')) {
                        allLinks.push({
                            text: (a.textContent||'').trim().substring(0, 80),
                            href: h.substring(0, 200),
                            cls: (a.className||'').substring(0, 60),
                        });
                    }
                }
                result.allLinks = allLinks.slice(0, 30);

                // 卡片/列表项结构
                const cards = [];
                for (const el of document.querySelectorAll('li, [class*="card"], [class*="item"], [class*="shop"], [class*="product"]')) {
                    const t = (el.textContent||'').trim().substring(0, 200);
                    const cls = (el.className||'').substring(0, 80);
                    if (t.length > 20 && !cards.some(c => c.text === t)) {
                        cards.push({tag: el.tagName, cls, text: t});
                        if (cards.length >= 20) break;
                    }
                }
                result.cards = cards;

                return result;
            }
        """)

        print(f"\n  __INITIAL_STATE__: {'FOUND' if 'initialState' in search_result else 'NOT FOUND'}")
        if 'initialState' in search_result:
            print(f"    {search_result['initialState'][:2000]}")

        print(f"\n  Cards/Items ({len(search_result.get('cards',[]))}):")
        for c in search_result.get('cards', [])[:15]:
            print(f"    <{c['tag']}> .{c['cls'][:50]}")
            print(f"      {c['text'][:160]}")
            print()

        # ====== Step 2: 找一个商铺页面 /hu/ 提取其商品列表 ======
        print("="*60)
        print("STEP 2: 商铺页面 = https://www.yiwugo.com/hu/730751.html")
        print("="*60)

        # 拦截网络请求找商品API
        api_calls = []
        page.on("response", lambda resp: (
            api_calls.append({"url": resp.url[:200], "status": resp.status})
            if "api" in resp.url.lower() or "list" in resp.url.lower()
            else None
        ))

        await navigation.human_goto(page, "https://www.yiwugo.com/hu/730751.html")
        await human_rand_delay(3.0, 5.0)

        # 检查 API 调用
        shop_apis = [a for a in api_calls if a['status'] == 200]
        print(f"  API calls (200): {len(shop_apis)}")
        for a in shop_apis:
            print(f"    {a['url'][:180]}")

        # 提取商铺页面的 INITIAL_STATE
        shop_data = await page.evaluate("""
            () => {
                const result = {};
                for (const s of document.querySelectorAll('script')) {
                    const txt = s.textContent || '';
                    if (txt.includes('__INITIAL_STATE__')) {
                        try {
                            const match = txt.match(/__INITIAL_STATE__\s*=\s*(\{.*?\});/s);
                            if (match) result.initialState = match[1].substring(0, 8000);
                        } catch {}
                    }
                }
                // 当前URL
                result.url = location.href;
                // 所有链接中 /hu/ 格式的
                const huLinks = [];
                for (const a of document.querySelectorAll('a[href*="/hu/"]')) {
                    huLinks.push({
                        text: (a.textContent||'').trim().substring(0,60),
                        href: a.href?.substring(0,150),
                    });
                }
                result.huLinks = huLinks.slice(0, 10);
                return result;
            }
        """)

        print(f"\n  Shop __INITIAL_STATE__ (first 3000):")
        if 'initialState' in shop_data:
            print(f"    {shop_data['initialState'][:3000]}")
        print(f"\n  /hu/ links: {len(shop_data.get('huLinks',[]))}")

        # ====== Step 3: 商铺页面的商品 ======
        # 在商铺页面找商品列表区域
        print("\n" + "="*60)
        print("STEP 3: 商铺页面的商品列表")
        print("="*60)

        # 看看有没有 JavaScript 内嵌的商品数据
        product_data = await page.evaluate("""
            () => {
                const result = {};
                // 所有 script 标签
                const scripts = [];
                for (const s of document.querySelectorAll('script')) {
                    const txt = s.textContent || '';
                    if (txt.includes('product') || txt.includes('good') || txt.includes('item')) {
                        scripts.push(txt.substring(0, 2000));
                        if (scripts.length >= 3) break;
                    }
                }
                result.productScripts = scripts;

                // 商品区域的DOM结构
                const prodAreas = [];
                for (const el of document.querySelectorAll('[class*="pro"], [class*="good"], [class*="product_list"], [class*="shop_product"]')) {
                    prodAreas.push({
                        cls: (el.className||'').substring(0, 80),
                        childCount: el.children.length,
                        html: el.innerHTML?.substring(0, 500),
                    });
                    if (prodAreas.length >= 5) break;
                }
                result.prodAreas = prodAreas;

                // 找商品图片（非base64, 非icon）
                const prodImgs = [];
                for (const img of document.querySelectorAll('img')) {
                    const src = img.src || '';
                    if (src.includes('ywgimg') || src.includes('product')) {
                        prodImgs.push(src.substring(0, 180));
                        if (prodImgs.length >= 8) break;
                    }
                }
                result.prodImgs = prodImgs;

                return result;
            }
        """)
        print(f"  Product scripts: {len(product_data.get('productScripts',[]))}")
        print(f"  Product areas: {len(product_data.get('prodAreas',[]))}")
        for a in product_data.get('prodAreas',[]):
            print(f"    .{a['cls'][:60]} ({a['childCount']} children)")
            print(f"      HTML: {a['html'][:200]}")
        print(f"  Product images: {len(product_data.get('prodImgs',[]))}")
        for i in product_data.get('prodImgs',[])[:5]:
            print(f"    {i}")

        # ====== Step 4: 直接尝试搜索结果页中的商铺链接 ======
        print("\n" + "="*60)
        print("STEP 4: 回搜索结果，看是否有商品级结果")
        print("="*60)

        # 导航回搜索页
        await navigation.human_goto(page, "https://www.yiwugo.com/search?q=%E8%93%9D%E7%89%99%E8%80%B3%E6%9C%BA&spm=d3d3Lnlpd3Vnby5jb20v")
        await human_rand_delay(5.0, 8.0)
        await screenshot(page, "yiwugo_v5_search_bt.png")

        # 看搜索结果是否有标签页切换（商品/商铺）
        search_tabs = await page.evaluate("""
            () => {
                // 找tab切换
                const tabs = [];
                for (const el of document.querySelectorAll('[class*="tab"], [class*="Tab"], .switch, [class*="nav-item"]')) {
                    const t = el.textContent.trim();
                    if (t.length < 10 && t.length > 1) {
                        tabs.push({cls: (el.className||'').substring(0,60), text: t});
                    }
                }
                return tabs;
            }
        """)
        print(f"  Tabs found: {search_tabs}")

        # 分析搜索页 __INITIAL_STATE__
        search_state = await page.evaluate("""
            () => {
                for (const s of document.querySelectorAll('script')) {
                    const txt = s.textContent || '';
                    if (txt.includes('__INITIAL_STATE__')) {
                        try {
                            const match = txt.match(/__INITIAL_STATE__\s*=\s*(\{.*?\});/s);
                            if (match) return match[1].substring(0, 8000);
                        } catch { return txt.substring(0, 5000); }
                    }
                }
                return null;
            }
        """)
        if search_state:
            print(f"\n  Search __INITIAL_STATE__: {search_state[:3000]}")

        # 尝试点击“商品”tab
        try:
            tabs_clickable = await page.evaluate("""
                () => {
                    const result = [];
                    for (const el of document.querySelectorAll('*')) {
                        const t = el.textContent.trim();
                        if (t === '商品' && el.tagName !== 'BODY' && el.tagName !== 'HTML') {
                            result.push({
                                tag: el.tagName,
                                cls: (el.className||'').substring(0,80),
                                clickable: el.onclick !== null || el.href || el.getAttribute('role') === 'tab',
                            });
                        }
                    }
                    return result;
                }
            """)
            print(f"\n  '商品' tab elements: {tabs_clickable}")
        except:
            pass

    browser.stop_chrome(chrome)
    print("\n========== 探索完成！ ==========")


if __name__ == "__main__":
    asyncio.run(main())
