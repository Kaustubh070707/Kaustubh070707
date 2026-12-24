"""Claim ingestion: validation and normalisation of raw claim payloads."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime

from .policy import PERILS

REQUIRED_FIELDS = ("claim_id", "policy_id", "peril", "amount", "incident_date", "filed_at")


def parse_date(value) -> date | None:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, str):
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return None


def parse_datetime(value) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            parsed = parse_date(value)
            return datetime(parsed.year, parsed.month, parsed.day) if parsed else None
    return None


def normalise_peril(value: str) -> str:
    low = " ".join(str(value).lower().replace("_", " ").replace("-", " ").split())
    aliases = {
        "cracked screen": "screen crack",
        "screen damage": "screen crack",
        "accident": "accidental damage",
        "breakdown": "mechanical failure",
        "stolen": "theft",
        "lost": "loss",
        "water": "water damage",
        "cosmetic": "cosmetic damage",
        "intentional": "intentional damage",
        "battery": "battery failure",
        "shipping": "shipping damage",
        "defect": "manufacturing defect",
    }
    if low in PERILS:
        return low
    for alias, canonical in aliases.items():
        if alias in low:
            return canonical
    return low


@dataclass
class Claim:
    claim_id: str
    policy_id: str
    peril: str
    amount: float
    incident_date: date | None
    filed_at: datetime | None
    product: str = ""
    category: str = "electronics"
    region: str = "default"
    product_price: float | None = None
    purchase_date: date | None = None
    evidence: list[str] = field(default_factory=list)
    claimant_id: str = ""
    prior_claims: int = 0
    duplicate_of: str | None = None
    invoice_verified: bool = True
    description: str = ""
    validation_errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        data = asdict(self)
        for key in ("incident_date", "purchase_date"):
            data[key] = data[key].isoformat() if data[key] else None
        data["filed_at"] = self.filed_at.isoformat() if self.filed_at else None
        return data


def ingest_claim(raw: dict) -> Claim:
    errors: list[str] = []
    for name in REQUIRED_FIELDS:
        if raw.get(name) in (None, ""):
            errors.append(f"missing required field: {name}")

    try:
        amount = float(raw.get("amount", 0))
        if amount <= 0:
            errors.append("amount must be positive")
    except (TypeError, ValueError):
        amount = 0.0
        errors.append("amount is not numeric")

    incident = parse_date(raw.get("incident_date"))
    if raw.get("incident_date") and incident is None:
        errors.append("incident_date is not a valid date")
    filed = parse_datetime(raw.get("filed_at"))
    if raw.get("filed_at") and filed is None:
        errors.append("filed_at is not a valid timestamp")

    evidence = raw.get("evidence") or []
    if isinstance(evidence, str):
        evidence = [evidence]

    return Claim(
        claim_id=str(raw.get("claim_id", "")),
        policy_id=str(raw.get("policy_id", "")),
        peril=normalise_peril(raw.get("peril", "")),
        amount=amount,
        incident_date=incident,
        filed_at=filed,
        product=str(raw.get("product", "")),
        category=str(raw.get("category", "electronics")).lower(),
        region=str(raw.get("region", "default")).lower(),
        product_price=float(raw["product_price"]) if raw.get("product_price") else None,
        purchase_date=parse_date(raw.get("purchase_date")),
        evidence=[str(e).lower() for e in evidence],
        claimant_id=str(raw.get("claimant_id", "")),
        prior_claims=int(raw.get("prior_claims", 0) or 0),
        duplicate_of=raw.get("duplicate_of"),
        invoice_verified=bool(raw.get("invoice_verified", True)),
        description=str(raw.get("description", "")),
        validation_errors=errors,
    )
