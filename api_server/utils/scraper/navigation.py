"""
人类行为导航辅助：goto、back、hover 等
对 human_behavior.py 的高层封装
"""
import random
from utils.human_behavior import (
    human_rand_delay, human_wander, human_scroll,
    human_click_selector, human_mouse_move,
)


async def human_goto(page, url: str, timeout: int = 45000):
    """模拟人类导航到 URL"""
    await human_wander(page)
    await human_rand_delay(0.3, 0.8)
    await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
    await human_rand_delay(1.5, 3.5)


async def go_back(page):
    """模拟人类点击返回（有时用浏览器后退，有时重新导航）"""
    await human_rand_delay(1.0, 2.0)
    if random.random() < 0.7:
        await page.go_back(wait_until="domcontentloaded", timeout=30000)
    await human_rand_delay(1.0, 2.5)
