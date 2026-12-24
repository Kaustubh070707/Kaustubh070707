"""Repair vendor routing and SLA clock."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass
class Vendor:
    vendor_id: str
    categories: tuple[str, ...]
    regions: tuple[str, ...]
    sla_hours: int
    cost: float
    capacity: int
    quality: float  # 0..1 historical first-time-fix rate


DEFAULT_VENDORS = [
    Vendor("vendor-north-electronics", ("electronics", "appliance"), ("north", "default"), 48, 85.0, 40, 0.93),
    Vendor("vendor-south-electronics", ("electronics",), ("south", "default"), 72, 65.0, 60, 0.88),
    Vendor("vendor-express", ("electronics", "appliance", "furniture"), ("north", "south", "default"), 24, 140.0, 15, 0.96),
    Vendor("vendor-furniture", ("furniture",), ("north", "south", "default"), 96, 55.0, 30, 0.90),
    Vendor("vendor-appliance", ("appliance",), ("south", "default"), 60, 70.0, 35, 0.91),
]


def route_vendor(
    category: str,
    region: str,
    filed_at: datetime | None,
    vendors: list[Vendor] | None = None,
    open_assignments: dict[str, int] | None = None,
    target_sla_hours: int = 72,
) -> dict:
    vendors = vendors or DEFAULT_VENDORS
    open_assignments = open_assignments or {}
    eligible = [
        v for v in vendors
        if category in v.categories
        and (region in v.regions or "default" in v.regions)
        and open_assignments.get(v.vendor_id, 0) < v.capacity
    ]
    if not eligible:
        return {"vendor_id": None, "reason": "no vendor with capacity for category/region",
                "sla_due_at": None, "sla_hours": None, "cost": None}

    def rank(v: Vendor):
        meets_sla = v.sla_hours <= target_sla_hours
        # Prefer meeting SLA, then quality-adjusted cost.
        return (not meets_sla, v.cost / max(v.quality, 0.01))

    chosen = min(eligible, key=rank)
    due = filed_at + timedelta(hours=chosen.sla_hours) if filed_at else None
    return {
        "vendor_id": chosen.vendor_id,
        "sla_hours": chosen.sla_hours,
        "sla_due_at": due.isoformat() if due else None,
        "cost": chosen.cost,
        "quality": chosen.quality,
        "meets_target_sla": chosen.sla_hours <= target_sla_hours,
        "reason": "lowest quality-adjusted cost among vendors meeting category, region and capacity",
    }
