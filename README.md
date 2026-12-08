# EU Climate Policy Structured Extractor & Anti-Hallucination Grounding Audit

[![Python](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org/)
[![R](https://img.shields.io/badge/R-4.2%2B-276DC3.svg)](https://www.r-project.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**Author:** Qian LUO  
**Affiliation:** M.Sc. in Public Policy and Environmental Economics, Université de Montpellier  

---

## 1. Motivation

Empirical climate-policy economics increasingly relies on converting unstructured legislative texts (EUR-Lex directives, state-aid decisions, national climate laws) into structured econometric panel datasets mapped to **NACE Rev. 2** industrial sectors. While Large Language Models (LLMs) dramatically reduce manual coding costs, unverified extraction risks silent numeric or legal hallucinations.

This repository implements a **lightweight, zero-dependency Python extraction and deterministic grounding-audit pipeline** demonstrated on **14 core EUR-Lex climate and energy acts (2003–2024)** spanning the EU ETS, Market Stability Reserve, Carbon Leakage List, Fit for 55, CBAM, Social Climate Fund, RED III, Energy Efficiency Directive, ReFuelEU Aviation, and Net-Zero Industry Act.

---

## 2. Architecture & Audit Design

1. **Econometric Schema (`src/python/schema.py`)**: Defines a strict typed `PolicyPanelRecord` and JSON Schema (`celex_id`, `instrument_type`, `adoption_year`, `effective_year`, `mechanism`, `free_allocation_rule`, `nace_sectors`, `headline_target_pct`, and verbatim `source_quote`).
2. **Dual-Mode Extraction (`src/python/extract_and_audit.py`)**:
   - `--mode rule`: Deterministic zero-API baseline for out-of-the-box reproducibility;
   - `--mode llm`: OpenAI-compatible structured JSON extraction (`temperature = 0`) using the exact same schema and downstream audit.
3. **Deterministic Anti-Hallucination Audit**: Every extracted record is automatically audited against its raw source text and human-curated gold benchmark (`data/gold_benchmark.json`):
   - **Exact Quote Grounding**: Verifies `source_quote` appears verbatim in the source document;
   - **Numeric Claim Grounding**: Verifies every extracted year and percentage figure is present verbatim in the source text;
   - **Gold-Benchmark Accuracy & NACE Set F1**: Measures field-level exact match and multi-label NACE sector Precision / Recall / F1.

---

## 3. Verified Benchmark Results (14 EUR-Lex Climate Acts, Deterministic Baseline)

| Audit Dimension | Verified Score | Notes |
| :--- | :---: | :--- |
| **Exact Quote Grounding** | **100.0%** | Every extracted quote verified verbatim in source text |
| **Numeric Claim Grounding** | **100.0%** | Zero fabricated years or percentage targets |
| **NACE Rev. 2 Sector Extraction (F1)** | **100.0%** | Precision = 100.0%, Recall = 100.0% |
| **Instrument Type / Years / Free Allocation** | **100.0%** | Exact match across all 14 acts |
| **Mechanism Classification** | **92.9%** | Baseline misses nuanced multi-instrument framing (where LLM mode adds lift) |
| **Headline Target % Extraction** | **85.7%** | Baseline regex struggles when multiple percentages appear in one sentence |

<p align="center">
  <img src="figures/01_eu_policy_architecture_matrix.png" width="54%" alt="Structured EU Climate Policy Coverage Across NACE Rev. 2 Sectors" />
  <img src="figures/02_extraction_grounding_audit.png" width="44%" alt="Anti-Hallucination Grounding & Gold-Benchmark Audit" />
</p>

---

## 4. Quick Start

```bash
# 1. Run deterministic extraction + anti-hallucination audit -> results/eu_climate_policy_panel.csv
python3 src/python/extract_and_audit.py --mode rule

# 2. Optional: Run structured LLM extraction under the exact same grounding audit
# export LLM_API_KEY="your_key"
# python3 src/python/extract_and_audit.py --mode llm

# 3. Generate NACE coverage matrix & audit dashboard figures
Rscript src/r/01_visualize_policy_panel.R
```

---

## 5. Companion Repositories
- Causal Econometrics & DML: [eu-ets-phase4-productivity](https://github.com/Lune-Ci/eu-ets-phase4-productivity)
- Unsupervised Industrial Typology: [eu-industrial-transition-typology](https://github.com/Lune-Ci/eu-industrial-transition-typology)
