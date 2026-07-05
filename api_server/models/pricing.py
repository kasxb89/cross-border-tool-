from typing import Optional
import json
from database import fetch, fetchrow, fetchval, execute


async def insert_pricing(
    product_id: int,
    suggested_price_usd: float,
    estimated_profit_cny: float,
    cost_breakdown: dict,
    analysis: str,
    deepseek_model: str,
    raw_response: dict,
) -> int:
    row = await fetchrow(
        """
        INSERT INTO pricing_results (product_id, suggested_price_usd, estimated_profit_cny,
                                     cost_breakdown, analysis, deepseek_model, raw_response)
        VALUES ($1, $2, $3, $4::jsonb, $5, $6, $7::jsonb)
        RETURNING id
        """,
        product_id,
        suggested_price_usd,
        estimated_profit_cny,
        json.dumps(cost_breakdown, ensure_ascii=False),
        analysis,
        deepseek_model,
        json.dumps(raw_response, ensure_ascii=False),
    )
    return row["id"]


async def get_pricing(pricing_id: int) -> Optional[dict]:
    row = await fetchrow("SELECT * FROM pricing_results WHERE id = $1", pricing_id)
    return dict(row) if row else None


async def list_pricing(
    product_id: int = None,
    adopted_only: bool = False,
    page: int = 1,
    page_size: int = 20,
) -> list:
    offset = (page - 1) * page_size
    conditions = []
    params = []

    if product_id:
        params.append(product_id)
        conditions.append(f"product_id = ${len(params)}")
    if adopted_only:
        conditions.append("is_adopted = TRUE")

    where = " AND ".join(conditions) if conditions else "TRUE"
    params.extend([page_size, offset])

    rows = await fetch(
        f"""
        SELECT * FROM pricing_results
        WHERE {where}
        ORDER BY created_at DESC
        LIMIT ${len(params) - 1} OFFSET ${len(params)}
        """,
        *params,
    )
    return [dict(r) for r in rows]


async def get_latest_pricing(product_id: int) -> Optional[dict]:
    row = await fetchrow(
        """
        SELECT * FROM pricing_results
        WHERE product_id = $1
        ORDER BY created_at DESC
        LIMIT 1
        """,
        product_id,
    )
    return dict(row) if row else None


async def get_latest_by_products(product_ids: list[int]) -> list:
    """获取多个商品的最新定价"""
    if not product_ids:
        return []
    rows = await fetch("""
        SELECT DISTINCT ON (product_id) *
        FROM pricing_results
        WHERE product_id = ANY($1::int[])
        ORDER BY product_id, created_at DESC
    """, product_ids)
    return [dict(r) for r in rows]


async def adopt_pricing(pricing_id: int):
    await execute(
        "UPDATE pricing_results SET is_adopted = TRUE WHERE id = $1",
        pricing_id,
    )
