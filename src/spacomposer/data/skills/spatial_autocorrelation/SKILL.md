---
name: spatial_autocorrelation
description: Compute and interpret Squidpy Moran's I or Geary's C for an explicit bounded list of genes, numeric observation columns, or embedding dimensions on an existing spatial graph. Use this skill for global or local spatial autocorrelation questions. Do not use it for label adjacency, distance-dependent co-occurrence, or unbounded all-gene permutation scans.
when_to_use: Use for feature-level spatial autocorrelation on a validated Squidpy graph.
requires_toolsets: [scanpy_basic, squidpy_spatial]
---

# Squidpy Spatial Autocorrelation

## Objective

Test whether explicitly selected features vary non-randomly over a declared spatial graph, control multiple testing, inspect spatial confounders, and report the statistic with the correct direction.

## Statistic Selection

| Statistic | Use | Direction |
|---|---|---|
| Moran's I | Global similarity between neighboring values | Positive values indicate similar neighboring values; values near the null expectation indicate little global structure; negative values indicate neighboring dissimilarity |
| Geary's C | More locally sensitive squared differences between neighbors | Values below 1 generally indicate positive spatial autocorrelation; values near 1 indicate weak/random structure; values above 1 indicate local dissimilarity |

Do not rank Geary's C with the phrase "larger is more spatially autocorrelated." Always report the actual statistic and direction.

## Input Contract

- Require an existing graph whose scale matches the biological question.
- Provide an explicit `features` list containing 1-500 entries.
- For `attr='X'`, use gene names or integer gene indices and optionally a normalized expression layer.
- For `attr='obs'`, use numeric `obs` column names and keep `layer=''`.
- For `attr='obsm'`, use integer dimension indices and set `layer` to the `obsm` key.
- Record how the feature list was selected before testing. Do not scan all genes by repeatedly bypassing the 500-feature limit without a declared batching and multiple-testing plan.

## Assignment Contract

```python
moran_report = squidpy_spatial_autocorr(
    adata,
    features=['CXCL13', 'MS4A1'],
    mode='moran',
)
```

The full result is stored in `adata.uns['moranI']` or `adata.uns['gearyC']`. The function returns a bounded report. Never assign that report to `adata`.

## Canonical Gene Workflow

```python
schema = squidpy_validate_spatial_schema(
    adata,
    spatial_key='spatial',
)
inventory = squidpy_summarize_spatial_results(adata)
print({'schema': schema, 'inventory': inventory})

if 'spatial_connectivities' not in adata.obsp:
    graph_report = squidpy_build_spatial_graph(
        adata,
        mode='knn',
        spatial_key='spatial',
        n_neighs=8,
        key_added='spatial',
    )
    print(graph_report)

genes_to_test = ['CXCL13', 'MS4A1', 'COL1A1', 'EPCAM']
moran_report = squidpy_spatial_autocorr(
    adata,
    features=genes_to_test,
    mode='moran',
    connectivity_key='spatial_connectivities',
    attr='X',
    layer='',
    n_perms=1000,
    corr_method='fdr_bh',
    seed=0,
    n_jobs=1,
    overwrite=False,
)
print(moran_report)

moran_figure = squidpy_plot_spatial_autocorr(
    adata,
    mode='moran',
    top_n=20,
    pvalue_threshold=0.05,
)
```

## Alternative Feature Sources

### Numeric observation column

```python
qc_spatial_report = squidpy_spatial_autocorr(
    adata,
    features=['total_counts', 'pct_counts_mt'],
    mode='moran',
    connectivity_key='spatial_connectivities',
    attr='obs',
    layer='',
    n_perms=1000,
    corr_method='fdr_bh',
    seed=0,
)
```

Use this to diagnose technical spatial gradients, not to claim biological programs.

### Embedding dimensions

```python
embedding_report = squidpy_spatial_autocorr(
    adata,
    features=[0, 1, 2],
    mode='geary',
    connectivity_key='spatial_connectivities',
    attr='obsm',
    layer='X_pca',
    n_perms=1000,
    seed=0,
)
```

## Interpret the Returned Report

- `mode`: verify Moran versus Geary.
- `n_features_tested`: match the validated feature count.
- `result_columns`: identify the actual statistic and p-value columns.
- `pvalue_column_used`: report the exact simulation/normality and correction column.
- `n_significant_at_0_05`: use only with the stated correction and threshold.
- `top_results`: report feature, score, and p-value; interpret score direction correctly.
- `stored_at`: use this exact key for full-table inspection.

Inspect the full table when more than the bounded top rows are needed:

```python
full_moran = adata.uns['moranI']
print(full_moran)
```

## Validation Checklist

1. Confirm graph shape matches `n_obs` and the graph scale is documented.
2. Confirm all requested features exist and contain finite, non-constant values.
3. Report permutations, seed, correction method, and tested-feature count.
4. Check whether significant genes track total counts, detected genes, mitochondrial fraction, tissue edge, or one library.
5. Plot important features in tissue coordinates using an appropriate existing visualization; do not interpret the ranking plot alone.
6. For multiple sections, calculate or validate results per section; pooled significance is not replication.
7. Compare one nearby graph scale when a biological claim depends on a single neighborhood definition.

## Few-Shot Example 1: Candidate Spatial Genes

**User request**

> Test whether `CXCL13`, `MS4A1`, `COL1A1`, and `EPCAM` are spatially structured.

**Agent actions**

Run the canonical gene workflow and print `moran_report` plus the relevant rows from `adata.uns['moranI']`.

**Illustrative report structure; replace values with actual output**

```text
mode=moran
n_features_tested=4
pvalue_column_used=pval_sim_fdr_bh
n_significant_at_0_05=3
top_results=[
  {feature: CXCL13, score: 0.47, pvalue: 0.004},
  {feature: COL1A1, score: 0.39, pvalue: 0.006},
  {feature: EPCAM, score: 0.31, pvalue: 0.012},
  {feature: MS4A1, score: 0.04, pvalue: 0.42}
]
```

**Expected final-answer style**

> Three of four prespecified genes passed FDR 0.05 using 1,000 permutations on the eight-neighbor spatial graph. `CXCL13` had the strongest positive Moran's I at 0.47. `MS4A1` was not significant. The result supports graph-scale spatial autocorrelation, not a causal spatial mechanism; tissue plots and QC-gradient checks were used to assess artifacts.

## Few-Shot Example 2: Technical Spatial Gradient

**User request**

> Find spatial genes, but total counts are higher at the tissue center.

First test `total_counts` as an `obs` feature. If it has strong spatial autocorrelation, state that expression-based spatial scores may be confounded. Continue only with normalization/QC and an explicit interpretation plan; do not present all significant genes as biological spatial programs.

## Few-Shot Example 3: Geary Direction

**Illustrative result**

```text
feature=A, Geary C=0.28, adjusted p=0.003
feature=B, Geary C=1.12, adjusted p=0.41
```

**Correct interpretation**

> Feature A shows positive local spatial autocorrelation because Geary's C is well below 1 and significant. Feature B does not provide significant evidence of local spatial structure.

**Incorrect interpretation**

> Feature B is more spatial because 1.12 is larger than 0.28.

## Troubleshooting

- **Feature absent**: fix identifiers or feature source; do not silently drop requested genes.
- **Result key exists**: inspect/reuse it or set a new analysis plan; use overwrite only explicitly.
- **More than 500 features**: define a bounded preselection or an external batching/correction plan.
- **`attr='obs'` with a layer**: clear `layer`.
- **`attr='obsm'` with names instead of indices**: pass integer column indices and the `obsm` key in `layer`.
- **No significant features**: report the null result; do not reduce permutations or remove correction to obtain positives.

## Final Answer Contract

Report the graph key and scale, feature source and preselection, tested features, statistic direction, permutations/seed/correction, actual scores and adjusted p-values, significant count, spatial and technical-confounder checks, per-section consistency, sensitivity analysis, stored key, figure, and limitations.

## Official Documentation

- Squidpy stable documentation: https://squidpy.readthedocs.io/en/stable/
- Moran's I example: https://squidpy.readthedocs.io/en/stable/notebooks/examples/graph/compute_moran.html
- Spatial autocorrelation API: https://squidpy.readthedocs.io/en/stable/api/squidpy.gr.spatial_autocorr.html
- Scanpy preprocessing guidance: https://scanpy.scverse.org/en/stable/tutorials/basics/clustering.html
