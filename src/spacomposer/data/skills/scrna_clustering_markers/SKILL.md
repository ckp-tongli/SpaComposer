---
name: scrna_clustering_markers
description: Run PCA, construct a neighbor graph, compute UMAP, compare Leiden resolutions, rank cluster markers, and prepare evidence-constrained cell-group interpretations with Scanpy. Use this skill only after QC, normalization, and HVG selection have been completed. Do not use exploratory cluster markers as sample-level differential-expression evidence.
when_to_use: Use for dimensionality reduction, graph clustering, marker ranking, and cluster visualization on a preprocessed AnnData.
requires_toolsets: [scanpy_basic]
---

# Scanpy Clustering and Marker Analysis

## Objective

Create a reproducible expression-neighbor graph, compare a small set of Leiden resolutions, rank candidate markers, and report conservative cluster interpretations. Keep clustering evidence separate from cell-type truth and sample-level differential expression.

## Required Input State

Before running this skill, verify:

- `adata.X` is normalized and log1p transformed;
- raw counts are preserved separately if they are needed later;
- `adata.var['highly_variable']` exists, unless the user explicitly requests all-gene PCA;
- batch correction has either been judged unnecessary or completed with a named representation/graph;
- there are at least three observations and at least three selected features.

## Outputs

| Stage | Tool | Persistent result | Return handling |
|---|---|---|---|
| PCA | `scanpy_run_pca` | `obsm['X_pca']`, PCA loadings/metadata | Assign back to `adata` |
| Neighbor graph | `scanpy_build_neighbors` | `uns[neighbors_key]` and graph matrices | Assign back to `adata` |
| UMAP | `scanpy_run_umap` | `obsm['X_umap']` | Assign back to `adata` |
| Leiden | `scanpy_run_leiden` | categorical `obs[key_added]` | Assign back to `adata` |
| Marker ranking | `scanpy_rank_markers` | full result in `uns[key_added]` | Capture returned `DataFrame` separately |
| Plot | `scanpy_plot_embedding` | no state mutation | Capture `Figure` separately |

## Decision Tree

### Choose the representation

- Use `X_pca` for a standard non-integrated workflow.
- Use a named integrated representation only when its producing method and biological validation are documented.
- Use a named BBKNN graph by passing its `neighbors_key`; do not rebuild a default graph and accidentally ignore integration.

### Choose graph parameters

- Start with 15 neighbors and up to 40 PCs for a typical exploratory analysis.
- Compare a smaller neighborhood when resolving local states and a larger neighborhood when expecting broad continua.
- Cap `n_pcs` at the dimensions actually present in the representation.
- Keep `random_state=0` unless the benchmark specifies another seed.

### Choose Leiden resolutions

Run a small, predeclared grid such as `0.5`, `1.0`, and `1.5`, using distinct `key_added` values. Prefer a resolution that:

1. avoids tiny unsupported clusters;
2. is reasonably stable across adjacent resolutions;
3. preserves known biology across batches;
4. yields coherent multi-gene marker sets.

Do not select a resolution solely because its UMAP looks visually separated.

### Choose a marker test

- Use `method='wilcoxon'` as the default exploratory ranking on log-normalized expression.
- Use `reference='rest'` for one-vs-rest candidate markers.
- Use a named reference only for a scientifically declared pairwise contrast.
- Treat returned p-values as cell-level exploratory evidence, not replicate-aware differential expression.

## Canonical Workflow

```python
state = scanpy_describe_adata(adata)
print({
    'shape': [state['n_obs'], state['n_vars']],
    'has_hvg': 'highly_variable' in adata.var,
    'n_hvg': int(adata.var['highly_variable'].sum()) if 'highly_variable' in adata.var else None,
})

adata = scanpy_run_pca(
    adata,
    n_comps=50,
    use_highly_variable=True,
    random_state=0,
)
adata = scanpy_build_neighbors(
    adata,
    n_neighbors=15,
    n_pcs=40,
    use_rep='X_pca',
    key_added='',
    random_state=0,
)
adata = scanpy_run_umap(
    adata,
    neighbors_key='neighbors',
    min_dist=0.5,
    spread=1.0,
    random_state=0,
)

for resolution, key in [(0.5, 'leiden_r05'), (1.0, 'leiden_r10'), (1.5, 'leiden_r15')]:
    adata = scanpy_run_leiden(
        adata,
        resolution=resolution,
        key_added=key,
        neighbors_key='neighbors',
        random_state=0,
        n_iterations=2,
    )

cluster_sizes = {
    key: adata.obs[key].value_counts().to_dict()
    for key in ['leiden_r05', 'leiden_r10', 'leiden_r15']
}
print(cluster_sizes)
```

After choosing one resolution, rank markers without overwriting `adata`:

```python
marker_df = scanpy_rank_markers(
    adata,
    groupby='leiden_r10',
    method='wilcoxon',
    n_genes=25,
    reference='rest',
    key_added='rank_leiden_r10',
    use_raw=False,
    layer='',
)
print(marker_df.head(20))

embedding_figure = scanpy_plot_embedding(
    adata,
    basis='umap',
    colors=['leiden_r10'],
    point_size=8.0,
)
```

## Result Validation

Check every item before interpreting clusters:

1. Confirm `X_pca` and `X_umap` have `n_obs` rows.
2. Confirm the requested neighbor key exists in `adata.uns`.
3. Report cluster counts and the smallest cluster size for every tested resolution.
4. Flag clusters containing too few observations for stable marker inference.
5. Inspect whether each cluster is dominated by one technical batch or sample.
6. Require multiple coherent positive markers and check contradictory markers before assigning a biological label.
7. Compare adjacent resolutions; treat unstable splits as tentative states or a continuum.

## Few-Shot Example 1: Select a Resolution and Report Markers

**User request**

> Cluster the processed PBMC object, compare resolutions, and identify candidate markers.

**Agent actions**

Run the canonical workflow, then summarize the real outputs:

```python
resolution_summary = {
    key: {
        'n_clusters': int(adata.obs[key].nunique()),
        'smallest_cluster': int(adata.obs[key].value_counts().min()),
        'largest_cluster': int(adata.obs[key].value_counts().max()),
    }
    for key in ['leiden_r05', 'leiden_r10', 'leiden_r15']
}
print(resolution_summary)

top_markers = (
    marker_df.sort_values(['group', 'scores'], ascending=[True, False])
    .groupby('group', observed=True)
    .head(5)[['group', 'names', 'scores', 'logfoldchanges', 'pvals_adj']]
)
print(top_markers)
```

**Illustrative result shape; replace all values with observations**

```text
leiden_r05: 7 clusters, smallest=180
leiden_r10: 10 clusters, smallest=95
leiden_r15: 14 clusters, smallest=18
cluster 0 candidate markers: LTB, IL7R, MALAT1, CCR7, LST1
```

**Correct interpretation**

> Resolution 1.0 produced 10 clusters without the very small partitions introduced at 1.5, so I used `leiden_r10` for exploratory marker ranking. Cluster 0 shows several T-cell-associated candidates, but the label remains provisional until positive and exclusion markers are checked across samples. The Wilcoxon results are cluster markers, not sample-level differential expression.

**Incorrect interpretation**

> Cluster 0 is definitively a CD4 T cell because IL7R is significant.

The incorrect answer relies on one gene and treats exploratory cell-level significance as definitive identity.

## Few-Shot Example 2: Use a Named BBKNN Graph

**User request**

> Cluster the BBKNN-integrated object.

**Agent actions**

```python
state = scanpy_describe_adata(adata)
print({'uns': state['uns'], 'obsp': state['obsp']})

adata = scanpy_run_umap(
    adata,
    neighbors_key='bbknn',
    min_dist=0.5,
    spread=1.0,
    random_state=0,
)
adata = scanpy_run_leiden(
    adata,
    resolution=1.0,
    key_added='leiden_bbknn_r10',
    neighbors_key='bbknn',
    random_state=0,
)
```

Do not call `scanpy_build_neighbors(..., key_added='')` first; that would create a default graph and can cause later steps to ignore the BBKNN graph.

## Common Failure Corrections

- **Missing `highly_variable`**: read `scrna_basic`, select HVGs, or explicitly justify `use_highly_variable=False`.
- **Missing representation**: run PCA or use the exact documented integrated `obsm` key.
- **Missing neighbor key in UMAP/Leiden**: pass the exact key created by graph construction.
- **One cluster only**: inspect graph construction and compare a higher resolution; do not manufacture annotations.
- **Many tiny clusters**: reduce resolution or increase neighborhood scale, then verify marker coherence.
- **Batch-specific clusters**: inspect batch composition and use `integration_annotation` only if the effect is technical and identifiable.

## Final Answer Contract

Report the preprocessing state, representation, PCA dimensions, graph parameters, UMAP seed, all tested Leiden resolutions, cluster-size diagnostics, the selected resolution and reason, top marker evidence with contradictions, batch/sample checks, written keys, figures, artifact paths, and limitations. Never infer quantitative meaning from UMAP distances or orientations.

## Official Documentation

- Scanpy preprocessing and clustering tutorial: https://scanpy.scverse.org/en/stable/tutorials/basics/clustering.html
- PCA: https://scanpy.scverse.org/en/stable/generated/scanpy.pp.pca.html
- Neighbors: https://scanpy.scverse.org/en/stable/api/generated/scanpy.pp.neighbors.html
- Leiden: https://scanpy.scverse.org/en/stable/generated/scanpy.tl.leiden.html
- Marker ranking: https://scanpy.scverse.org/en/stable/generated/scanpy.tl.rank_genes_groups.html
