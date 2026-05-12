from __future__ import annotations

from typing import Any

from app.auth.passwords import hash_password, verify_password
from app.auth.principal import Principal
from app.db_rw import execute_rw, fetch_rw, fetchrow_rw


async def get_principal(user_id: int) -> Principal | None:
    row = await fetchrow_rw(
        "SELECT user_id, email, role::text AS role FROM app_users WHERE user_id = $1",
        user_id,
    )
    if not row:
        return None
    role = row["role"]
    if role == "manager":
        plants = await fetch_rw("SELECT plant_id FROM user_plants WHERE user_id = $1 ORDER BY plant_id", user_id)
        pids = tuple(r["plant_id"] for r in plants)
    else:
        pids = ()
    return Principal(user_id=row["user_id"], email=row["email"], role=role, plant_ids=pids)


async def get_user_by_email(email: str):
    em = email.strip().lower()
    return await fetchrow_rw(
        "SELECT user_id, email, password_hash, role::text AS role FROM app_users WHERE email = $1",
        em,
    )


async def authenticate(email: str, password: str) -> Principal | None:
    row = await get_user_by_email(email)
    if not row or not row["password_hash"]:
        return None
    if not verify_password(password, row["password_hash"]):
        return None
    return await get_principal(row["user_id"])


async def set_password(user_id: int, new_plain: str) -> None:
    h = hash_password(new_plain)
    await execute_rw("UPDATE app_users SET password_hash = $2 WHERE user_id = $1", user_id, h)


async def register_or_complete(
    email: str,
    password: str,
    *,
    default_role: str = "analyst",
) -> tuple[Principal, str]:
    """
    Returns (principal, status) where status is 'created' | 'password_set' | 'login_required'.
    Raises ValueError with message for business rule violations.
    """
    em = email.strip().lower()
    row = await get_user_by_email(em)
    if row is None:
        await execute_rw(
            """
            INSERT INTO app_users (email, password_hash, role)
            VALUES ($1, $2, $3::app_role)
            """,
            em,
            hash_password(password),
            default_role,
        )
        uid = (await fetchrow_rw("SELECT user_id FROM app_users WHERE email = $1", em))["user_id"]
        p = await get_principal(uid)
        assert p
        return p, "created"

    if row["password_hash"] is None:
        await set_password(row["user_id"], password)
        p = await get_principal(row["user_id"])
        assert p
        return p, "password_set"

    raise ValueError("This email already has a password. Use login instead.")


async def create_invited_user(email: str, role: str, plant_ids: list[int]) -> int:
    em = email.strip().lower()
    uid = await fetchrow_rw(
        """
        INSERT INTO app_users (email, password_hash, role)
        VALUES ($1, NULL, $2::app_role)
        ON CONFLICT (email) DO NOTHING
        RETURNING user_id
        """,
        em,
        role,
    )
    if uid is None:
        raise ValueError("Email already registered")
    user_id = uid["user_id"]
    await execute_rw("DELETE FROM user_plants WHERE user_id = $1", user_id)
    for pid in plant_ids:
        await execute_rw(
            "INSERT INTO user_plants (user_id, plant_id) VALUES ($1, $2) ON CONFLICT DO NOTHING",
            user_id,
            pid,
        )
    return user_id


async def list_users() -> list[dict[str, Any]]:
    rows = await fetch_rw(
        """
        SELECT u.user_id, u.email, u.role::text AS role, u.password_hash IS NOT NULL AS has_password,
               COALESCE(array_agg(up.plant_id) FILTER (WHERE up.plant_id IS NOT NULL), ARRAY[]::int[]) AS plant_ids
        FROM app_users u
        LEFT JOIN user_plants up ON up.user_id = u.user_id
        GROUP BY u.user_id, u.email, u.role
        ORDER BY u.user_id
        """
    )
    out: list[dict[str, Any]] = []
    for r in rows:
        pids = list(r["plant_ids"]) if r["plant_ids"] else []
        out.append(
            {
                "user_id": r["user_id"],
                "email": r["email"],
                "role": r["role"],
                "has_password": r["has_password"],
                "plant_ids": pids,
            }
        )
    return out


async def line_in_plants(line_id: int, plant_ids: list[int]) -> bool:
    if not plant_ids:
        return False
    row = await fetchrow_rw(
        "SELECT 1 FROM production_lines WHERE line_id = $1 AND plant_id = ANY($2::int[])",
        line_id,
        plant_ids,
    )
    return row is not None


async def admin_update_user(user_id: int, role: str, plant_ids: list[int]) -> None:
    if role == "manager" and not plant_ids:
        raise ValueError("Managers must be assigned at least one plant")
    row = await fetchrow_rw("SELECT role::text AS role FROM app_users WHERE user_id = $1", user_id)
    if not row:
        raise ValueError("User not found")
    if row["role"] == "admin" and role != "admin":
        cnt = await fetchrow_rw("SELECT COUNT(*) AS c FROM app_users WHERE role = 'admin'::app_role")
        if int(cnt["c"]) <= 1:
            raise ValueError("Cannot change the only remaining administrator to a different role")
    await execute_rw("UPDATE app_users SET role = $2::app_role WHERE user_id = $1", user_id, role)
    await execute_rw("DELETE FROM user_plants WHERE user_id = $1", user_id)
    for pid in plant_ids:
        await execute_rw(
            "INSERT INTO user_plants (user_id, plant_id) VALUES ($1, $2) ON CONFLICT DO NOTHING",
            user_id,
            pid,
        )
