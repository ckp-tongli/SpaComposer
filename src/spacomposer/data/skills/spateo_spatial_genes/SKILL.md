---
name: spateo_spatial_genes
description: Identify within-slice spatially variable genes with Spateo Wasserstein optimal transport on an explicit bounded gene panel, and visualize the stored diagnostics. Use this skill for single-slice SVG screening. Do not use it for unbounded all-gene scans, pooled multi-slice coordinates, or causal spatial-program claims.
when_to_use: Use when one preprocessed spatial AnnData slice has finite 2D coordinates and the task requires a bounded, prespecified panel of genes to be screened for spatial variation.
requires_toolsets: [spateo_spatiotemporal]
---

# Spateo Spatially Variable Genes

## Objective

Compare each selected gene's spatial mass distribution against a uniform reference via Wasserstein optimal transport, model the expression-positive-rate trend with LOESS, and store z-scores plus adjusted p-values. A high Wasserstein distance indicates deviation from spatial uniformity, not a causal spatial program.

## Input Contract

- Require one preprocessed spatial `AnnData` slice with finite 2D `obsm[spatial_key]` coordinates and known coordinate units.
- Require non-negative expression in the selected `expression_layer` (`'X'` or a layer).
- Require an explicit panel of at least eight genes, typically HVGs or prespecified markers; the tool loops gene-by-OT and is deliberately bounded.
- Use `geodesic` distance only when the tissue geometry supports shortest-path distances; otherwise use `euclidean`.
- Analyze physical slices separately; pooled coordinates confound slice boundaries with spatial variation.

## Assignment Contract

The compute tool stores the full SVG table in `adata.uns[result_key]` and returns a bounded report; the plot tool returns a Figure:

```python
svg_report = spateo_identify_spatially_variable_genes(adata, genes=hvg_genes)  # report
svg_figure = spateo_plot_spatially_variable_genes(adata, result_key='spateo_svg')  # figure
```

Never replace `adata` with a report or figure:

```python
adata = spateo_identify_spatially_variable_genes(adata, genes=hvg_genes)  # WRONG
adata = spateo_plot_spatially_variable_genes(adata)                       # WRONG
```

## Parameter Decisions

| Parameter | Decision rule |
|---|---|
| `genes` | Explicit bounded panel; record how it was selected |
| `expression_layer` | One documented non-negative source |
| `result_key` | Use a slice/parameter-specific key; results are reused unless `overwrite=True` |
| `cell_distance_method` | `geodesic` for connected tissue geometry, `euclidean` otherwise; report the choice |
| `n_neighbors` / `n_neighbors_for_std` | Graph sizes for geodesic distance and LOESS standardization; keep defaults unless scale requires otherwise |
| `min_distance_cutoff` / `max_distance_cutoff` | Distance window for the uniformity comparison in coordinate units; set from tissue dimensions, not blindly |
| `max_ot_iterations` | OT solver budget; non-convergence is a stopping condition, not a reason to interpret |
| `overwrite` | Keep `False` for reproducibility |

## Canonical Workflow

```python
print({
    'shape': adata.shape,
    'coordinate_shape': list(adata.obsm['spatial'].shape),
    'coordinate_range': [adata.obsm['spatial'].min(0).tolist(),
                         adata.obsm['spatial'].max(0).tolist()],
    'n_panel_genes': len(hvg_genes),
})

svg_report = spateo_identify_spatially_variable_genes(
    adata,
    genes=hvg_genes,
    spatial_key='spatial',
    expression_layer='X',
    result_key='spateo_svg',
    cell_distance_method='geodesic',
    n_neighbors=8,
    n_neighbors_for_std=30,
    min_distance_cutoff=500.0,
    max_distance_cutoff=1000.0,
    max_ot_iterations=100000,
    overwrite=False,
)
print(svg_report)

svg_figure = spateo_plot_spatially_variable_genes(
    adata,
    result_key='spateo_svg',
    spatial_key='spatial',
    expression_layer='X',
    top_n=4,
    point_size=8.0,
)
```

## Interpret the Report and Stored Table

- Report the number of tested genes and how many remain after detection filtering.
- Read Wasserstein distance, z-score, and adjusted p-value per gene from `adata.uns[result_key]`; the returned report is only a bounded preview.
- Check positive-expression rates: low-detection genes produce unstable OT comparisons.
- Significance means non-uniform spatial distribution under this distance model; it does not imply a biological pattern type or mechanism.

## Validation Checklist

1. Report the slice identity and coordinate units.
2. Report the gene panel size and its selection rule.
3. Report distance method and the distance-cutoff window relative to tissue size.
4. Inspect detection rates and boundary effects for top genes.
5. Plot top genes in tissue coordinates; do not interpret the ranked table alone.
6. Compare `euclidean` versus `geodesic` when geometry choice could change the ranking.
7. Report a null result rather than widening the panel post hoc.

## Few-Shot Example 1: Bounded SVG Screen

**User request**

> Screen 30 marker genes for spatial variability in this slice.

**Agent actions**

```python
svg_report = spateo_identify_spatially_variable_genes(
    adata, genes=marker_panel, cell_distance_method='geodesic'
)
svg_figure = spateo_plot_spatially_variable_genes(adata, top_n=4)
print(svg_report)
```

**Illustrative output; replace values with actual output**

```text
n_tested=30
top_genes=[{gene: Sox2, wasserstein: 412.5, z: 6.1, padj: 0.002}, ...]
stored_at="adata.uns['spateo_svg']"
```

**Expected final-answer style**

> Thirty prespecified genes were tested with geodesic distances in the 500-1000 coordinate-unit window. The top genes deviated significantly from spatial uniformity at adjusted p < 0.05, with detection-rate and boundary checks reported. This is evidence of non-random spatial distribution, not of a specific spatial program.

## Few-Shot Example 2: All-Genes Request

**User request**

> Test every gene in this 13,000-gene slice.

**Expected response**

> Refuse the unbounded request. Select a prespecified panel (HVGs or hypothesis-driven markers), or define an external batched plan with explicit multiple-testing control; a gene-by-OT loop over the full transcriptome is not an auditable default.

## Few-Shot Example 3: Multi-Slice Confusion

**User request**

> Run SVG on three concatenated slices as one tissue.

**Expected response**

> Analyze each physical slice separately, or align and stack first with `spateo_slice_reconstruction`. Pooled coordinates make slice boundaries masquerade as spatial expression patterns.

## Troubleshooting

- **Fewer than eight genes**: expand the prespecified panel or stop.
- **OT does not converge**: stop interpretation; inspect expression sparsity and distance window.
- **`KeyError` for `uns[result_key]` at plotting**: run the SVG identification first with the same key.
- **Coordinates non-finite**: repair the coordinate array before any distance computation.
- **Result key exists**: reuse the stored table or choose a versioned key.

## Final Answer Contract

Report slice identity, coordinate key and units, expression layer, gene panel and selection rule, distance method and cutoff window, OT settings, tested-gene count, top statistics with adjusted p-values, detection and boundary checks, stored key, figure, sensitivity, and the non-causal interpretation.

## Official Documentation

- Spateo SVG tutorial: https://spateo-release.readthedocs.io/en/latest/tutorials/notebooks/2_svg_identification.html
- Spateo documentation index: https://spateo-release.readthedocs.io/en/latest/index.html
- Spateo repository: https://github.com/aristoteleo/spateo-release
