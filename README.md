# Silent Exposure: Metadata Leakage Research Infrastructure

**Paper:** Silent Exposure: A Comparative Study of Metadata Leakage in Encrypted Messaging Applications and Its Role in Adversarial Persona Reconstruction

**Author:** Jigesh Sheoran, UPES Dehradun, India

---

## Overview

This repository contains the complete research infrastructure for the metadata leakage study, including synthetic data generation, statistical analysis, figure generation, and LaTeX paper compilation.

> **Ethics Disclaimer:** All empirical data in this project is *synthetically generated* based on documented leakage parameters from published literature. No real users were monitored. No live network traffic was captured. Capture scripts are provided for reference and may only be used on devices and networks you own and control.

---

## Repository Structure

```
metadata_research/
├── capture/                   # Network capture scripts (reference implementation)
│   ├── passive_capture.py     # Passive traffic metadata capture (requires sudo + scapy)
│   ├── presence_monitor.py    # Contact-level presence signal monitor
│   └── metadata_extractor.py  # PCAP metadata extractor
├── analysis/                  # Data processing and figure generation
│   ├── generate_synthetic_data.py  # Generates all 5 datasets
│   ├── statistical_analysis.py     # Runs all statistical tests
│   └── generate_figures.py         # Produces all 6 publication figures
├── data/
│   ├── raw/                   # (empty — for live capture output)
│   ├── processed/             # Generated synthetic datasets (CSV)
│   └── results/               # Statistical outputs (JSON)
├── figures/                   # All figures (PDF + PNG)
├── paper/                     # LaTeX source and compiled PDF
│   ├── metadata_paper.tex     # Full paper source
│   └── metadata_paper.pdf     # Compiled output
├── requirements.txt           # Python dependencies
├── Makefile                   # One-command reproduction
└── README.md                  # This file
```

---

## Quick Start: Reproduce All Results

```bash
# Install Python dependencies
pip install -r requirements.txt

# Run the full pipeline
make all
```

This executes in order:
1. Synthetic data generation → `data/processed/*.csv`
2. Statistical analysis → `data/results/stats_presence.json`
3. Figure generation → `figures/fig{1-6}_*.pdf`
4. LaTeX compilation (3 passes) → `paper/metadata_paper.pdf`

---

## Step-by-Step Reproduction

### 1. Install Dependencies

```bash
pip install pandas numpy matplotlib seaborn scipy tabulate
# Optional for live capture (requires admin):
# pip install scapy pyshark dpkt geoip2 python-whois
```

### 2. Generate Synthetic Datasets

```bash
cd analysis/
python3 generate_synthetic_data.py
```

Produces in `data/processed/`:
| File | Description | Rows |
|------|-------------|------|
| `presence_logs.csv` | 30-day presence simulation, 2 platforms | ~842 |
| `response_latency.csv` | 1,000 simulated message interactions | 1,000 |
| `ip_geolocation.csv` | Session IP geolocation data | ~184 |
| `social_graph.csv` | 150-contact social graph | 150 |
| `platform_comparison.csv` | 6-platform metadata field comparison | 58 |

### 3. Run Statistical Analysis

```bash
cd analysis/
python3 statistical_analysis.py
```

Produces `data/results/stats_presence.json` containing:
- Presence pattern statistics (sessions/day, peak hours, KS test)
- Schedule reconstruction MAE at days 1, 7, 14, 30
- Social graph attribute inference results
- Platform MLS rankings
- APB completeness model

### 4. Generate Figures

```bash
cd analysis/
python3 generate_figures.py
```

Produces in `figures/`:
| File | Description |
|------|-------------|
| `fig1_radar_leakage.pdf` | Platform leakage radar chart |
| `fig2_presence_heatmap.pdf` | 24×7 online presence heatmap |
| `fig3_schedule_reconstruction.pdf` | Schedule reconstruction MAE |
| `fig4_latency_violin.pdf` | Response latency violin plot |
| `fig5_apb_completeness.pdf` | APB completeness over time |
| `fig6_platform_mls.pdf` | Platform MLS comparison |

### 5. Compile the Paper

```bash
cd paper/
pdflatex -interaction=nonstopmode metadata_paper.tex
pdflatex -interaction=nonstopmode metadata_paper.tex
pdflatex -interaction=nonstopmode metadata_paper.tex
```

Output: `paper/metadata_paper.pdf` (~18 pages)

---

## Key Results Summary

| Metric | Value |
|--------|-------|
| Schedule reconstruction MAE (wake time, day 14) | 23 min |
| Schedule reconstruction MAE (sleep time, day 14) | 0 min |
| Schedule reconstruction MAE (work start, day 14) | 30 min |
| Schedule reconstruction MAE (work end, day 14) | 7 min |
| Days to 80% APB completeness — WhatsApp | 15 days |
| Days to 80% APB completeness — Cross-platform | 9 days |
| Cross-platform reduction | 40% |
| Highest MLS platform | Messenger (6.89) |
| Lowest MLS platform | Signal (3.75) |
| Social graph attributes inferable from group names | 12 |

---

## Using the Capture Scripts (Authorised Research Only)

> ⚠️ **Only use on devices and networks you own and control.**

```bash
# Passive network capture (requires root/sudo)
sudo python3 capture/passive_capture.py --iface en0 --duration 60 \
    --output data/raw/session.json

# Extract metadata from an existing PCAP
python3 capture/metadata_extractor.py --pcap data/raw/capture.pcap \
    --output data/processed/extracted_metadata.csv

# Presence monitoring (test accounts only)
python3 capture/presence_monitor.py --platform whatsapp \
    --user_identifier test_account_1 --duration 3600 \
    --output data/raw/presence_log.csv
```

---

## Citation

```bibtex
@article{sheoran2026silent,
  title   = {Silent Exposure: A Comparative Study of Metadata Leakage in
             Encrypted Messaging Applications and Its Role in Adversarial
             Persona Reconstruction},
  author  = {Sheoran, Jigesh},
  year    = {2026},
  school  = {UPES Dehradun, India},
  note    = {Preprint}
}
```

---

## License

This research infrastructure is released for academic and educational purposes.
All synthetic data files carry the notice: `SYNTHETIC - FOR RESEARCH PURPOSES ONLY`.
