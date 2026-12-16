"""Supply chain KPIs: supplier OTIF, supplier PPM, inventory turnover and
days of inventory on hand.

YOUR TASK: replace each ``raise NotImplementedError`` with a working
implementation. The specification for each function is in its docstring.
Run the tests to check your work:

    .\\.venv\\Scripts\\python.exe -m pytest tests/unit/test_supply_chain.py -v

Conventions (same as the other KPI modules):
    * Rates are FRACTIONS between 0 and 1; PPM is parts per million.
    * Do NOT round inside these functions.
    * Invalid input raises ``ValueError`` with a message that names the bad
      argument (and, for lists, its index) and its value.
    * An undefined result returns ``None``.
    * Reuse ``checked_rate`` from ``autoinsight.analytics.ratios`` wherever a
      KPI is "part / whole". Don't rewrite its checks.

NEW in this exercise:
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

from autoinsight.analytics.ratios import checked_rate  # noqa: F401  (you'll use it)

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
    raise NotImplementedError("Your implementation goes here")


def is_in_full(delivery: Delivery) -> bool:
    """Return True if at least the ordered quantity was delivered.

    Business rule for this project: over-delivery counts as in full.
    """
    raise NotImplementedError("Your implementation goes here")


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
    raise NotImplementedError("Your implementation goes here")


# ---------------------------- Supplier PPM --------------------------------

def calculate_supplier_ppm(rejected_units: int, units_received: int) -> float | None:
    """Return rejected parts per million received from a supplier.

    Use ``checked_rate``, then scale by ``PPM_FACTOR``. ``None`` if nothing
    was received.

    Example:
        >>> calculate_supplier_ppm(18, 12_000)
        1500.0
    """
    raise NotImplementedError("Your implementation goes here")


# ------------------------------ Inventory ---------------------------------

def calculate_average_inventory(opening_value: float, closing_value: float) -> float:
    """Return the simple average of opening and closing inventory value.

    Raises:
        ValueError: If either value is negative.

    Example:
        >>> calculate_average_inventory(50_000, 30_000)
        40000.0
    """
    raise NotImplementedError("Your implementation goes here")


def calculate_inventory_turnover(
    cost_of_materials_consumed: float, average_inventory_value: float
) -> float | None:
    """Return how many times the inventory was used up and replaced in the period.

    Unlike the other KPIs this is NOT a fraction: 6.0 means "six times a
    year", so don't use ``checked_rate`` here (its "part <= whole" check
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
    raise NotImplementedError("Your implementation goes here")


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
    raise NotImplementedError("Your implementation goes here")
