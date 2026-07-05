"""调试会话 CRUD"""

import json
from typing import Optional
from database import fetch, fetchrow, fetchval, execute


async def create_debug_session(
    task: str,
    step: str,
    error_message: str,
    url: str = "",
    screenshot_path: str = "",
    scraper_version: str = "",
    extra_context: dict | None = None,
) -> int:
    """创建新的调试会话"""
    row = await fetchrow(
        """
        INSERT INTO debug_sessions
            (task, step, error_message, url, screenshot_path,
             scraper_version, extra_context, status)
        VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, 'captured')
        RETURNING id
        """,
        task,
        step,
        error_message,
        url,
        screenshot_path,
        scraper_version,
        json.dumps(extra_context, ensure_ascii=False) if extra_context else None,
    )
    return row["id"]


async def update_vision_analysis(session_id: int, vision_analysis: dict):
    """保存视觉模型分析结果"""
    await execute(
        """
        UPDATE debug_sessions
        SET vision_analysis = $1::jsonb, status = 'vision_analyzed', updated_at = NOW()
        WHERE id = $2
        """,
        json.dumps(vision_analysis, ensure_ascii=False),
        session_id,
    )


async def update_deepseek_fix(session_id: int, fix_suggestion: dict):
    """保存 DeepSeek 修复建议"""
    await execute(
        """
        UPDATE debug_sessions
        SET fix_suggestion = $1::jsonb, status = 'fix_suggested', updated_at = NOW()
        WHERE id = $2
        """,
        json.dumps(fix_suggestion, ensure_ascii=False),
        session_id,
    )


async def mark_fix_applied(session_id: int):
    """标记修复已应用"""
    await execute(
        "UPDATE debug_sessions SET status = 'fix_applied', updated_at = NOW() WHERE id = $1",
        session_id,
    )


async def get_debug_session(session_id: int) -> Optional[dict]:
    """获取单条调试会话"""
    row = await fetchrow("SELECT * FROM debug_sessions WHERE id = $1", session_id)
    return dict(row) if row else None


async def list_debug_sessions(
    status: str | None = None,
    task: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> list[dict]:
    """列出调试会话"""
    offset = (page - 1) * page_size
    conditions = []
    params = []

    if status:
        params.append(status)
        conditions.append(f"status = ${len(params)}")
    if task:
        params.append(task)
        conditions.append(f"task = ${len(params)}")

    where = " AND ".join(conditions) if conditions else "TRUE"
    params.extend([page_size, offset])

    rows = await fetch(
        f"""
        SELECT * FROM debug_sessions
        WHERE {where}
        ORDER BY created_at DESC
        LIMIT ${len(params) - 1} OFFSET ${len(params)}
        """,
        *params,
    )
    return [dict(r) for r in rows]


async def count_debug_sessions(status: str | None = None, task: str | None = None) -> int:
    """统计调试会话数"""
    conditions = []
    params = []

    if status:
        params.append(status)
        conditions.append(f"status = ${len(params)}")
    if task:
        params.append(task)
        conditions.append(f"task = ${len(params)}")

    where = " AND ".join(conditions) if conditions else "TRUE"
    return await fetchval(
        f"SELECT count(*) FROM debug_sessions WHERE {where}",
        *params,
    )


async def get_unresolved_sessions() -> list[dict]:
    """获取未解决的调试会话（status 不是 fix_applied）"""
    rows = await fetch(
        """
        SELECT * FROM debug_sessions
        WHERE status IN ('captured', 'vision_analyzed', 'fix_suggested')
        ORDER BY created_at DESC
        LIMIT 20
        """
    )
    return [dict(r) for r in rows]
