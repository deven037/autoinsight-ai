"""Shared helper for "part / whole" KPIs.

Used by quality.py and supply_chain.py so the same checks are written once.
"""

from __future__ import annotations


def checked_rate(part: float, whole: float, part_name: str, whole_name: str) -> float | None:
    """Return ``part / whole`` after validating both values.

    The ``*_name`` arguments are only used to build clear error messages,
    e.g. "defective_units (120) cannot exceed units_inspected (100)".

    Returns:
        A fraction between 0 and 1, or ``None`` if ``whole`` is 0.

    Raises:
        ValueError: If either value is negative, or part > whole.
    """
    if part < 0:
        raise ValueError(f"{part_name} must be >= 0, got {part}")
    if whole < 0:
        raise ValueError(f"{whole_name} must be >= 0, got {whole}")
    if part > whole:
        raise ValueError(f"{part_name} ({part}) cannot exceed {whole_name} ({whole})")
    if whole == 0:
        return None
    return part / whole
