"""Simulated purchasing, deliveries and daily inventory for each material.

Policy (docs/design/simulator_design.md, section 4): every Monday the planner orders
enough to bring stock plus open orders up to "lead time + 1 week + safety stock" of
average consumption, rounded up to whole lots. Each order is delivered once, maybe
late (supplier on-time rate), maybe short (supplier in-full rate), and a few parts
are rejected at goods-in (supplier defect PPM). Production is not limited by
material in this version: if stock would go below 0 it is recorded as 0.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from autoinsight.simulation import plant
from autoinsight.simulation.building_blocks import delivery_delays

SUPPLIERS = {s.code: s for s in plant.SUPPLIERS}


def daily_consumption(production: pd.DataFrame) -> pd.DataFrame:
    """Material used per day: every part made (good, reworked or scrapped) uses material.

    Returns one column per material code, one row per day of the simulated year.
    """
    days = pd.date_range(plant.FIRST_DAY, plant.LAST_DAY, freq="D")
    parts = (production.groupby(["production_date", "line_code"])["total_count"].sum()
             .unstack(fill_value=0).reindex(days, fill_value=0))
    usage = pd.DataFrame(index=days)
    for material in plant.MATERIALS:
        used = sum(parts.get(line, 0) * qty for line, qty in material.usage_per_part.items())
        usage[material.code] = used
    return usage


def simulate_supply(rng: np.random.Generator,
                    production: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (deliveries, inventory) for every material."""
    usage = daily_consumption(production)
    deliveries: list[dict] = []
    inventory: list[dict] = []
    for material in plant.MATERIALS:
        orders, stock = _simulate_material(rng, material, usage[material.code])
        deliveries += orders
        inventory += stock

    deliveries_df = pd.DataFrame(deliveries).sort_values(
        ["order_date", "material_code"], ignore_index=True)
    deliveries_df.insert(0, "po_number", [f"PO-{i:05d}" for i in range(1, len(deliveries_df) + 1)])
    return deliveries_df, pd.DataFrame(inventory)


def _simulate_material(rng: np.random.Generator, material: plant.Material,
                       used: pd.Series) -> tuple[list[dict], list[dict]]:
    supplier = SUPPLIERS[material.supplier]
    average = float(used.mean())  # the planner's forecast: average daily use over the year
    cover_days = supplier.lead_time_days + 7 + plant.SAFETY_STOCK_DAYS
    on_hand = plant.OPENING_STOCK_DAYS * average
    open_orders: list[dict] = []
    orders: list[dict] = []
    stock: list[dict] = []

    for day, consumed in used.items():
        if day.day_of_week == plant.ORDER_WEEKDAY:
            on_order = sum(o["quantity_ordered"] for o in open_orders)
            shortfall = cover_days * average - on_hand - on_order
            if shortfall > 0:
                order = _place_order(rng, material, supplier, day,
                                     plant.ORDER_LOT * math.ceil(shortfall / plant.ORDER_LOT))
                orders.append(order)
                open_orders.append(order)

        arriving = [o for o in open_orders if o["delivered_date"] == day]
        received = float(sum(o["quantity_delivered"] - o["quantity_rejected"] for o in arriving))
        open_orders = [o for o in open_orders if o["delivered_date"] != day]

        on_hand = max(on_hand + received - consumed, 0.0)
        stock.append({
            "material_code": material.code,
            "inventory_date": day,
            "received_qty": round(received, 2),
            "consumed_qty": round(float(consumed), 2),
            "closing_qty": round(on_hand, 2),
        })
    return orders, stock


def _place_order(rng: np.random.Generator, material: plant.Material,
                 supplier: plant.Supplier, day: pd.Timestamp, quantity: int) -> dict:
    promised = day + pd.Timedelta(days=supplier.lead_time_days)
    delay = int(delivery_delays(rng, supplier.on_time_rate, supplier.mean_days_late, 1)[0])
    in_full = rng.random() < supplier.in_full_rate
    low, high = plant.SHORT_DELIVERY_RANGE
    delivered = quantity if in_full else math.floor(quantity * rng.uniform(low, high))
    rejected = int(rng.binomial(delivered, supplier.defect_ppm / 1_000_000))
    return {
        "material_code": material.code,
        "supplier_code": supplier.code,
        "order_date": day,
        "promised_date": promised,
        "delivered_date": promised + pd.Timedelta(days=delay),
        "quantity_ordered": quantity,
        "quantity_delivered": delivered,
        "quantity_rejected": rejected,
    }
