# Makefile for metadata leakage research pipeline
# Usage: make all

PYTHON = python3
ANALYSIS = analysis
PAPER = paper

.PHONY: all data analysis figures paper clean

all: data analysis figures paper
	@echo ""
	@echo "==================================================="
	@echo "  Full pipeline complete."
	@echo "  Paper: paper/metadata_paper.pdf"
	@echo "==================================================="

data:
	@echo "[1/4] Generating synthetic datasets..."
	cd $(ANALYSIS) && $(PYTHON) generate_synthetic_data.py

analysis: data
	@echo "[2/4] Running statistical analysis..."
	cd $(ANALYSIS) && $(PYTHON) statistical_analysis.py

figures: analysis
	@echo "[3/4] Generating figures..."
	cd $(ANALYSIS) && $(PYTHON) generate_figures.py

paper: figures
	@echo "[4/4] Compiling LaTeX paper (3 passes)..."
	cd $(PAPER) && pdflatex -interaction=nonstopmode metadata_paper.tex > /dev/null
	cd $(PAPER) && pdflatex -interaction=nonstopmode metadata_paper.tex > /dev/null
	cd $(PAPER) && pdflatex -interaction=nonstopmode metadata_paper.tex 2>&1 | grep "Output written"

clean:
	@echo "Cleaning generated files..."
	rm -f data/processed/*.csv data/results/*.json
	rm -f figures/*.pdf figures/*.png
	rm -f paper/*.aux paper/*.log paper/*.toc paper/*.out paper/*.pdf
