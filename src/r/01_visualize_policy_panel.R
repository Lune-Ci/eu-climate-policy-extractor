# ==============================================================================
# 01_visualize_policy_panel.R
# Visualize the Extracted EU Climate Policy Panel & Anti-Hallucination Audit
# ==============================================================================

suppressPackageStartupMessages({
  library(dplyr)
  library(tidyr)
  library(jsonlite)
  library(ggplot2)
  library(cowplot)
})

args <- commandArgs(trailingOnly = FALSE)
script_path <- sub("--file=", "", args[grep("--file=", args)])
root_dir <- if (length(script_path) > 0) {
  normalizePath(file.path(dirname(script_path), "../.."))
} else {
  normalizePath(".")
}

panel_path <- file.path(root_dir, "results", "eu_climate_policy_panel.csv")
audit_path <- file.path(root_dir, "results", "audit_summary.json")
fig_dir    <- file.path(root_dir, "figures")
dir.create(fig_dir, showWarnings = FALSE, recursive = TRUE)

panel <- read.csv(panel_path, stringsAsFactors = FALSE)
audit <- fromJSON(audit_path)

# ------------------------------------------------------------------------------
# Figure 1: EU Climate Policy NACE Sector Coverage Matrix (2003–2024)
# ------------------------------------------------------------------------------
sector_labels <- c(
  "D35" = "D35: Power",
  "C17" = "C17: Paper",
  "C19" = "C19: Refineries",
  "C20" = "C20: Chemicals",
  "C23" = "C23: Cement",
  "C24" = "C24: Steel/Metals",
  "C27" = "C27: Elec. Equip.",
  "C28" = "C28: Machinery",
  "F41" = "F41: Buildings",
  "H49" = "H49: Road Transp.",
  "H50" = "H50: Maritime",
  "H51" = "H51: Aviation"
)

panel_long <- panel %>%
  mutate(Policy_Label = paste0(short_name, " (", effective_year, ")")) %>%
  separate_rows(nace_sectors, sep = ";") %>%
  filter(nace_sectors != "") %>%
  mutate(
    Sector = factor(sector_labels[nace_sectors], levels = unname(sector_labels)),
    Policy_Label = factor(Policy_Label, levels = rev(unique(Policy_Label)))
  )

p_mat <- ggplot(panel_long, aes(x = Sector, y = Policy_Label, fill = free_allocation_rule)) +
  geom_tile(color = "white", linewidth = 0.9) +
  scale_fill_manual(values = c(
    "High Free Allocation"     = "#7FB3D5",
    "Targeted Free Allocation" = "#2E86C1",
    "Phase-Out"                = "#A93226",
    "Unchanged"                = "#5D6D7E",
    "Not Applicable"           = "#1E8449"
  )) +
  labs(
    title = "Structured EU Climate Policy Coverage Across NACE Rev. 2 Sectors (2003–2026)",
    subtitle = "Automatically extracted from 14 EUR-Lex acts and mapped to NACE-2 exposure & free-allocation regimes",
    x = "Covered NACE Rev. 2 Economic Sector",
    y = "EU Legislative Instrument (Effective Year)",
    fill = "Free Allocation Regime"
  ) +
  theme_minimal(base_size = 10.5) +
  theme(
    plot.title = element_text(face = "bold", color = "#142E58", size = 12.2),
    plot.subtitle = element_text(color = "#4A5568", size = 9.2),
    axis.text.x = element_text(angle = 30, hjust = 1),
    legend.position = "bottom",
    panel.grid = element_blank()
  ) +
  guides(fill = guide_legend(nrow = 2))

ggsave(file.path(fig_dir, "01_eu_policy_architecture_matrix.png"), p_mat, width = 11.2, height = 6.2, dpi = 300, bg = "white")

# ------------------------------------------------------------------------------
# Figure 2: Anti-Hallucination & Gold-Benchmark Extraction Audit Dashboard
# ------------------------------------------------------------------------------
fa <- audit$field_accuracy_pct
metric_df <- data.frame(
  Metric = c(
    "Exact Quote Grounding",
    "Numeric Claim Grounding",
    "NACE Sector F1",
    "Instrument Type Acc.",
    "Adoption Year Acc.",
    "Effective Year Acc.",
    "Mechanism Acc.",
    "Free Allocation Rule Acc.",
    "Headline Target % Acc."
  ),
  Category = c(
    "Anti-Hallucination Audit", "Anti-Hallucination Audit", "Set Extraction",
    rep("Gold-Standard Field Accuracy", 6)
  ),
  Score = c(
    audit$exact_quote_grounding_pct,
    audit$numeric_grounding_pct,
    audit$mean_nace_f1_pct,
    fa$instrument_type,
    fa$adoption_year,
    fa$effective_year,
    fa$mechanism,
    fa$free_allocation_rule,
    fa$headline_target_pct
  ),
  stringsAsFactors = FALSE
)
metric_df$Metric <- factor(metric_df$Metric, levels = rev(metric_df$Metric))

p_aud <- ggplot(metric_df, aes(x = Score, y = Metric, fill = Category)) +
  geom_col(width = 0.65) +
  geom_text(aes(label = sprintf("%.1f%%", Score)), hjust = -0.15, fontface = "bold", size = 3.6, color = "#142E58") +
  scale_fill_manual(values = c(
    "Anti-Hallucination Audit"     = "#1E8449",
    "Set Extraction"               = "#2E86C1",
    "Gold-Standard Field Accuracy" = "#142E58"
  )) +
  xlim(0, 114) +
  labs(
    title = "Extraction Audit: Grounding Verification & Gold-Benchmark Accuracy",
    subtitle = sprintf("Evaluated across %d EUR-Lex climate acts (Mode: %s | Deterministic Grounding Verification)",
                       audit$n_documents, audit$mode),
    x = "Verified Score (%)",
    y = NULL,
    fill = NULL
  ) +
  theme_minimal(base_size = 11) +
  theme(
    plot.title = element_text(face = "bold", color = "#142E58"),
    legend.position = "bottom",
    panel.grid.minor = element_blank()
  )

ggsave(file.path(fig_dir, "02_extraction_grounding_audit.png"), p_aud, width = 9.5, height = 5.4, dpi = 300, bg = "white")
cat("SUCCESS: Generated EU climate policy panel & grounding audit figures!\n")
