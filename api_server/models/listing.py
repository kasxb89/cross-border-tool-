from typing import Optional
import json
from database import fetch, fetchrow, fetchval, execute


async def create_listing(
    product_id: int,
    pricing_id: int = None,
    listing_title: str = None,
    listing_price: float = None,
) -> int:
    row = await fetchrow(
        """
        INSERT INTO ebay_listings (product_id, pricing_id, listing_title, listing_price)
        VALUES ($1, $2, $3, $4)
        RETURNING id
        """,
        product_id,
        pricing_id,
        listing_title,
        listing_price,
    )
    return row["id"]


async def get_listing(listing_id: int) -> Optional[dict]:
    row = await fetchrow("SELECT * FROM ebay_listings WHERE id = $1", listing_id)
    return dict(row) if row else None


async def list_listings(
    status: str = None,
    page: int = 1,
    page_size: int = 20,
) -> list:
    offset = (page - 1) * page_size
    if status:
        rows = await fetch(
            """
            SELECT el.*, p.title as product_title
            FROM ebay_listings el
            JOIN products_1688 p ON el.product_id = p.id
            WHERE el.status = $1
            ORDER BY el.created_at DESC
            LIMIT $2 OFFSET $3
            """,
            status,
            page_size,
            offset,
        )
    else:
        rows = await fetch(
            """
            SELECT el.*, p.title as product_title
            FROM ebay_listings el
            JOIN products_1688 p ON el.product_id = p.id
            ORDER BY el.created_at DESC
            LIMIT $1 OFFSET $2
            """,
            page_size,
            offset,
        )
    return [dict(r) for r in rows]


async def mark_exported(listing_ids: list):
    await execute(
        """
        UPDATE ebay_listings SET status = 'csv_exported', exported_at = NOW()
        WHERE id = ANY($1)
        """,
        listing_ids,
    )


async def update_listing_status(listing_id: int, status: str, ebay_item_id: str = None):
    await execute(
        """
        UPDATE ebay_listings
        SET status = $1, ebay_item_id = COALESCE($2, ebay_item_id),
            listed_at = CASE WHEN $1 = 'listed' THEN NOW() ELSE listed_at END
        WHERE id = $3
        """,
        status,
        ebay_item_id,
        listing_id,
    )
