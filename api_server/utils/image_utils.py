"""图片路径解析工具"""

import json
import os
from typing import Optional

from config import get_settings
from utils.image_downloader import download_images


def get_local_image_paths(product: dict) -> list[str]:
    """
    从商品记录中提取本地图片路径

    Args:
        product: 商品数据库记录

    Returns:
        本地图片绝对路径列表
    """
    local_paths = product.get("local_image_paths")
    if isinstance(local_paths, str):
        local_paths = json.loads(local_paths)

    if not local_paths:
        return []

    settings = get_settings()
    product_id = product.get("id")
    # 处理相对路径 → 绝对路径
    resolved = []
    for p in local_paths:
        if not p:
            continue
        if not os.path.isabs(p):
            p = os.path.normpath(os.path.join(settings.image_dir, str(product_id), os.path.basename(p)))
        if os.path.isfile(p):
            resolved.append(p)
    return resolved


async def ensure_images_downloaded(product: dict, product_id: int) -> list[str]:
    """
    确保商品图片已下载到本地

    - 如果已有本地路径，直接返回
    - 如果只有远程 URL，下载后返回本地路径

    Args:
        product: 商品数据库记录
        product_id: 商品 ID

    Returns:
        本地图片绝对路径列表
    """
    # 先检查已有的本地路径
    local = get_local_image_paths(product)
    if local:
        return local

    # 尝试从 images 字段获取远程 URL 并下载
    images = product.get("images")
    if isinstance(images, str):
        images = json.loads(images)

    if not images:
        return []

    # 下载图片
    local_paths = download_images(images, product_id)

    # 更新数据库
    if local_paths:
        import models.product as ProductModel
        await ProductModel.update_images(product_id, local_paths)

    return [p for p in local_paths if p and os.path.isfile(p)]
