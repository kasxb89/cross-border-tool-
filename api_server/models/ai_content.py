"""AI 生成内容 CRUD"""

import json
from typing import Optional
from database import fetch, fetchrow, fetchval, execute


async def save_ai_content(
    product_id: int,
    content_type: str,
    ollama_raw: dict,
    final_content: dict,
    deepseek_review: dict | None = None,
    ollama_model: str | None = None,
    deepseek_model: str = "deepseek-chat",
    review_score: float | None = None,
) -> int:
    """保存 AI 生成内容"""
    row = await fetchrow(
        """
        INSERT INTO ai_generated_content
            (product_id, content_type, ollama_raw, deepseek_review,
             final_content, ollama_model, deepseek_model, review_score)
        VALUES ($1, $2, $3::jsonb, $4::jsonb, $5::jsonb, $6, $7, $8)
        RETURNING id
        """,
        product_id,
        content_type,
        json.dumps(ollama_raw, ensure_ascii=False),
        json.dumps(deepseek_review, ensure_ascii=False) if deepseek_review else None,
        json.dumps(final_content, ensure_ascii=False),
        ollama_model,
        deepseek_model,
        review_score,
    )
    return row["id"]


async def get_ai_content(
    product_id: int,
    content_type: str | None = None,
    limit: int = 10,
) -> list[dict]:
    """获取某个商品的 AI 生成内容历史"""
    if content_type:
        rows = await fetch(
            """
            SELECT * FROM ai_generated_content
            WHERE product_id = $1 AND content_type = $2
            ORDER BY created_at DESC LIMIT $3
            """,
            product_id, content_type, limit,
        )
    else:
        rows = await fetch(
            """
            SELECT * FROM ai_generated_content
            WHERE product_id = $1
            ORDER BY created_at DESC LIMIT $2
            """,
            product_id, limit,
        )
    return [dict(r) for r in rows]


async def get_latest_ai_content(
    product_id: int,
    content_type: str,
) -> Optional[dict]:
    """获取最新的某类型 AI 内容"""
    row = await fetchrow(
        """
        SELECT * FROM ai_generated_content
        WHERE product_id = $1 AND content_type = $2
        ORDER BY created_at DESC LIMIT 1
        """,
        product_id, content_type,
    )
    return dict(row) if row else None
