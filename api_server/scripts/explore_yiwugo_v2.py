"""
探索义乌购 V2 — 确认搜索结果提取规则和详情页数据提取
用法：cd api_server && python -u scripts/explore_yiwugo.py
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
    print(f"  [SCREENSHOT] {path}")

async def extract_html_snippet(page, selector="body"):
    """提取关键 HTML 片段"""
    html = await page.evaluate(f"""
        () => {{
            const el = document.querySelector('{selector}');
            return el ? el.outerHTML.substring(0, 3000) : 'NOT FOUND';
        }}
    """)
    return html

async def main():
    print("Starting Chrome CDP...")
    chrome = browser.start_chrome()
    await asyncio.sleep(3)

    async with async_playwright() as p:
        b = await p.chromium.connect_over_cdp(browser.get_cdp_url())
        page = b.contexts[0].pages[0] if b.contexts[0].pages else await b.contexts[0].new_page()

        # ====== Step 1: 搜索 '充电宝' ======
        print("\n" + "="*60)
        print("STEP 1: 搜索 '充电宝'")
        print("="*60)
        kw = "充电宝"
        search_url = f"https://www.yiwugo.com/search/search.html?keyword={kw}"
        await navigation.human_goto(page, search_url)
        await human_rand_delay(3.0, 5.0)
        await human_scroll(page, "down")
        await human_rand_delay(0.5, 1.0)
        await human_scroll(page, "down")
        await screenshot(page, "yiwugo_x01_search_charge.png")

        # 提取搜索结果——用多种方式尝试
        print(f"\n  URL: {page.url[:120]}")

        # 方法1: 提取所有带链接的 div
        result_analysis = await page.evaluate("""
            () => {
                const results = {};

                // 找所有 a 标签
                const allA = document.querySelectorAll('a');
                const productLinks = [];
                for (const a of allA) {
                    const href = a.href || '';
                    const text = (a.textContent || '').trim().substring(0, 80);
                    if (href && !href.startsWith('javascript') && href !== '#' && !href.includes('yiwugo.com/#')) {
                        productLinks.push({
                            href: href.substring(0, 200),
                            text: text.substring(0, 60),
                            className: a.className?.substring(0, 60) || '',
                            parentId: a.parentElement?.id || '',
                            parentClass: a.parentElement?.className?.substring(0, 80) || '',
                            grandparentClass: a.parentElement?.parentElement?.className?.substring(0, 80) || '',
                        });
                    }
                }
                results.allLinks = productLinks.slice(0, 30);

                // 找商品列表容器
                const containers = [];
                for (const el of document.querySelectorAll('div, ul, li')) {
                    const cls = (el.className || '').toLowerCase();
                    const id = (el.id || '').toLowerCase();
                    if (cls.includes('product') || cls.includes('item') || cls.includes('goods') || cls.includes('card') ||
                        id.includes('product') || id.includes('item') || id.includes('goods')) {
                        containers.push({
                            tag: el.tagName,
                            cls: cls.substring(0, 80),
                            id: id.substring(0, 40),
                            childCount: el.children.length,
                        });
                    }
                }
                results.containers = containers.slice(0, 10);

                // 找 img 标签
                const imgs = [];
                for (const img of document.querySelectorAll('img')) {
                    const src = img.src || '';
                    if (src && !src.includes('icon') && !src.includes('logo') && !src.includes('banner')) {
                        imgs.push({
                            src: src.substring(0, 150),
                            alt: (img.alt || '').substring(0, 60),
                            parentClass: img.parentElement?.className?.substring(0, 60) || '',
                        });
                    }
                }
                results.images = imgs.slice(0, 10);

                return results;
            }
        """)

        print(f"\n  Links found: {len(result_analysis['allLinks'])}")
        for link in result_analysis['allLinks'][:15]:
            print(f"    [{link['parentClass'][:40]}] {link['text'][:50]}")
            print(f"     -> {link['href'][:120]}")

        print(f"\n  Containers: {len(result_analysis['containers'])}")
        for c in result_analysis['containers']:
            print(f"    <{c['tag']}> #{c['id']} .{c['cls'][:60]} ({c['childCount']} children)")

        print(f"\n  Images: {len(result_analysis['images'])}")
        for img in result_analysis['images'][:5]:
            print(f"    {img['alt'][:40]} -> {img['src'][:120]}")

        # ====== Step 2: 尝试进入详情页 ======
        # 从链接中找一个看起来像商品详情的
        detail_candidates = [l for l in result_analysis['allLinks']
                           if ('product' in l['href'].lower() or 'detail' in l['href'].lower()
                               or 'item' in l['href'].lower()) and l['text']]

        if not detail_candidates:
            # 放宽条件
            detail_candidates = [l for l in result_analysis['allLinks']
                               if l['href'] and not l['href'].startswith('javascript')]

        print(f"\n" + "="*60)
        print(f"STEP 2: 进入详情页 ({len(detail_candidates)} candidates)")
        print("="*60)

        if detail_candidates:
            detail_url = detail_candidates[0]['href']
            print(f"  打开: {detail_candidates[0]['text'][:80]}")
            print(f"  URL: {detail_url}")

            await navigation.human_goto(page, detail_url)
            await human_rand_delay(3.0, 5.0)
            await human_scroll(page, "down")
            await human_rand_delay(0.5, 1.0)
            await human_scroll(page, "down")
            await human_rand_delay(0.5, 1.0)
            await human_scroll(page, "down")
            await screenshot(page, "yiwugo_x02_detail.png")

            # 提取详情页数据
            print("\n--- Detail Page Analysis ---")
            detail_data = await page.evaluate("""
                () => {
                    const data = {};
                    data.url = location.href;

                    // 标题
                    const h1 = document.querySelector('h1');
                    data.h1 = h1 ? h1.textContent.trim().substring(0, 150) : null;
                    // 其他可能的标题
                    for (const sel of ['h2', '[class*="title"]', '[class*="name"]']) {
                        const el = document.querySelector(sel);
                        if (el && el.textContent.trim()) {
                            data['title_'+sel.replace(/[^a-z]/g,'')] = el.textContent.trim().substring(0, 100);
                            break;
                        }
                    }

                    // 价格
                    const prices = [];
                    for (const el of document.querySelectorAll('[class*="price"], [class*="Price"], .price, span')) {
                        const t = el.textContent.trim();
                        if (t.match(/[¥￥$]\d+/)) prices.push(t.substring(0, 60));
                    }
                    data.prices = prices.slice(0, 10);

                    // 图片
                    const imgs = [];
                    for (const img of document.querySelectorAll('img')) {
                        const src = img.src || '';
                        if (src && !src.includes('icon') && !src.includes('logo') && src.length > 50) {
                            imgs.push(src.substring(0, 200));
                        }
                    }
                    data.images = imgs.slice(0, 15);

                    // 描述
                    const descCandidates = [];
                    for (const el of document.querySelectorAll('[class*="desc"], [class*="detail"], [class*="intro"], [class*="spec"], [class*="param"]')) {
                        descCandidates.push({cls: el.className?.substring(0,50)||'', text: el.textContent.trim().substring(0,300)});
                    }
                    data.descSections = descCandidates.slice(0, 5);

                    // 所有可见文本块
                    const textBlocks = [];
                    for (const el of document.querySelectorAll('div, p, span, li, td')) {
                        const t = el.textContent.trim();
                        if (t.length > 15 && t.length < 200 && !textBlocks.includes(t)) {
                            textBlocks.push(t);
                            if (textBlocks.length >= 20) break;
                        }
                    }
                    data.textBlocks = textBlocks;

                    return data;
                }
            """)

            print(f"  URL: {detail_data.get('url','?')[:100]}")
            print(f"  H1: {detail_data.get('h1','?')}")
            print(f"  Prices: {detail_data.get('prices',[])}")
            print(f"  Images count: {len(detail_data.get('images',[]))}")
            for img in detail_data.get('images',[])[:5]:
                print(f"    img: {img[:120]}")
            print(f"  Desc sections: {len(detail_data.get('descSections',[]))}")
            for d in detail_data.get('descSections',[]):
                print(f"    [{d['cls']}] {d['text'][:100]}")
            print(f"  Text blocks sample:")
            for tb in detail_data.get('textBlocks',[])[:15]:
                print(f"    - {tb[:120]}")

    browser.stop_chrome(chrome)
    print("\n========== 探索完成！ ==========")


if __name__ == "__main__":
    asyncio.run(main())
