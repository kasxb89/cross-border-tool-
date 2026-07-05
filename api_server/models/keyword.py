"""关键词 CRUD"""
from database import fetch, fetchrow, fetchval, execute


async def list_active() -> list:
    """获取所有启用的关键词"""
    rows = await fetch("SELECT keyword, pages FROM keywords WHERE is_active = TRUE ORDER BY id")
    return [dict(r) for r in rows]


async def add(keyword: str, pages: int = 1, channel: str = "1688"):
    """新增关键词（重复则激活+更新channel）"""
    await execute(
        "INSERT INTO keywords (keyword, pages, channel) VALUES ($1, $2, $3) ON CONFLICT (keyword) DO UPDATE SET is_active = TRUE, channel = $3, updated_at = NOW()",
        keyword, pages, channel,
    )


async def deactivate(keyword: str):
    """停用关键词"""
    await execute("UPDATE keywords SET is_active = FALSE, updated_at = NOW() WHERE keyword = $1", keyword)


async def all_keywords() -> list:
    """获取所有关键词（含停用的）"""
    rows = await fetch("SELECT * FROM keywords ORDER BY id")
    return [dict(r) for r in rows]
