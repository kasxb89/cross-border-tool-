"""
人类行为模拟 — 弧线鼠标轨迹、随机点击位置、变速滚动、随机停顿
用于绕过 1688 baxia/x5sec 反爬检测
"""
import asyncio
import random
import math


def _bezier_point(t, p0, p1, p2):
    """二次贝塞尔曲线 B(t) = (1-t)^2*P0 + 2(1-t)t*P1 + t^2*P2"""
    x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t ** 2 * p2[0]
    y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t ** 2 * p2[1]
    return x, y


async def human_mouse_move(page, start_x, start_y, end_x, end_y, steps=25):
    """
    弧线鼠标移动：从 (start_x, start_y) 到 (end_x, end_y)
    使用随机控制点生成二次贝塞尔弧线
    """
    # 随机控制点（往弧线方向偏移 30%~70%）
    cp_x = (start_x + end_x) / 2 + random.randint(-80, 80)
    cp_y = (start_y + end_y) / 2 + random.randint(-60, 60)

    for i in range(steps):
        t = i / (steps - 1)
        x, y = _bezier_point(t, (start_x, start_y), (cp_x, cp_y), (end_x, end_y))
        await page.mouse.move(x, y)
        # 人类移动不是匀速的：开头和结尾慢，中间快
        delay = 0.002 + random.uniform(0, 0.006)
        if t < 0.2 or t > 0.8:
            delay *= 2  # 开始和结束阶段更慢
        await asyncio.sleep(delay)


async def human_click_at(page, x, y):
    """
    点击后有小幅随机抖动（人类手抖）
    先在目标附近微移，再点
    """
    # 临点击前微调（手抖）
    jitter_x = x + random.randint(-2, 2)
    jitter_y = y + random.randint(-2, 2)
    await page.mouse.move(jitter_x, jitter_y)
    await asyncio.sleep(random.uniform(0.03, 0.1))
    await page.mouse.click(jitter_x, jitter_y)
    await asyncio.sleep(random.uniform(0.05, 0.15))


async def human_click_selector(page, selector, offset_range=(-0.3, 0.3)):
    """
    点击元素内随机位置（不是元素正中）
    1. 拿到元素的 bounding box
    2. 在当前鼠标位置到随机目标画弧线
    3. 点击
    """
    box = await page.evaluate("""
        (sel) => {
            const el = document.querySelector(sel);
            if (!el) return null;
            const r = el.getBoundingClientRect();
            return {x: r.x, y: r.y, w: r.width, h: r.height};
        }
    """, selector)

    if not box or box["w"] <= 0 or box["h"] <= 0:
        # fallback: 直接点
        await page.locator(selector).first.click()
        return

    # 随机偏移（不在正中，偏向元素内随机位置）
    offset_x_ratio = random.uniform(*offset_range)
    offset_y_ratio = random.uniform(*offset_range)

    target_x = box["x"] + box["w"] * (0.5 + offset_x_ratio)
    target_y = box["y"] + box["h"] * (0.5 + offset_y_ratio)
    # 钳制在元素内
    target_x = max(box["x"] + 2, min(box["x"] + box["w"] - 2, target_x))
    target_y = max(box["y"] + 2, min(box["y"] + box["h"] - 2, target_y))

    # 随机起始位置（页面内随机）
    viewport = page.viewport_size or {"width": 1920, "height": 1080}
    start_x = random.randint(100, viewport["width"] - 100)
    start_y = random.randint(100, viewport["height"] - 100)

    await human_mouse_move(page, start_x, start_y, target_x, target_y)
    await human_click_at(page, target_x, target_y)


async def human_scroll(page, direction="down"):
    """
    模拟人类滚动：不是一次滚到位，而是分段、变速地滚
    """
    viewport = page.viewport_size or {"width": 1920, "height": 1080}
    vh = viewport["height"]

    if direction == "down":
        # 滚 1-3 段
        segments = random.randint(2, 5)
        for _ in range(segments):
            # 每段滚视口的 20%~50%
            scroll_amount = random.randint(int(vh * 0.15), int(vh * 0.5))
            # 用 wheel 比 scrollBy 更像人
            await page.mouse.wheel(0, scroll_amount)
            await asyncio.sleep(random.uniform(0.3, 1.2))
        # 有时停顿看一下再继续
        if random.random() < 0.3:
            await asyncio.sleep(random.uniform(1.0, 2.5))

    elif direction == "up":
        segments = random.randint(1, 3)
        for _ in range(segments):
            scroll_amount = random.randint(int(vh * 0.2), int(vh * 0.5))
            await page.mouse.wheel(0, -scroll_amount)
            await asyncio.sleep(random.uniform(0.2, 0.8))

    # 10% 概率回滚一点（人类经常往回瞟）
    if random.random() < 0.1:
        back = random.randint(50, 200)
        await page.mouse.wheel(0, -back)
        await asyncio.sleep(random.uniform(0.3, 0.8))


async def human_rand_delay(min_s=0.5, max_s=2.0):
    """随机等待"""
    await asyncio.sleep(random.uniform(min_s, max_s))


async def human_type_in(page, selector, text, min_delay=30, max_delay=120):
    """
    模拟人类打字：每个字符间隔有快有慢，偶尔停顿
    """
    el = page.locator(selector).first
    await el.click()
    await asyncio.sleep(random.uniform(0.1, 0.3))
    # 选中并清除原有内容
    await el.fill("")
    await asyncio.sleep(random.uniform(0.05, 0.15))

    for i, char in enumerate(text):
        await page.keyboard.type(char)
        # 打字速度不均匀
        delay = random.randint(min_delay, max_delay) / 1000.0
        # 偶尔犹豫一下（在字符边界处）
        if random.random() < 0.05:
            delay += random.uniform(0.2, 0.6)
        await asyncio.sleep(delay)


async def human_wander(page):
    """随机移动鼠标（像人类无意识移动）"""
    viewport = page.viewport_size or {"width": 1920, "height": 1080}
    for _ in range(random.randint(1, 3)):
        tx = random.randint(200, viewport["width"] - 200)
        ty = random.randint(150, viewport["height"] - 150)
        # 从当前鼠标位置移动到随机位置
        await page.mouse.move(tx, ty)
        await asyncio.sleep(random.uniform(0.05, 0.2))
