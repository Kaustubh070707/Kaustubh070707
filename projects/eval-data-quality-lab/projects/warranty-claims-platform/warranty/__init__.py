"""Extended warranty and shipping-protection platform."""

from .decision import decide
from .evalset import labelled_cases
from .platform import DEFAULT_POLICY_TEXT, WarrantyPlatform, quote
from .policy import parse_policy
from .retrieval import ClauseIndex

__all__ = [
    "DEFAULT_POLICY_TEXT",
    "ClauseIndex",
    "WarrantyPlatform",
    "decide",
    "labelled_cases",
    "parse_policy",
    "quote",
]
