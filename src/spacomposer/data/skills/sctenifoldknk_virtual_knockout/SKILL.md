---
name: sctenifoldknk_virtual_knockout
description: Use scTenifoldpy's Python implementation of scTenifoldKnk to model a loss-of-function perturbation in an inferred wild-type network and rank genes by differential regulation.
when_to_use: Use for virtual_gene_knockout when a specified gene and raw unperturbed single-cell counts from an appropriate cell population are available.
requires_toolsets: []
---

# scTenifoldKnk Virtual Knockout with scTenifoldpy

## Objective

Fit a wild-type gene regulatory network and compare it with the model's virtual-knockout network for a specified gene. Return a stable differential-regulation ranking for the selected population.

## Input Contract

- Use raw counts in AnnData (cells by genes) or a pandas DataFrame (genes by cells). With AnnData, pass the raw count layer explicitly, or use `X` if it already contains raw counts. Keep gene and cell identifiers intact.
- Select the relevant unperturbed cell type or state. Preserve cell and sample identifiers so network sensitivity can be checked across resamples or samples.
- Check that the target gene is present and expressed after filtering. Review cell library sizes and gene detection before choosing package QC and network settings.

## Canonical Workflow

1. Use the `scTenifoldpy` package and record the installed version. Import `virtual_knockout` from `scTenifold`.
2. Fit a single-target knockout with `virtual_knockout(adata, ko_genes=[target_gene], layer='counts', random_state=seed)` when raw counts are stored in `adata.layers['counts']`. Omit `layer` for a genes-by-cells DataFrame. The method constructs a wild-type network, removes the target's outgoing edges in the modeled knockout, and compares the two networks.
3. Save the returned pandas DataFrame as the differential-regulation table. Inspect target coverage and rank genes by the reported perturbation distance. Record any fitting diagnostics available in the chosen workflow. Document the feature set and QC decisions.
4. Compare top-gene ranks or sets across seeds and replicate-supported subsets. Base biological interpretation on signals robust to the network fit and feature filtering.

## Reference Code

This follows the Python high-level scTenifoldpy API. Use raw counts and keep
the target gene identifier unchanged.

~~~python
import pandas as pd
import scanpy as sc
from scTenifold import virtual_knockout

adata = sc.read_h5ad("unperturbed_cells.h5ad")
target_gene = "GENE_A"
assert "counts" in adata.layers
assert target_gene in adata.var_names

diff_regulation = virtual_knockout(
    adata,
    ko_genes=[target_gene],
    layer="counts",
    backend="serial",
    n_jobs=1,
    random_state=1,
    qc_kws={"min_lib_size": 30},
    network_kws={"n_nets": 10, "n_samp_cells": 500},
)
assert isinstance(diff_regulation, pd.DataFrame)
if not {"gene", "distance"} <= set(diff_regulation.columns):
    raise ValueError("Unexpected scTenifoldpy differential-regulation schema")
diff_regulation = diff_regulation.sort_values("distance", ascending=False)
diff_regulation.to_csv("GENE_A_virtual_knockout.csv", index=False)
~~~

For a genes-by-cells count DataFrame, pass the DataFrame directly:

~~~python
counts = pd.read_csv("counts_genes_by_cells.csv", index_col=0)
result = virtual_knockout(
    counts,
    ko_genes=["GENE_A"],
    random_state=1,
    qc_kws={"min_lib_size": 30},
)
~~~

Repeat declared seeds and compare top-gene sets. Compute time and parallel
settings separately from biological evidence:

~~~python
runs = [
    virtual_knockout(
        adata, ko_genes=[target_gene], layer="counts", random_state=seed
    )
    for seed in (1, 2, 3)
]
top_sets = [
    set(run.sort_values("distance", ascending=False).head(50)["gene"])
    for run in runs
]
~~~

## Interpret the Outputs

- `distance` quantifies network displacement. `FC` is derived from relative squared network distance. Use expression fold changes only if they come from an independent expression analysis.
- Rank magnitude separately from any version-specific direction score. Direction can reflect sample-wide expression or depth effects. Treat both as model-dependent evidence.
- Differential-regulation ranks provide candidate signals for follow-up. Claims about direct TF binding, post-knockout expression, or observed phenotype require independent data.

## Final Answer Contract

Report the resolved target, cell population, count source, gene universe, QC and network settings, version, seeds, stability results, and full ranking location. Identify the evidence available for external validation.

## Official Documentation

- Python package and single-target example [scTenifoldpy repository](https://github.com/qwerty239qwe/scTenifoldpy#high-level-api)
- Function arguments and output [scTenifoldpy high-level API](https://sctenifoldpy.readthedocs.io/en/latest/api/high-level.html)
