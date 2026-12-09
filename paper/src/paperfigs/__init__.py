"""Shared code for the paper's results figures (paper/scripts/results_*.py).

    paths   where raw outputs live and where figures are written
    data    loaders that turn raw model outputs (outputs/*) into the tables each figure plots
    stats   paired bootstrap over base scenarios
    style   colors, fonts and the save() helper shared by every figure

Raw outputs come from `bash scripts/unpack_results.sh` at the repository root.
"""
