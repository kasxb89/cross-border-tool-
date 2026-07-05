from typing import Optional
import json
from database import fetch, fetchrow, fetchval, execute


async def insert_product(
    source_id: str,
    title: str,
    price_min: float,
    price_max: float,
    min_order: int,
    category: str,
    specs: dict,
    images: list,
    source_url: str,
    raw_data: dict,
) -> int:
    row = await fetchrow(
        """
        INSERT INTO products_1688 (source_id, title, price_min, price_max, min_order,
                                   category, specs, images, source_url, raw_data)
        VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, $8::jsonb, $9, $10::jsonb)
        ON CONFLICT (source_id) DO UPDATE SET
            title = EXCLUDED.title,
            price_min = EXCLUDED.price_min,
            price_max = EXCLUDED.price_max,
            min_order = EXCLUDED.min_order,
            specs = EXCLUDED.specs,
            images = EXCLUDED.images,
            raw_data = EXCLUDED.raw_data,
            updated_at = NOW()
        RETURNING id
        """,
        source_id,
        title,
        price_min,
        price_max,
        min_order,
        category,
        json.dumps(specs, ensure_ascii=False),
        json.dumps(images, ensure_ascii=False),
        source_url,
        json.dumps(raw_data, ensure_ascii=False),
    )
    return row["id"]


async def get_product(product_id: int) -> Optional[dict]:
    row = await fetchrow(
        "SELECT * FROM products_1688 WHERE id = $1", product_id
    )
    return dict(row) if row else None


async def list_products(
    keyword: str = None,
    page: int = 1,
    page_size: int = 20,
) -> list:
    offset = (page - 1) * page_size
    if keyword:
        rows = await fetch(
            """
            SELECT * FROM products_1688
            WHERE title ILIKE $1
            ORDER BY created_at DESC
            LIMIT $2 OFFSET $3
            """,
            f"%{keyword}%",
            page_size,
            offset,
        )
    else:
        rows = await fetch(
            """
            SELECT * FROM products_1688
            ORDER BY created_at DESC
            LIMIT $1 OFFSET $2
            """,
            page_size,
            offset,
        )
    return [dict(r) for r in rows]


async def update_images(product_id: int, local_paths: list):
    await execute(
        "UPDATE products_1688 SET local_image_paths = $1::jsonb, updated_at = NOW() WHERE id = $2",
        json.dumps(local_paths, ensure_ascii=False),
        product_id,
    )


async def update_product_detail(product_id: int, specs: dict, raw_data: dict):
    await execute(
        "UPDATE products_1688 SET specs = $1::jsonb, raw_data = $2::jsonb, updated_at = NOW() WHERE id = $3",
        json.dumps(specs, ensure_ascii=False),
        json.dumps(raw_data, ensure_ascii=False),
        product_id,
    )


async def product_count(keyword: str = None) -> int:
    if keyword:
        return await fetchval(
            "SELECT count(*) FROM products_1688 WHERE title ILIKE $1",
            f"%{keyword}%",
        )
    return await fetchval("SELECT count(*) FROM products_1688")
