import os
import time
import random
import requests
from config import get_settings


def download_images(image_urls: list, product_id: int) -> list:
    """下载图片到本地，返回本地路径列表"""
    settings = get_settings()
    product_dir = os.path.join(settings.image_dir, str(product_id))
    os.makedirs(product_dir, exist_ok=True)

    local_paths = []

    for i, url in enumerate(image_urls):
        # 清理 URL（有可能带查询参数）
        if not url.startswith("http"):
            # 1688 图片可能是 // 开头
            url = "https:" + url if url.startswith("//") else url

        ext = ".jpg"
        if ".png" in url:
            ext = ".png"
        elif ".webp" in url:
            ext = ".webp"

        filename = f"{i+1:02d}{ext}"
        filepath = os.path.join(product_dir, filename)

        if os.path.exists(filepath):
            local_paths.append(filepath)
            continue

        for attempt in range(settings.scraper_max_retries):
            try:
                headers = {
                    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
                    "Referer": "https://www.1688.com/",
                }
                resp = requests.get(url, headers=headers, timeout=30)
                if resp.status_code == 200:
                    with open(filepath, "wb") as f:
                        f.write(resp.content)
                    local_paths.append(filepath)
                    time.sleep(random.uniform(0.5, 1.5))
                    break
                elif resp.status_code == 404:
                    break
            except Exception:
                if attempt < settings.scraper_max_retries - 1:
                    time.sleep(2 ** attempt)
        else:
            local_paths.append(None)

    return [p for p in local_paths if p is not None]
