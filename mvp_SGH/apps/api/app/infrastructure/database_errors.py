"""Utilidades para interpretar errores devueltos por SQLAlchemy y sus drivers."""

from typing import Optional, Set

from sqlalchemy.exc import IntegrityError


def get_constraint_name(error: IntegrityError) -> Optional[str]:
    current: Optional[BaseException] = error.orig
    visited: Set[int] = set()
    while current is not None and id(current) not in visited:
        visited.add(id(current))
        constraint_name = getattr(current, "constraint_name", None)
        diagnostic = getattr(current, "diag", None)
        constraint_name = constraint_name or getattr(diagnostic, "constraint_name", None)
        if constraint_name:
            return constraint_name
        current = getattr(current, "__cause__", None) or getattr(current, "__context__", None)
    return None
