"""
1688 详情页数据提取：价格、起批量、发货地址、属性、规格、图片、描述、库存
—— 全部通过 page.evaluate() 在浏览器中提取
"""
import random
from utils.human_behavior import human_rand_delay, human_wander, human_scroll


async def browse_detail(page):
    """模拟人类浏览详情页"""
    await human_rand_delay(1.0, 3.0)
    await human_wander(page)

    for _ in range(random.randint(2, 4)):
        await human_scroll(page, "down")
        await human_rand_delay(0.5, 1.5)
        if random.random() < 0.3:
            await human_wander(page)

    if random.random() < 0.3:
        await human_scroll(page, "up")
        await human_rand_delay(0.3, 0.8)

    await human_scroll(page, "down")
    await human_rand_delay(0.5, 1.5)

    # 偶尔滚回顶部
    if random.random() < 0.6:
        for _ in range(random.randint(2, 4)):
            await human_scroll(page, "up")
            await human_rand_delay(0.2, 0.6)


async def extract_all(page) -> dict:
    """
    从详情页提取所有数据，返回 dict：
    {
        price_min, price_max, min_order, shipping_address,
        product_attributes, specs, images, stock, description
    }
    """
    data = await page.evaluate("""
        () => {
            const result = {};
            const bodyText = document.body?.innerText || '';

            // ========== 价格区间 ==========
            const allPrices = [...bodyText.matchAll(/¥\\s*([\\d.]+)/g)];
            if (allPrices.length > 0) {
                const nums = allPrices.map(m => parseFloat(m[1])).filter(n => n > 0 && n < 100000);
                if (nums.length) {
                    result.price_min = Math.min(...nums);
                    result.price_max = Math.max(...nums);
                }
            }

            // ========== 起批量 ==========
            const moqPatterns = [
                /(\\d+)\\s*[件个套只瓶袋盒]\\s*起[批订]/,
                /起批[量数][：:]?\\s*(\\d+)/,
                /≥\\s*(\\d+)\\s*[件个套]/,
                /(\\d+)\\s*[件个套]起[售批]/,
            ];
            for (const pat of moqPatterns) {
                const m = bodyText.match(pat);
                if (m && parseInt(m[1]) > 0 && parseInt(m[1]) < 100000) {
                    result.min_order = parseInt(m[1]);
                    break;
                }
            }

            // ========== 发货地址 ==========
            const addrPatterns = [
                /(?:所在地|发货地址|发货地|产地|地址|所在地区)[：:]\\s*(.+?)(?:\\n|$)/,
                /(?:发货|物流).{0,10}(?:地址|地点)[：:]\\s*(.+?)(?:\\n|$)/,
            ];
            for (const pat of addrPatterns) {
                const m = bodyText.match(pat);
                if (m && m[1] && m[1].trim().length > 1) {
                    result.shipping_address = m[1].trim();
                    break;
                }
            }

            // ========== 详细属性（品牌、材质、型号等） ==========
            const attrs = {};
            const attrSelectors = [
                '.mod-detail-attributes tr',
                '.prop-item',
                '[class*="attr"] [class*="row"]',
                '.param-table tr',
            ];
            for (const sel of attrSelectors) {
                const rows = document.querySelectorAll(sel);
                if (rows.length > 0) {
                    for (const row of rows) {
                        const cells = row.querySelectorAll('td, th, .attr-name, .attr-value, span');
                        if (cells.length >= 2) {
                            const k = (cells[0].textContent || '').trim().replace(/[：:]$/,'');
                            const v = (cells[1].textContent || '').trim();
                            if (k && v && k.length < 20 && v.length < 60) attrs[k] = v;
                        }
                    }
                    if (Object.keys(attrs).length >= 2) break;
                }
            }
            // fallback: bodyText 分区
            if (Object.keys(attrs).length === 0) {
                const attrSection = bodyText.split(/属性|参数|规格参数|产品参数/)[1]?.split(/详情|描述|介绍|图片/)[0] || '';
                const pairs = attrSection.match(/[^\\n]{2,20}[：:][^\\n]{1,60}/g) || [];
                for (const p of pairs) {
                    const idx = p.search(/[：:]/);
                    const k = p.substring(0, idx).trim();
                    const v = p.substring(idx+1).trim();
                    if (k && v && k.length < 15 && v.length < 50) attrs[k] = v;
                }
            }
            result.product_attributes = attrs;

            // ========== 库存 ==========
            const stockPatterns = [
                /(?:库存|可售|数量|现货|存货)[：:]\\s*(\\d+)/,
                /(\\d+)\\s*(?:件|个|套|台|只|条|双|盒|包|箱|袋)可[售发]/,
                /可[售发]\\s*(\\d+)\\s*(?:件|个)/,
            ];
            for (const pat of stockPatterns) {
                const m = bodyText.match(pat);
                if (m && parseInt(m[1]) > 0 && parseInt(m[1]) < 100000) {
                    result.stock = parseInt(m[1]);
                    break;
                }
            }

            // ========== 规格/SKU 选项 ==========
            const specItems = [];
            const skuRows = document.querySelectorAll('.sku-item, [class*="sku-prop"], .prop-list li, [class*="sku"] [class*="item"]');
            for (const item of skuRows) {
                const nameEl = item.querySelector('.sku-item-name, [class*="prop-name"], [class*="label"]');
                if (!nameEl) continue;
                const name = (nameEl.textContent || '').trim().replace(/[：:]$/,'');
                const vals = [];
                for (const v of item.querySelectorAll('.sku-item-value, img, span')) {
                    const vt = (v.textContent || v.getAttribute('alt') || '').trim();
                    if (vt && vt !== name && vt.length < 30) vals.push(vt);
                }
                if (name && vals.length > 0) specItems.push({name, values: vals});
            }
            if (specItems.length === 0) {
                const specSection = bodyText.split(/规格|款式|颜色分类|尺码/)[1]?.split(/\\n{2,}/)[0] || '';
                const lines = specSection.split('\\n').filter(l => l.trim().length > 1 && l.trim().length < 40);
                if (lines.length > 0) specItems.push({name: '规格选项', values: lines.slice(0, 10)});
            }
            result.specs = specItems.slice(0, 15).map(s => ({...s, values: s.values.slice(0, 20)}));

            // ========== 图片 ==========
            const imgs = [];
            const seen = new Set();
            for (const img of document.querySelectorAll('img')) {
                const src = img.src || img.getAttribute('data-src') || '';
                if (src && (src.includes('alicdn') || src.includes('cbu01')) && !seen.has(src)) {
                    seen.add(src);
                    imgs.push(src);
                }
            }
            result.images = imgs.slice(0, 20);

            // ========== 描述 ==========
            let desc = '';
            const descSelectors = [
                '#descContainer', '.detail-desc',
                '[class*="desc-content"]', '[class*="detail-description"]',
            ];
            for (const sel of descSelectors) {
                const el = document.querySelector(sel);
                if (el && (el.textContent || '').trim().length > 50) {
                    desc = (el.textContent || '').trim().substring(0, 5000);
                    break;
                }
            }
            if (!desc || desc.length < 50) {
                const descMatch = bodyText.match(/(?:商品详情|产品详情|详细信息|商品描述|货描)[\\s\\S]*/);
                if (descMatch) desc = descMatch[0].substring(0, 5000).trim();
            }
            if (!desc || desc.length < 30) {
                desc = bodyText.substring(Math.floor(bodyText.length * 0.5)).substring(0, 5000).trim();
            }
            result.description = desc;

            return result;
        }
    """)
    return data


def parse_price(item: dict) -> tuple:
    """从搜索结果 item 解析价格区间"""
    pt = item.get("price", "").replace(",", "").strip()
    import re as _re
    nums = [float(n) for n in _re.findall(r"(\d+\.?\d*)", pt) if float(n) > 0]
    if nums:
        return min(nums), max(nums)
    return 10.0, 20.0


def extract_offer_id(url: str) -> str:
    """从 URL 提取 offerId"""
    import re as _re
    m = _re.search(r"offerId=(\d+)", url)
    if not m:
        m = _re.search(r"/offer/(\d+)", url)
    return m.group(1) if m else ""
