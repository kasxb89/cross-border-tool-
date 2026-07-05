"""
义乌购详情提取 — 从商铺页面提取商品列表 + 进入商品详情提取完整数据

商铺URL: /hu/{shop_id}.html
  - __INITIAL_STATE__.productListData.productdetaillist[] 包含商品数据
  - sellPrice/maxPrice 单位是分！需除以100
  - metric 是单位（个、公斤等）

商品详情: /product/detail/{product_id}.html
"""
import asyncio
import json
import random
from utils.human_behavior import human_rand_delay, human_scroll, human_wander
from utils.scraper.navigation import human_goto


async def open_shop_page(page, shop_url: str):
    """打开商铺页面，等待加载"""
    # 只需清理 URL query 参数（义乌购 shop_id 可能有前导零，不能去掉！）
    clean = shop_url.split("?")[0]
    try:
        await page.goto(clean, wait_until="domcontentloaded", timeout=45000)
    except Exception:
        await page.goto(shop_url, wait_until="domcontentloaded", timeout=60000)
    await human_rand_delay(2.0, 4.0)
    # 滚动让商品列表渲染
    for _ in range(random.randint(3, 5)):
        await human_scroll(page, "down")
        await human_rand_delay(0.3, 0.8)


async def extract_shop_products(page, keyword: str = None):
    """
    从商铺页 __INITIAL_STATE__ 提取商品列表。
    返回 [{product_id, title, price_min, price_max, min_order, metric, image, sale_count, shop_name}]

    price_min/price_max 单位转为元（原数据是分）
    如果指定 keyword，只返回标题匹配的商品
    """
    raw = await page.evaluate("""
        () => {
            for (const s of document.querySelectorAll('script')) {
                const txt = s.textContent || '';
                const idx = txt.indexOf('__INITIAL_STATE__');
                if (idx < 0) continue;

                // 找到 JSON 起始的 {
                const start = txt.indexOf('{', idx);
                if (start < 0) continue;

                // 手动匹配括号找 JSON 结束位置
                let depth = 0, end = -1;
                for (let i = start; i < txt.length; i++) {
                    if (txt[i] === '{') depth++;
                    if (txt[i] === '}') {
                        depth--;
                        if (depth === 0) { end = i + 1; break; }
                    }
                }
                if (end < 0) continue;

                try {
                    const jsonStr = txt.substring(start, end);
                    const data = JSON.parse(jsonStr);

                    // productListData 可能在顶层或 c 下面
                    let pld = data.productListData;
                    if (!pld && data.c) pld = data.c.productListData;
                    if (!pld && data.props) pld = data.props.pageProps?.productListData;

                    if (pld && pld.productdetaillist) {
                        return {
                            shopName: pld.shopName || data.shopName || '',
                            products: pld.productdetaillist,
                        };
                    }
                } catch(e) {
                    return {error: e.message, raw: txt.substring(start, start + 500)};
                }
            }
            return {products: []};
        }
    """)

    if raw.get("error"):
        print(f"  [yiwugo_detail] JSON parse error: {raw['error'][:100]}")
        return []

    products = raw.get("products", [])
    shop_name = raw.get("shopName", "")

    items = []
    for p in products:
        title = p.get("title", "")
        if not title:
            continue

        # 关键词过滤：先精确匹配，再模糊匹配
        if keyword and keyword not in title:
            # 拆成单字检查每个字是否都在标题中
            kw_chars = list(keyword)
            matched = sum(1 for c in kw_chars if c in title)
            if matched < len(kw_chars) * 0.4:  # 至少40%字匹配
                # 尝试拆成双字词检查
                found = False
                for i in range(0, len(keyword)-1):
                    bigram = keyword[i:i+2]
                    if bigram in title:
                        found = True
                        break
                if not found:
                    continue

        # 价格单位：分 -> 元
        sell_price = (p.get("sellPrice") or 0) / 100
        max_price = (p.get("maxPrice") or 0) / 100
        # 如果 maxPrice 比 sellPrice 小很多，取大的
        if max_price < sell_price:
            max_price = sell_price

        items.append({
            "product_id": str(p.get("id", "")),
            "title": title,
            "price_min": round(sell_price, 2),
            "price_max": round(max_price, 2),
            "min_order": p.get("startNum") or 1,
            "metric": p.get("metric", ""),
            "image": p.get("picture1", ""),
            "image2": p.get("picture2", ""),
            "sale_count": p.get("saleNumber") or p.get("sellCounts") or 0,
            "shop_name": shop_name,
            "price_type": p.get("priceType", ""),
        })

    return items


async def open_product_detail(page, product_id: str):
    """打开商品详情页"""
    url = f"https://www.yiwugo.com/product/detail/{product_id}.html"
    await human_goto(page, url)
    await human_rand_delay(2.0, 3.5)


async def extract_product_detail(page):
    """
    从商品详情页提取完整数据：
    - images: 主图+详情图
    - description: 商品描述
    - specs: 规格/属性
    - shipping_address: 发货地址
    - stock: 库存（如有）
    """
    data = await page.evaluate("""
        () => {
            const result = {};

            // INITIAL_STATE
            for (const s of document.querySelectorAll('script')) {
                const txt = s.textContent || '';
                if (txt.includes('__INITIAL_STATE__')) {
                    try {
                        const m = txt.match(/__INITIAL_STATE__\s*=\s*(\{.*?\});/s);
                        if (m) result.initialState = JSON.parse(m[1]);
                    } catch {}
                }
            }

            // 主图
            const images = new Set();
            for (const img of document.querySelectorAll('img')) {
                const src = (img.src || '').split('?')[0];
                if (src && !src.startsWith('data:') && !src.includes('icon') && !src.includes('logo') && !src.includes('static') && !src.includes('phb')) {
                    if (src.includes('ywgimg') || src.includes('img1.yiwugo') || src.includes('product')) {
                        images.add(src);
                    }
                }
            }
            result.images = Array.from(images).slice(0, 20);

            // 规格参数
            const specs = [];
            for (const el of document.querySelectorAll('[class*="spec"], [class*="attr"], [class*="param"], [class*="sku"], [class*="property"], [class*="info_item"]')) {
                const t = el.textContent.trim();
                if (t.length > 3 && t.length < 200) {
                    specs.push(t);
                    if (specs.length >= 20) break;
                }
            }
            result.specs = specs;

            // 描述
            let description = '';
            for (const el of document.querySelectorAll('[class*="desc"], [class*="detail"], [class*="intro"], [class*="content"], [class*="rich_text"]')) {
                const t = el.textContent.trim();
                if (t.length > description.length) description = t;
                if (description.length > 5000) break;
            }
            result.description = description.substring(0, 5000);

            // 发货地
            let address = '';
            const addrEl = document.querySelector('[class*="address"], [class*="addr"], [class*="location"], [class*="from"]');
            if (addrEl) address = addrEl.textContent.trim().substring(0, 100);
            if (!address) {
                // 从页面文本中找
                const body = document.body.innerText;
                const m = body.match(/发货[地地址][：:]\s*(.+)/);
                if (m) address = m[1].trim().substring(0, 100);
            }
            result.shipping_address = address;

            // 库存
            let stock = null;
            const body = document.body.innerText;
            const stockMatch = body.match(/库存[：:]\s*(\\d+)/);
            if (stockMatch) stock = parseInt(stockMatch[1]);
            result.stock = stock;

            // 价格（从详情页提取）
            const prices = [];
            for (const el of document.querySelectorAll('[class*="price"], [class*="Price"]')) {
                const t = el.textContent.trim();
                if (t.match(/[¥￥]?\\s*\\d+\\.?\\d*/) && t.length < 30) {
                    prices.push(t);
                    if (prices.length >= 4) break;
                }
            }
            result.detail_prices = prices;

            return result;
        }
    """)

    return data


def format_price(price):
    """格式化价格，确保是合理的数字"""
    if price is None:
        return 0
    if isinstance(price, str):
        try:
            price = float(price.replace("¥", "").replace("￥", "").replace(",", "").strip())
        except Exception:
            return 0
    if price > 100000:  # 不合理的高价 → 可能是分 → 除以100
        price = price / 100
    return round(price, 2)


import asyncio
