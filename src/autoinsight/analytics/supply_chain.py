"""Supply chain KPIs: supplier OTIF, supplier PPM, inventory turnover and
days of inventory on hand.

Tests: tests/unit/test_supply_chain.py

Conventions (same as the other KPI modules):
    * Rates are FRACTIONS between 0 and 1; PPM is parts per million.
    * Do NOT round inside these functions.
    * Invalid input raises ``ValueError`` with a message that names the bad
      argument (and, for lists, its index) and its value.
    * An undefined result returns ``None``.
    * ``checked_rate`` (analytics/ratios.py) is reused wherever a KPI is
      "part / whole".

Design notes:
    * Dates. OTIF works on delivery RECORDS that hold ``datetime.date``
      values, like the rows you'll get from the database. Python compares
      dates with ``<`` and ``<=`` just like numbers.
    * Small building blocks. ``is_on_time`` and ``is_in_full`` answer one
      question about one delivery; ``calculate_otif`` combines them over a
      list. Small functions are easier to test and to reuse.

Formulas (docs/01_requirements_analysis.md, section 4.4):
    Supplier OTIF           = Deliveries on time AND in full / Total deliveries
    Supplier quality (PPM)  = Rejected units received / Units received x 1,000,000
    Average inventory       = (Opening inventory + Closing inventory) / 2
    Inventory turnover      = Cost of materials consumed / Average inventory value
    Days of inventory       = Inventory on hand / Average daily consumption
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from autoinsight.analytics.ratios import checked_rate

PPM_FACTOR = 1_000_000


@dataclass(frozen=True)
class Delivery:
    """One supplier delivery against one purchase order line.

    ``frozen=True`` makes it read-only once created, like a database row.
    """

    promised_date: date
    delivered_date: date
    quantity_ordered: int
    quantity_delivered: int


# ------------------------------- OTIF -------------------------------------

def is_on_time(delivery: Delivery) -> bool:
    """Return True if the delivery arrived on or before the promised date.

    Business rule for this project: early counts as on time. (Some plants use
    a delivery window and count early as a miss too; we keep it simple.)
    """
    return delivery.delivered_date <= delivery.promised_date


def is_in_full(delivery: Delivery) -> bool:
    """Return True if at least the ordered quantity was delivered.

    Business rule for this project: over-delivery counts as in full.
    """
    return delivery.quantity_delivered >= delivery.quantity_ordered


def calculate_otif(deliveries: Sequence[Delivery]) -> float | None:
    """Return the share of deliveries that were BOTH on time and in full.

    Validate every delivery first:
        * quantity_ordered must be > 0
        * quantity_delivered must be >= 0
    The error message must give the delivery's index in the list, e.g.
    "deliveries[3].quantity_ordered must be > 0, got 0".

    Returns:
        A fraction between 0 and 1, or ``None`` for an empty list.

    Example:
        5 deliveries, 2 of them on time and in full -> 0.4
    """
    for i, delivery in enumerate(deliveries):
        if delivery.quantity_ordered <= 0:
            raise ValueError(
                f"deliveries[{i}].quantity_ordered must be > 0, got {delivery.quantity_ordered}"
            )
        if delivery.quantity_delivered < 0:
            raise ValueError(
                f"deliveries[{i}].quantity_delivered must be >= 0, "
                f"got {delivery.quantity_delivered}"
            )

    if not deliveries:
        return None

    otif_count = sum(1 for d in deliveries if is_on_time(d) and is_in_full(d))
    return otif_count / len(deliveries)


# ---------------------------- Supplier PPM --------------------------------

def calculate_supplier_ppm(rejected_units: int, units_received: int) -> float | None:
    """Return rejected parts per million received from a supplier.

    Uses ``checked_rate``, then scales by ``PPM_FACTOR``. ``None`` if nothing
    was received.

    Example:
        >>> calculate_supplier_ppm(18, 12_000)
        1500.0
    """
    rejected_share = checked_rate(
        rejected_units, units_received, "rejected_units", "units_received"
    )
    if rejected_share is None:
        return None
    return rejected_share * PPM_FACTOR


# ------------------------------ Inventory ---------------------------------

def _check_non_negative(value: float, name: str) -> None:
    """Raise ValueError if ``value`` is negative. Shared by the inventory KPIs."""
    if value < 0:
        raise ValueError(f"{name} must be >= 0, got {value}")


def calculate_average_inventory(opening_value: float, closing_value: float) -> float:
    """Return the simple average of opening and closing inventory value.

    Raises:
        ValueError: If either value is negative.

    Example:
        >>> calculate_average_inventory(50_000, 30_000)
        40000.0
    """
    _check_non_negative(opening_value, "opening_value")
    _check_non_negative(closing_value, "closing_value")
    return (opening_value + closing_value) / 2


def calculate_inventory_turnover(
    cost_of_materials_consumed: float, average_inventory_value: float
) -> float | None:
    """Return how many times the inventory was used up and replaced in the period.

    Unlike the other KPIs this is NOT a fraction: 6.0 means "six times a
    year", so ``checked_rate`` is not used here (its "part <= whole" check
    would wrongly reject it).

    Returns:
        Turnover, or ``None`` if average inventory is 0 (nothing held, so
        "times replaced" is meaningless).

    Raises:
        ValueError: If either value is negative.

    Example:
        >>> calculate_inventory_turnover(240_000, 40_000)
        6.0
    """
    _check_non_negative(cost_of_materials_consumed, "cost_of_materials_consumed")
    _check_non_negative(average_inventory_value, "average_inventory_value")
    if average_inventory_value == 0:
        return None
    return cost_of_materials_consumed / average_inventory_value


def calculate_days_of_inventory(
    inventory_on_hand: float, average_daily_consumption: float
) -> float | None:
    """Return how many days current stock would last at the usual usage rate.

    Both arguments must use the SAME unit (both in pieces, or both in money).

    Returns:
        Days of cover, or ``None`` if daily consumption is 0 (the stock is
        never used, so it would last forever).

    Raises:
        ValueError: If either value is negative.

    Example:
        >>> calculate_days_of_inventory(30_000, 1_000)
        30.0
    """
    _check_non_negative(inventory_on_hand, "inventory_on_hand")
    _check_non_negative(average_daily_consumption, "average_daily_consumption")
    if average_daily_consumption == 0:
        return None
    return inventory_on_hand / average_daily_consumption
