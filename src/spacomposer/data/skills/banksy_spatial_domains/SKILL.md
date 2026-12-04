---
name: banksy_spatial_domains
description: Build reusable BANKSY spatial kernels, cluster a preprocessed spatial AnnData at explicit neighborhood-contribution and Leiden-resolution settings, and validate cell-type or tissue-domain solutions across nearby parameters and seeds. Use this skill for unsupervised spatial clustering that combines expression with neighborhood expression and optional azimuthal gradients. Do not use it for non-spatial clustering, supervised annotation, or claims based only on spatial smoothness.
when_to_use: Use when finite two-dimensional spatial coordinates and preprocessed expression are available and the question requires BANKSY cell typing or tissue-domain segmentation.
requires_toolsets: [banksy_spatial_clustering]
---

# BANKSY Spatial Clustering

## Objective

Construct one spatial-kernel state, run traceable BANKSY/Leiden settings, preserve every result under unique keys, and select a solution supported by expression, spatial organization, stability, and anatomy.

## Input Contract

- Require a QC-filtered `AnnData` with finite, non-negative expression and finite 2D `obsm[spatial_key]` coordinates.
- Preprocess expression for clustering before this workflow; document normalization, transformation, and feature selection.
- Require at least 51 observations because the registered BANKSY wrapper uses 50 expression-space neighbors internally.
- Keep observation and feature order unchanged after graph initialization. Filtering, reordering, or feature changes invalidate `banksy_state`.
- Analyze independent sections separately unless their coordinates and preprocessing define one legitimate spatial system.
- Define whether the target is cell typing or tissue-domain segmentation before choosing lambda values.

## Tool Boundary

Use only the existing `banksy_spatial_clustering` tools:

- `banksy_initialize_graph`
- `banksy_cluster`
- `banksy_plot_clusters`

The wrapper runs one lambda-resolution setting per clustering call. It does not automatically select a best solution or calculate cross-run stability.

## Assignment Contract

Graph initialization returns a reusable state. Clustering returns a report while mutating `adata`; plotting returns a Figure:

```python
banksy_state = banksy_initialize_graph(adata)
cluster_report = banksy_cluster(adata, banksy_state)
banksy_figure = banksy_plot_clusters(adata)
```

Never replace state with a report:

```python
adata = banksy_cluster(
    adata,
    banksy_state,
    lambda_value=0.2,
    resolution=0.5,
)  # WRONG: the return value is a report, not AnnData
```

Do not print `banksy_state`; retain it as an opaque reusable analysis state.

## Parameter Decisions

| Parameter | Decision rule |
|---|---|
| `num_neighbours` | Match local tissue density and expected biological scale; compare a nearby value when conclusions depend on one graph |
| `nbr_weight_decay` | Start with official `scaled_gaussian`; use `reciprocal`, `uniform`, or `ranked` only as declared sensitivity analyses |
| `max_m` | Use `0` for mean-neighborhood expression only; use `1` to add the azimuthal Gabor gradient feature |
| `lambda_value` | Lower values emphasize intrinsic expression; `0.2` is a cell-typing starting point, while `0.8` is a domain-segmentation starting point, not a universal optimum |
| `resolution` | Controls Leiden granularity jointly with lambda; compare adjacent values rather than tuning it alone |
| `n_pcs` | Start near `20` and keep below the data-dependent maximum |
| `partition_seed` | Fix and report; compare seeds for stability-sensitive conclusions |
| `variance_balance` | Keep `False` unless feature-block variance requires an explicit sensitivity analysis |
| output keys | Encode lambda, resolution, and seed so multiple calls cannot collide |

## Canonical Workflow

```python
print({
    'shape': adata.shape,
    'spatial_shape': adata.obsm['spatial'].shape,
    'expression_min': float(adata.X.min()),
})

banksy_state = banksy_initialize_graph(
    adata,
    spatial_key='spatial',
    num_neighbours=15,
    nbr_weight_decay='scaled_gaussian',
    max_m=1,
)

cluster_report = banksy_cluster(
    adata,
    banksy_state,
    lambda_value=0.2,
    resolution=0.5,
    n_pcs=20,
    output_key='banksy_l02_r05_s1234',
    embedding_key='X_banksy_l02_r05_s1234',
    partition_seed=1234,
    variance_balance=False,
    overwrite=False,
)
print(cluster_report)

banksy_figure = banksy_plot_clusters(
    adata,
    cluster_key='banksy_l02_r05_s1234',
    spatial_key='spatial',
    point_size=8.0,
    invert_yaxis=True,
)
```

Run a prespecified bounded parameter grid with unique keys, then calculate stability from the stored categorical labels using an appropriate external comparison such as adjusted Rand index.

## Interpret the Report

- `output_key` identifies the categorical labels in `adata.obs`.
- `embedding_key` identifies the BANKSY PCA representation in `adata.obsm`.
- `n_clusters` and `cluster_counts` reveal granularity and tiny-cluster failures.
- `parameters` records spatial key, neighbor count, decay, `max_m`, lambda, resolution, PCs, seed, and variance balancing.
- A high-lambda solution being smoother does not make it more correct.
- A stable solution can still reflect library size, tissue edges, segmentation artifacts, or dominant cell composition.

## Validation Checklist

1. Confirm coordinates are finite and the spatial scale is biologically meaningful.
2. Confirm the graph state hashes still match observation and feature order.
3. Compare a bounded lambda-resolution grid chosen before inspecting the final labels.
4. Compare at least two seeds for the selected setting.
5. Report cluster sizes and investigate very small isolated clusters.
6. Inspect marker coherence using expression evidence independent of spatial smoothness.
7. Compare labels with anatomy, tissue boundaries, library size, total counts, and segmentation quality.
8. For multiple sections, repeat per section and report reproducibility rather than pooling coordinates.
9. Distinguish a cell-typing objective from a domain-segmentation objective in the final interpretation.

## Few-Shot Example 1: Cell-Typing Baseline

**User request**

> Use BANKSY to identify spatially informed cell clusters.

**Agent actions**

```python
state = banksy_initialize_graph(adata, num_neighbours=15, max_m=1)
report = banksy_cluster(
    adata,
    state,
    lambda_value=0.2,
    resolution=0.5,
    output_key='banksy_celltype_l02_r05',
    embedding_key='X_banksy_celltype_l02_r05',
    partition_seed=1234,
)
figure = banksy_plot_clusters(adata, cluster_key='banksy_celltype_l02_r05')
print(report)
```

**Illustrative output; replace values with actual output**

```text
n_clusters=9
cluster_counts={0: 812, 1: 706, 2: 544, 3: 481, 4: 420}
parameters={num_neighbours: 15, max_m: 1, lambda_value: 0.2,
            resolution: 0.5, partition_seed: 1234}
```

**Expected final-answer style**

> BANKSY produced nine clusters at lambda 0.2 and resolution 0.5 using 15 scaled-Gaussian spatial neighbors and the AGF feature. The selected labels were stable to a nearby resolution and seed and showed coherent markers. Spatial continuity was treated as supporting evidence, not the selection criterion by itself.

## Few-Shot Example 2: Domain Segmentation Sensitivity

**User request**

> Increase spatial smoothing until the tissue domains look clean.

**Expected response**

> Do not optimize only for visual smoothness. Compare a bounded set such as lambda 0.6 and 0.8 with nearby resolutions, retain unique result keys, and select using anatomical landmarks, marker coherence, cluster size, and stability. High lambda can erase real intermixed cell populations.

## Few-Shot Example 3: Stale Graph State

**User request**

> Filter low-quality cells after graph initialization and reuse the state.

**Expected response**

> Reinitialize the BANKSY graph. The state is tied to the exact observation and feature axes; filtering or reordering invalidates it.

## Troubleshooting

- **Fewer than 51 observations**: do not run the registered clustering wrapper.
- **State hash mismatch**: rebuild the graph from the current AnnData.
- **Non-finite coordinates or expression**: repair preprocessing before initialization.
- **Too many tiny clusters**: inspect resolution, lambda, depth, and segmentation; do not merge solely for appearance.
- **Result key exists**: use parameter-specific keys or explicitly authorize overwrite.
- **Seed instability**: report the setting as unstable and avoid definitive domain claims.
- **Markers and spatial shape disagree**: report the conflict and reconsider whether the task is cell typing or domain segmentation.

## Final Answer Contract

Report preprocessing and feature source, section handling, spatial key and units, neighbor count and decay, `max_m`, lambda-resolution-PC grid, seeds, cluster counts, stability metric, selected setting and reason, marker/anatomy/QC validation, stored label/embedding/provenance keys, figure, and limitations. Never equate spatial smoothness with biological correctness.

## Official Documentation

- BANKSY Python repository and workflow: https://github.com/prabhakarlab/Banksy_py
- pybanksy package page: https://pypi.org/project/pybanksy/
- BANKSY paper: https://doi.org/10.1038/s41588-024-01664-3
