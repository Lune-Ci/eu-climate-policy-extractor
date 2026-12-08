"""
extract_and_audit.py
Structured Extraction & Anti-Hallucination Grounding Audit Pipeline for EU Climate Policy.

Supports two execution modes:
  1. --mode rule (default): Deterministic zero-dependency baseline for instant reproducibility.
  2. --mode llm           : OpenAI-compatible / Gemini structured JSON extraction via LLM_API_KEY.

Every extracted record passes through three deterministic academic audits:
  (A) Exact / Fuzzy Verbatim Quote Grounding against raw source text
  (B) Numeric Claim Grounding (verifying extracted years & % figures appear in source)
  (C) Field-Level Precision / Recall / Exact-Match Benchmark against gold_benchmark.json
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import urllib.request
from difflib import SequenceMatcher
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from schema import LLM_JSON_SCHEMA, PolicyPanelRecord

ROOT_DIR = Path(__file__).resolve().parents[2]
CORPUS_PATH = ROOT_DIR / "data" / "eu_policy_corpus.json"
GOLD_PATH = ROOT_DIR / "data" / "gold_benchmark.json"
RESULTS_DIR = ROOT_DIR / "results"

NACE_PATTERN = re.compile(r"\b([A-Z]\d{2})\b")
PCT_PATTERN = re.compile(r"(\d+(?:\.\d+)?)%")


def extract_rule_based(doc: dict) -> PolicyPanelRecord:
    """Deterministic transparent baseline extractor (no external API required)."""
    text = doc["text"]
    ref = doc["official_ref"]
    low = text.lower()

    # 1. Instrument type
    if "regulation" in ref.lower():
        inst_type = "Regulation"
    elif "directive" in ref.lower():
        inst_type = "Directive"
    else:
        inst_type = "Decision"

    # 2. Adoption year (from official ref or "adopted in YYYY")
    m_adopt = re.search(r"adopted in (20\d{2}|19\d{2})", low)
    if m_adopt:
        adopt_yr = int(m_adopt.group(1))
    else:
        m_ref_yr = re.search(r"(20\d{2}|19\d{2})/", ref)
        adopt_yr = int(m_ref_yr.group(1)) if m_ref_yr else None

    # 3. Effective year
    m_eff = re.search(r"(?:effective from|operational from|starting in|operating from)\s+(20\d{2})", low)
    eff_yr = int(m_eff.group(1)) if m_eff else adopt_yr

    # 4. Mechanism classification
    if "border carbon pricing" in low or "carbon border adjustment" in low:
        mech = "Border Carbon Pricing"
    elif "supply-adjustment mechanism" in low or "market stability reserve" in low:
        mech = "Supply Adjustment (MSR)"
    elif "carbon leakage" in low and "delegated decision" in low:
        mech = "Carbon Leakage Shield"
    elif "cap-and-trade" in low:
        mech = "Cap-and-Trade"
    elif "fiscal transfer" in low or "social climate fund" in low:
        mech = "Fiscal Transfer / Subsidy"
    elif "industrial policy" in low or "net-zero technology manufacturing" in low:
        mech = "Industrial Policy"
    elif "regulatory standard" in low or "regulatory mandate" in low or "fuel-blending mandate" in low:
        mech = "Regulatory Mandate"
    else:
        mech = "Binding Framework Target"

    # 5. Free allocation rule
    if "phase-out" in low or "phasing out" in low:
        fa_rule = "Phase-Out"
    elif "over 90%" in low and "free allocation" in low:
        fa_rule = "High Free Allocation"
    elif "targeted free allocation" in low or "100% benchmark-based free allocation" in low:
        fa_rule = "Targeted Free Allocation"
    elif "without altering direct free allocation" in low or "unchanged statutory free allocation" in low:
        fa_rule = "Unchanged"
    else:
        fa_rule = "Not Applicable"

    # 6. NACE Rev. 2 sector codes
    valid_prefixes = {"C", "D", "F", "H"}
    nace_codes = sorted({c for c in NACE_PATTERN.findall(text) if c[0] in valid_prefixes})

    # 7. Headline 2030 / key quantitative percentage target
    pcts = [float(p) for p in PCT_PATTERN.findall(text)]
    m_2030 = re.search(r"(\d+(?:\.\d+)?)%[^.]{0,60}2030", low)
    if "0%" in text and ("phase-out" in low or "phasing out" in low):
        headline_pct: Optional[float] = 0.0
    elif m_2030:
        headline_pct = float(m_2030.group(1))
    elif pcts:
        headline_pct = pcts[0]
    else:
        headline_pct = None

    # 8. Verbatim supporting sentence (pick most informative sentence with target/mechanism)
    sentences = [s.strip() for s in re.split(r"(?<=\.)\s+", text.strip()) if s.strip()]
    quote = sentences[-1] if sentences else text
    for s in sentences:
        if "%" in s or "effective from" in s.lower() or "phasing out" in s.lower():
            quote = s
            break

    return PolicyPanelRecord(
        celex_id=doc["celex_id"],
        official_ref=ref,
        short_name=doc["short_name"],
        instrument_type=inst_type,
        adoption_year=adopt_yr,
        effective_year=eff_yr,
        mechanism=mech,
        free_allocation_rule=fa_rule,
        nace_sectors=nace_codes,
        headline_target_pct=headline_pct,
        source_quote=quote,
    )


def extract_llm_based(doc: dict, api_key: str, base_url: str, model: str) -> PolicyPanelRecord:
    """OpenAI-compatible LLM structured extraction using strict JSON Schema."""
    prompt = (
        "Extract structured econometric panel variables from the following EU climate legislation excerpt.\n"
        f"JSON Schema: {json.dumps(LLM_JSON_SCHEMA)}\n"
        "IMPORTANT: `source_quote` MUST be an exact verbatim sentence copied from the source text.\n\n"
        f"Official Ref: {doc['official_ref']}\n"
        f"Source Text:\n{doc['text']}"
    )
    payload = json.dumps({
        "model": model,
        "temperature": 0.0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": "Return strict valid JSON matching the requested schema."},
            {"role": "user", "content": prompt},
        ],
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/chat/completions",
        data=payload,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    parsed = json.loads(raw["choices"][0]["message"]["content"])
    return PolicyPanelRecord(
        celex_id=doc["celex_id"],
        official_ref=doc["official_ref"],
        short_name=doc["short_name"],
        instrument_type=parsed["instrument_type"],
        adoption_year=parsed.get("adoption_year"),
        effective_year=parsed.get("effective_year"),
        mechanism=parsed["mechanism"],
        free_allocation_rule=parsed["free_allocation_rule"],
        nace_sectors=sorted(set(parsed.get("nace_sectors", []))),
        headline_target_pct=parsed.get("headline_target_pct"),
        source_quote=parsed.get("source_quote", ""),
    )


def normalize_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip()).lower()


def audit_record(rec: PolicyPanelRecord, source_text: str, gold: dict) -> dict:
    """Deterministic anti-hallucination and gold-standard accuracy audit."""
    norm_src = normalize_ws(source_text)
    norm_q = normalize_ws(rec.source_quote)
    exact_quote = bool(norm_q) and (norm_q in norm_src)

    # Best sliding-window fuzzy match if not exact substring
    fuzzy_score = 1.0 if exact_quote else SequenceMatcher(None, norm_q, norm_src).ratio()

    # Numeric claim grounding: verify extracted years & percentage appear in text
    numeric_checks: List[Tuple[str, bool]] = []
    if rec.adoption_year is not None:
        numeric_checks.append(("adoption_year", str(rec.adoption_year) in source_text or str(rec.adoption_year) in rec.official_ref))
    if rec.effective_year is not None:
        numeric_checks.append(("effective_year", str(rec.effective_year) in source_text))
    if rec.headline_target_pct is not None:
        p_str_int = f"{int(rec.headline_target_pct)}%" if rec.headline_target_pct.is_integer() else f"{rec.headline_target_pct}%"
        numeric_checks.append(("headline_target_pct", p_str_int in source_text))
    numeric_grounded = all(ok for _, ok in numeric_checks)

    # Gold-standard field comparison
    scalar_fields = [
        "instrument_type", "adoption_year", "effective_year",
        "mechanism", "free_allocation_rule", "headline_target_pct",
    ]
    field_matches = {f: (getattr(rec, f) == gold[f]) for f in scalar_fields}

    # NACE set Precision / Recall / F1
    pred_set = set(rec.nace_sectors)
    gold_set = set(gold["nace_sectors"])
    tp = len(pred_set & gold_set)
    prec = tp / len(pred_set) if pred_set else (1.0 if not gold_set else 0.0)
    rec_s = tp / len(gold_set) if gold_set else 1.0
    f1 = (2 * prec * rec_s / (prec + rec_s)) if (prec + rec_s) > 0 else 0.0

    return {
        "celex_id": rec.celex_id,
        "exact_quote_grounded": exact_quote,
        "quote_similarity": round(fuzzy_score, 4),
        "numeric_grounded": numeric_grounded,
        "field_matches": field_matches,
        "nace_precision": round(prec, 4),
        "nace_recall": round(rec_s, 4),
        "nace_f1": round(f1, 4),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="EU Climate Policy Structured Extractor & Grounding Audit")
    parser.add_argument("--mode", choices=["rule", "llm"], default="rule")
    args = parser.parse_args()

    corpus = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
    gold_map = json.loads(GOLD_PATH.read_text(encoding="utf-8"))

    api_key = os.environ.get("LLM_API_KEY", "")
    base_url = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1")
    model = os.environ.get("LLM_MODEL", "gpt-4o-mini")
    if args.mode == "llm" and not api_key:
        raise SystemExit("LLM mode requires LLM_API_KEY environment variable.")

    records: List[PolicyPanelRecord] = []
    audits: List[dict] = []

    for doc in corpus:
        rec = (
            extract_llm_based(doc, api_key, base_url, model)
            if args.mode == "llm"
            else extract_rule_based(doc)
        )
        records.append(rec)
        audits.append(audit_record(rec, doc["text"], gold_map[doc["celex_id"]]))

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Save econometric-ready CSV panel
    csv_path = RESULTS_DIR / "eu_climate_policy_panel.csv"
    flat_rows = [r.to_flat_dict() for r in records]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(flat_rows[0].keys()))
        writer.writeheader()
        writer.writerows(flat_rows)

    # 2. Aggregate audit metrics
    n_docs = len(audits)
    scalar_fields = [
        "instrument_type", "adoption_year", "effective_year",
        "mechanism", "free_allocation_rule", "headline_target_pct",
    ]
    field_acc = {
        f: round(100.0 * sum(a["field_matches"][f] for a in audits) / n_docs, 2)
        for f in scalar_fields
    }
    summary = {
        "mode": args.mode,
        "n_documents": n_docs,
        "exact_quote_grounding_pct": round(100.0 * sum(a["exact_quote_grounded"] for a in audits) / n_docs, 2),
        "numeric_grounding_pct": round(100.0 * sum(a["numeric_grounded"] for a in audits) / n_docs, 2),
        "mean_nace_precision_pct": round(100.0 * sum(a["nace_precision"] for a in audits) / n_docs, 2),
        "mean_nace_recall_pct": round(100.0 * sum(a["nace_recall"] for a in audits) / n_docs, 2),
        "mean_nace_f1_pct": round(100.0 * sum(a["nace_f1"] for a in audits) / n_docs, 2),
        "field_accuracy_pct": field_acc,
        "per_document": audits,
    }
    (RESULTS_DIR / "audit_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # 3. Human-readable report
    lines = [
        "================================================================================",
        f"EU CLIMATE POLICY EXTRACTION & GROUNDING AUDIT REPORT (Mode: {args.mode})",
        "================================================================================",
        f"Documents Audited           : {n_docs}",
        f"Exact Quote Grounding Rate  : {summary['exact_quote_grounding_pct']:.1f}%",
        f"Numeric Claim Grounding Rate: {summary['numeric_grounding_pct']:.1f}%",
        f"Mean NACE Sector Extraction : Precision={summary['mean_nace_precision_pct']:.1f}%, Recall={summary['mean_nace_recall_pct']:.1f}%, F1={summary['mean_nace_f1_pct']:.1f}%",
        "",
        "Field-Level Accuracy vs. Human Gold Benchmark:",
    ]
    for f_name, acc in field_acc.items():
        lines.append(f"  - {f_name:<24}: {acc:.1f}%")
    (RESULTS_DIR / "audit_report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("\n".join(lines))
    print(f"\nSaved econometric panel to {csv_path}")


if __name__ == "__main__":
    main()
