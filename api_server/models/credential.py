from typing import Optional
import json
from database import fetch, fetchrow, fetchval, execute
from utils.crypto import encrypt, decrypt


async def add_credential(
    name: str,
    provider: str,
    credential_type: str,
    plaintext_value: str,
    description: str = None,
) -> int:
    encrypted = encrypt(plaintext_value)
    row = await fetchrow(
        """
        INSERT INTO credentials (name, provider, credential_type, encrypted_value, description)
        VALUES ($1, $2, $3, $4, $5)
        RETURNING id
        """,
        name,
        provider,
        credential_type,
        encrypted,
        description,
    )
    return row["id"]


async def get_credential_value(credential_id: int) -> Optional[str]:
    row = await fetchrow(
        "SELECT encrypted_value FROM credentials WHERE id = $1 AND is_active = TRUE",
        credential_id,
    )
    if not row:
        return None
    return decrypt(row["encrypted_value"])


async def get_credential_by_name(name: str) -> Optional[str]:
    row = await fetchrow(
        "SELECT encrypted_value FROM credentials WHERE name = $1 AND is_active = TRUE",
        name,
    )
    if not row:
        return None
    return decrypt(row["encrypted_value"])


async def list_credentials(provider: str = None) -> list:
    if provider:
        rows = await fetch(
            """
            SELECT id, name, provider, credential_type, description, is_active, created_at
            FROM credentials WHERE provider = $1
            ORDER BY created_at DESC
            """,
            provider,
        )
    else:
        rows = await fetch(
            """
            SELECT id, name, provider, credential_type, description, is_active, created_at
            FROM credentials
            ORDER BY created_at DESC
            """,
        )
    return [dict(r) for r in rows]


async def deactivate_credential(credential_id: int):
    await execute(
        "UPDATE credentials SET is_active = FALSE, updated_at = NOW() WHERE id = $1",
        credential_id,
    )
