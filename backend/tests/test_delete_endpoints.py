"""DELETE endpoints really delete (they used to call AsyncSession.delete() without await),
and unknown keyboard layouts give 404 (they used to give 500)."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Caregiver, KeyboardLayout


async def test_delete_caregiver(
    client: httpx.AsyncClient, db: AsyncSession, make_caregiver: Callable[..., Any]
) -> None:
    removed = (await make_caregiver(name="Removed")).id
    kept = (await make_caregiver(name="Kept")).id

    response = await client.delete(f"/caregivers/{removed}")

    assert response.status_code == 204
    assert (await client.get(f"/caregivers/{removed}")).status_code == 404
    assert (await db.execute(select(Caregiver.id))).scalars().all() == [kept]
    assert (await client.delete(f"/caregivers/{removed}")).status_code == 404


async def test_delete_keyboard_layout(client: httpx.AsyncClient, db: AsyncSession) -> None:
    layouts = [KeyboardLayout(name="Removed"), KeyboardLayout(name="Kept")]
    db.add_all(layouts)
    await db.commit()
    removed, kept = (layout.id for layout in layouts)

    response = await client.delete(f"/keyboards/{removed}")

    assert response.status_code == 204
    assert (await db.execute(select(KeyboardLayout.id))).scalars().all() == [kept]


async def test_unknown_keyboard_layout_is_404(client: httpx.AsyncClient) -> None:
    get = await client.get("/keyboards/999")
    put = await client.put("/keyboards/999", json={"name": "Renamed"})
    delete = await client.delete("/keyboards/999")

    for response in (get, put, delete):
        assert response.status_code == 404
        assert response.json()["detail"] == "KeyboardLayout with id 999 not found"
