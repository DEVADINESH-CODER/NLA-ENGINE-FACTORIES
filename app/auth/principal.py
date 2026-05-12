from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Principal:
    user_id: int
    email: str
    role: str
    plant_ids: tuple[int, ...]
