"""
schema.py
Econometric panel schema and JSON Schema definition for structured EU climate policy extraction.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import List, Optional


@dataclass
class PolicyPanelRecord:
    celex_id: str
    official_ref: str
    short_name: str
    instrument_type: str               # Regulation | Directive | Decision
    adoption_year: Optional[int]
    effective_year: Optional[int]
    mechanism: str                     # Cap-and-Trade | Border Carbon Pricing | Regulatory Mandate | etc.
    free_allocation_rule: str          # High Free Allocation | Targeted Free Allocation | Phase-Out | Unchanged | Not Applicable
    nace_sectors: List[str]            # Extracted NACE Rev. 2 codes (e.g., C24, D35, H51)
    headline_target_pct: Optional[float]
    source_quote: str                  # Exact verbatim sentence supporting the extraction

    def to_flat_dict(self) -> dict:
        d = asdict(self)
        d["nace_sectors"] = ";".join(sorted(set(self.nace_sectors)))
        d["n_sectors"] = len(set(self.nace_sectors))
        return d


LLM_JSON_SCHEMA = {
    "type": "object",
    "required": [
        "instrument_type", "adoption_year", "effective_year",
        "mechanism", "free_allocation_rule", "nace_sectors",
        "headline_target_pct", "source_quote",
    ],
    "properties": {
        "instrument_type": {"type": "string", "enum": ["Regulation", "Directive", "Decision"]},
        "adoption_year": {"type": ["integer", "null"]},
        "effective_year": {"type": ["integer", "null"]},
        "mechanism": {
            "type": "string",
            "enum": [
                "Cap-and-Trade", "Border Carbon Pricing", "Supply Adjustment (MSR)",
                "Carbon Leakage Shield", "Binding Framework Target",
                "Fiscal Transfer / Subsidy", "Regulatory Mandate", "Industrial Policy",
            ],
        },
        "free_allocation_rule": {
            "type": "string",
            "enum": [
                "High Free Allocation", "Targeted Free Allocation",
                "Phase-Out", "Unchanged", "Not Applicable",
            ],
        },
        "nace_sectors": {"type": "array", "items": {"type": "string"}},
        "headline_target_pct": {"type": ["number", "null"]},
        "source_quote": {"type": "string"},
    },
}
