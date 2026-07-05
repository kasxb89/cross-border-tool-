"""
义乌购搜索 — 搜索商铺，提取商铺信息
搜索URL: https://www.yiwugo.com/search?q=KEYWORD
搜索结果返回商铺列表（不是商品列表）
"""
import asyncio
import random
import urllib.parse
from utils.human_behavior import human_rand_delay, human_scroll, human_wander
from utils.scraper.navigation import human_goto


async def search_shop(page, keyword: str) -> bool:
    """
    在义乌购首页搜索关键词（商铺搜索）。
    方式：直接跳转搜索URL（避免输入框交互问题）。
    """
    search_url = f"https://www.yiwugo.com/search?q={urllib.parse.quote(keyword)}"
    await human_goto(page, search_url)
    await human_rand_delay(2.0, 4.0)

    # 浏览一下搜索结果
    for _ in range(random.randint(2, 4)):
        await human_scroll(page, "down")
        await human_rand_delay(0.5, 1.5)

    if "search" in page.url.lower():
        return True
    return False


async def browse_shop_results(page):
    """模拟人类浏览搜索结果"""
    for _ in range(random.randint(3, 5)):
        await human_scroll(page, "down")
        await human_rand_delay(0.3, 1.0)
        if random.random() < 0.3:
            await human_wander(page)


async def extract_shop_list(page):
    """
    从搜索结果页提取商铺列表。
    返回 [{shop_url, shop_name, shop_id, main_products, address, contact}]
    """
    items = await page.evaluate("""
        () => {
            const results = [], seen = new Set();

            // 找所有商铺链接
            for (const a of document.querySelectorAll('a')) {
                const href = a.href || '';
                // 商铺链接格式: /hu/{id}.html
                const match = href.match(/\/hu\/(\d+)\.html/);
                if (!match || seen.has(match[1])) continue;
                seen.add(match[1]);

                const shopId = match[1];

                // 找父容器（通常是列表项）
                let card = a.closest('li') || a.closest('[class*="item"]') || a.closest('[class*="card"]') || a.parentElement?.parentElement;
                if (!card) card = a;

                const fullText = (card.textContent || '').trim();

                // 提取商铺名
                let shopName = (a.getAttribute('title') || a.textContent || '').trim();

                // 提取主营
                let mainProducts = '';
                const mpMatch = fullText.match(/主营[：:]\s*(.+?)(?:\\s{2,}|$)/);
                if (mpMatch) mainProducts = mpMatch[1].trim().substring(0, 200);

                // 提取地址
                let address = '';
                const addrMatch = fullText.match(/(义乌[^\\s]{2,}(?:区|街|号)[^\\s]*)/);
                if (addrMatch) address = addrMatch[1];

                // 联系人
                let contact = '';
                const contactMatch = fullText.match(/([\\u4e00-\\u9fa5]{2,4}\\s*1[3-9]\\d{9})/);
                if (contactMatch) contact = contactMatch[1];

                // 清理 URL：去掉 query 参数
                let cleanUrl = href.split('?')[0];
                results.push({
                    shop_url: cleanUrl,
                    shop_id: shopId,
                    shop_name: shopName.substring(0, 100),
                    main_products: mainProducts,
                    address: address,
                    contact: contact,
                });

                if (results.length >= 40) break;
            }
            return results;
        }
    """)
    return items


# asyncio is used by this module
import asyncio
