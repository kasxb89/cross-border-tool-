"""
探索义乌购网站结构 — 截图分析搜索、列表、详情页
用法：cd api_server && python -u scripts/explore_yiwugo.py
"""
import asyncio, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from playwright.async_api import async_playwright
from utils.scraper import browser, navigation
from utils.human_behavior import human_rand_delay, human_scroll, human_click_selector, human_type_in

SCREENSHOT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "screenshots")
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

async def screenshot(page, name):
    path = os.path.join(SCREENSHOT_DIR, name)
    await page.screenshot(path=path)
    print(f"  [SCREENSHOT] {name}")
    return path

async def analyze_links(page):
    """提取页面所有链接信息"""
    info = await page.evaluate("""
        () => {
            const all = document.querySelectorAll('a');
            const detail = [], search = [], other = [];
            for (const a of all) {
                const h = a.href || '';
                const t = (a.textContent || '').trim().substring(0, 60);
                if (h.includes('detail') || h.includes('product') || h.includes('item')) {
                    detail.push({href: h.substring(0,120), text: t});
                } else if (h.includes('search') || h.includes('list')) {
                    search.push({href: h.substring(0,120), text: t});
                } else if (h && !h.startsWith('javascript') && !h.includes('#')) {
                    if (other.length < 10) other.push({href: h.substring(0,120), text: t});
                }
            }
            return {total: all.length, detail: detail.slice(0,10), search: search.slice(0,5), other};
        }
    """)
    return info

async def analyze_inputs(page):
    """提取所有输入框"""
    inputs = await page.evaluate("""
        () => {
            const result = [];
            for (const el of document.querySelectorAll('input, textarea, [contenteditable="true"]')) {
                result.push({
                    tag: el.tagName,
                    type: el.type || '',
                    id: el.id || '',
                    name: el.name || '',
                    class: (el.className || '').substring(0, 80),
                    placeholder: el.placeholder || '',
                });
            }
            return result;
        }
    """)
    return inputs

async def analyze_page_structure(page):
    """分析页面关键结构"""
    structure = await page.evaluate("""
        () => {
            const result = {title: document.title, url: location.href};
            // 找搜索相关元素
            const searchEls = [];
            for (const el of document.querySelectorAll('input[type="text"], input[type="search"], input:not([type])')) {
                searchEls.push({
                    id: el.id, name: el.name,
                    placeholder: el.placeholder,
                    className: el.className?.substring(0, 60),
                    parentId: el.parentElement?.id || '',
                    parentClass: el.parentElement?.className?.substring(0, 60) || '',
                });
            }
            result.searchInputs = searchEls.slice(0, 5);

            // 找商品列表容器
            const containers = [];
            for (const cls of ['list','grid','product','item','goods','result']) {
                const els = document.querySelectorAll(`[class*="${cls}"]`);
                containers.push({keyword: cls, count: els.length});
            }
            result.containers = containers.filter(c => c.count > 0);

            return result;
        }
    """)
    return structure

async def main():
    print("Starting Chrome CDP...")
    chrome = browser.start_chrome()
    await asyncio.sleep(3)

    async with async_playwright() as p:
        b = await p.chromium.connect_over_cdp(browser.get_cdp_url())
        page = b.contexts[0].pages[0] if b.contexts[0].pages else await b.contexts[0].new_page()

        # ====== Step 1: 打开义乌购首页 ======
        print("\n========== Step 1: 义乌购首页 ==========")
        await navigation.human_goto(page, "https://www.yiwugo.com/")
        await human_rand_delay(2.0, 3.0)
        await screenshot(page, "yiwugo_01_home.png")

        structure = await analyze_page_structure(page)
        print(f"  Title: {structure['title']}")
        print(f"  URL: {structure['url']}")
        print(f"  Search inputs: {json.dumps(structure['searchInputs'], ensure_ascii=False, indent=2)}")
        print(f"  Containers: {json.dumps(structure['containers'], ensure_ascii=False)}")

        # ====== Step 2: 分析搜索框 ======
        print("\n========== Step 2: 分析输入框 ==========")
        inputs = await analyze_inputs(page)
        print(f"  Inputs found: {len(inputs)}")
        for inp in inputs[:8]:
            print(f"    {inp['tag']}#{inp['id']} .{inp['class'][:50]} placeholder='{inp['placeholder']}'")

        # ====== Step 3: 尝试搜索 ======
        print("\n========== Step 3: 尝试搜索 '蓝牙耳机' ==========")

        # 先尝试用搜索框搜索
        search_placed = False
        for selector in ['#searchKey', '#keyword', '#search-keyword', 'input[name="keyword"]',
                         'input[name="searchKey"]', 'input[type="text"]', '#search']:
            try:
                el = await page.query_selector(selector)
                if el:
                    print(f"  Found search: {selector}")
                    await human_click_selector(page, selector)
                    await human_type_in(page, selector, "蓝牙耳机", min_delay=30, max_delay=80)
                    await page.keyboard.press("Enter")
                    search_placed = True
                    break
            except Exception as e:
                continue

        if not search_placed:
            print("  No search box found, trying direct URL...")
            # 尝试常见搜索 URL 模式
            for url_pattern in [
                "https://www.yiwugo.com/search/search.html?keyword=%E8%93%9D%E7%89%99%E8%80%B3%E6%9C%BA",
                "https://www.yiwugo.com/product/list.html?keyword=%E8%93%9D%E7%89%99%E8%80%B3%E6%9C%BA",
                "https://www.yiwugo.com/search?q=%E8%93%9D%E7%89%99%E8%80%B3%E6%9C%BA",
            ]:
                await navigation.human_goto(page, url_pattern)
                await human_rand_delay(2.0, 3.0)
                if "search" in page.url.lower() or "list" in page.url.lower() or "product" in page.url.lower():
                    break

        await human_rand_delay(3.0, 5.0)
        await screenshot(page, "yiwugo_02_search_result.png")
        print(f"  Search URL: {page.url[:120]}")

        # ====== Step 4: 分析搜索结果 ======
        print("\n========== Step 4: 分析搜索结果页 ==========")
        links = await analyze_links(page)
        print(f"  Total links: {links['total']}")
        print(f"  Product/detail links: {len(links['detail'])}")
        for d in links['detail'][:5]:
            print(f"    {d['text'][:50]}")
            print(f"    -> {d['href']}")

        # 搜索结构再查一次
        structure2 = await analyze_page_structure(page)
        print(f"  Post-search containers: {json.dumps(structure2['containers'], ensure_ascii=False)}")

        # ====== Step 5: 如果有商品详情链接，点进去看 ======
        if links['detail']:
            print("\n========== Step 5: 进入第一个详情页 ==========")
            first = links['detail'][0]
            detail_url = first['href']
            print(f"  打开: {first['text'][:60]}")
            print(f"  URL: {detail_url}")

            await navigation.human_goto(page, detail_url)
            await human_rand_delay(3.0, 5.0)
            await human_scroll(page, "down")
            await human_rand_delay(0.5, 1.0)
            await human_scroll(page, "down")
            await screenshot(page, "yiwugo_03_detail.png")
            print(f"  Detail URL: {page.url[:120]}")

            # 分析详情页结构
            detail_structure = await analyze_page_structure(page)
            print(f"  Detail title: {detail_structure['title']}")

            # 提取可用的详情信息
            detail_info = await page.evaluate("""
                () => {
                    const result = {};
                    // 价格
                    const priceEls = document.querySelectorAll('[class*="price"], [class*="Price"]');
                    result.prices = Array.from(priceEls).slice(0,5).map(el => el.textContent.trim());
                    // 标题
                    const titleEls = document.querySelectorAll('h1, h2, [class*="title"], [class*="name"]');
                    result.titles = Array.from(titleEls).slice(0,5).map(el => el.textContent.trim().substring(0,100));
                    // 图片
                    const imgs = document.querySelectorAll('img[src*="product"], img[class*="product"], img[class*="main"]');
                    result.images = Array.from(imgs).slice(0,5).map(el => (el.src||'').substring(0,150));
                    // 描述
                    const descEl = document.querySelector('[class*="desc"], [class*="detail"], [class*="intro"]');
                    result.hasDesc = !!descEl;
                    if (descEl) result.descSample = descEl.textContent.trim().substring(0,200);
                    return result;
                }
            """)
            print(f"  Detail info: {json.dumps(detail_info, ensure_ascii=False, indent=2)}")

        # ====== Step 6: 不用搜索框，直接用 URL 搜索 ======
        print("\n========== Step 6: 尝试URL直搜 ==========")
        # 义乌购可能的搜索 URL
        search_urls = [
            "https://www.yiwugo.com/search/search.html?keyword=%E5%85%85%E7%94%B5%E5%AE%9D",
            "https://www.yiwugo.com/product/list.html?keyword=%E5%85%85%E7%94%B5%E5%AE%9D",
        ]
        for url in search_urls:
            await navigation.human_goto(page, url)
            await human_rand_delay(3.0, 4.0)
            await screenshot(page, "yiwugo_04_url_search.png")
            print(f"  URL search result: {page.url[:100]}")
            links2 = await analyze_links(page)
            print(f"  Product links found: {len(links2['detail'])}")
            if links2['detail']:
                break

    browser.stop_chrome(chrome)
    print("\n========== 探索完成！请查看 screenshots/ 目录的截图 ==========")


if __name__ == "__main__":
    asyncio.run(main())
