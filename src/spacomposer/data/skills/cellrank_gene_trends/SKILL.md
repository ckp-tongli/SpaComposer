---
name: cellrank_gene_trends
description: Fit and visualize CellRank 2 GAM gene-expression trends along pseudotime, optionally weighted by fate lineages, produce trajectory-specific heatmaps, and cluster genes by fitted trend shape. Use this skill after a kernel exists and, for lineage weighting, after fate probabilities are computed. Do not use it to interpret smoothed curves as direct measurements or trend clusters as co-regulation.
when_to_use: Use when the user asks for continuous gene dynamics, lineage-weighted trend plots, trend heatmaps, or clustering of genes with similar trajectory patterns.
requires_toolsets: [cellrank_dynamics, scanpy_basic]
---

# Gene Expression Trends

## Objective

Fit generalized additive models of expression against a numeric time key, optionally weighting cells by lineage fate probability, and visualize or cluster the fitted trends. GAM trends are smoothed fitted curves, not measurements at every time point.

## Input Contract

- Require genes present in `adata.var_names`; the tools raise `KeyError` listing up to 20 missing names.
- Require a finite numeric `obs[time_key]`, usually a documented pseudotime.
- Require a normalized or imputed expression source via `data_key` (`'X'` or a layer key).
- For `lineages` weighting, require computed fate probabilities in the estimator-backed AnnData; this skill does not compute them.
- Start with a modest, hypothesis-driven gene set; trends for hundreds of genes are a clustering job, not a plot.

## Assignment Contract

Plot tools return figures; the clustering tool returns a report and stores state:

```python
trend_figure = cellrank_plot_gene_trends(adata, genes, time_key='palantir_pseudotime')  # figure
trend_report = cellrank_cluster_gene_trends(adata, genes, lineage='Beta', time_key='pt')  # report
```

Never assign figures or reports to `adata`:

```python
adata = cellrank_plot_gene_trends(adata, genes, 'pt')    # WRONG: replaces AnnData with a Figure
adata = cellrank_cluster_gene_trends(adata, genes, 'Beta', 'pt')  # WRONG: returns a report
```

The clustering tool stores a compact trend AnnData under `adata.uns[key]`, defaulting to a lineage-specific name.

## Parameter Decisions

| Parameter | Decision rule |
|---|---|
| `genes` | Explicit list; verify membership in `var_names` first |
| `time_key` | One documented numeric ordering; report its method and orientation |
| `lineages` | Use fate lineages only when fate probabilities exist; unweighted trends ignore commitment |
| `data_key` | Use one normalized/imputed source consistently across compared genes |
| `max_iter` | GAM fitting budget; increase only for convergence problems and report the change |
| `same_plot` / `hide_cells` / `cell_color` | Presentation choices; show cells when checking support density |
| heatmap `mode` | `lineages` compares genes across lineages; `genes` compares lineages across genes |
| `cluster_genes` / `show_fate_probabilities` | Heatmap annotations; use fate annotations only with computed probabilities |
| cluster `n_points` | Resolution of each fitted trend; keep `200` unless trends are very long |
| cluster `random_state` / `key` | Fix the seed; use versioned `uns` keys for comparisons |

## Canonical Workflow

```python
missing = sorted(set(genes).difference(map(str, adata.var_names)))
print({'n_genes': len(genes), 'missing': missing, 'time_key': 'palantir_pseudotime'})

trend_figure = cellrank_plot_gene_trends(
    adata,
    genes=['Arx', 'Pdx1'],
    time_key='palantir_pseudotime',
    lineages=['Beta'],
    data_key='X',
    max_iter=2000,
    same_plot=False,
    hide_cells=True,
    cell_color='',
    ncols=2,
)

heatmap_figure = cellrank_plot_gene_trend_heatmap(
    adata,
    genes=['Arx', 'Pdx1'],
    time_key='palantir_pseudotime',
    lineages=['Beta'],
    data_key='X',
    mode='lineages',
    cluster_genes=True,
    show_fate_probabilities=False,
)

trend_report = cellrank_cluster_gene_trends(
    adata,
    genes=hvg_genes,
    lineage='Beta',
    time_key='palantir_pseudotime',
    data_key='X',
    max_iter=2000,
    n_points=200,
    random_state=0,
    recompute=True,
    key='',
)
print(trend_report)
```

## Interpret the Results

- A lineage-weighted curve shows expression dynamics among cells committed to that lineage; it is not the population-average trend.
- Heatmap rows are fitted values on an interpolated grid; interpolation beyond observed time support is not measured biology.
- Trend clusters group genes by fitted shape similarity along one lineage; they do not establish shared regulation.
- Report the stored `uns` key and cluster sizes from the clustering report.

## Validation Checklist

1. Report the time key, its provenance, and the expression source.
2. Confirm all genes exist and fitted values are finite.
3. Inspect whether trends rely on sparse time ranges or extrapolated boundaries.
4. Compare weighted versus unweighted trends when commitment drives the conclusion.
5. Compare trend shape with raw or imputed expression for leading genes.
6. Repeat clustering with a different seed when cluster membership drives the conclusion.

## Few-Shot Example 1: Lineage-Weighted Plot

**User request**

> Show Beta-driver expression trends along pseudotime.

**Agent actions**

```python
trend_figure = cellrank_plot_gene_trends(
    adata, genes=beta_driver_genes, time_key='palantir_pseudotime',
    lineages=['Beta'], data_key='X', hide_cells=True
)
```

**Expected final-answer style**

> GAM trends for the requested genes were fitted along the documented pseudotime, weighted by Beta fate probability. Curves summarize fitted expression dynamics on `X`; boundary regions have sparse support and were not over-interpreted.

## Few-Shot Example 2: Absent Gene

**User request**

> Plot a gene that is not in `var_names`.

**Expected response**

> Stop and report the missing gene name exactly. Do not silently substitute a similarly named marker; check identifier namespace first.

## Few-Shot Example 3: Trend Clustering

**User request**

> Find genes with similar Beta trajectories.

**Agent actions**

```python
trend_report = cellrank_cluster_gene_trends(
    adata, genes=hvg_genes, lineage='Beta', time_key='palantir_pseudotime'
)
print(trend_report)
```

**Expected final-answer style**

> Trends for the HVG panel were clustered along the Beta lineage; cluster memberships and the stored trend matrix key are reported. Clusters describe fitted shape similarity along one lineage, not shared regulation or a co-expression module proof.

## Troubleshooting

- **`KeyError` for missing genes**: fix identifiers; do not drop requested genes silently.
- **Lineages requested without fate probabilities**: compute them in `cellrank_fate_analysis` or drop the weighting.
- **GAM convergence warnings**: increase `max_iter` once and report it; inspect the affected genes.
- **Trend AnnData key exists**: pass `recompute=True` deliberately or choose a new `key`.
- **Curves driven by one dense region**: show cells (`hide_cells=False`) and report support density.

## Final Answer Contract

Report the time key and its provenance, expression source, gene list and missing genes, lineage weighting, GAM settings, trend/heatmap/clustering parameters, stored keys, finite-value checks, support-density caveats, sensitivity checks, and interpretation limits. State that fitted trends and trend clusters are model summaries, not measurements or regulatory proof.

## Official Documentation

- Gene trend visualization tutorial: https://cellrank.readthedocs.io/en/stable/notebooks/tutorials/estimators/800_gene_trends.html
- Gene trends API: https://cellrank.readthedocs.io/en/stable/api/_autosummary/cellrank.pl.gene_trends.html
- Heatmap API: https://cellrank.readthedocs.io/en/stable/api/_autosummary/cellrank.pl.heatmap.html
- Cluster trends API: https://cellrank.readthedocs.io/en/stable/api/_autosummary/cellrank.pl.cluster_trends.html
- CellRank 2 paper (Weiler et al., Nature Methods 2024): https://doi.org/10.1038/s41592-024-02303-9
