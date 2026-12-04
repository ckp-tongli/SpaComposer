---
name: spatial_basic
description: Validate spatial AnnData, construct a platform-appropriate Squidpy graph, and analyze label adjacency with neighborhood enrichment, interaction matrices, or cluster-level centrality. Use this skill for direct graph-neighborhood questions involving cell types or spatial domains. Do not use it for ligand-receptor inference, distance-dependent point patterns, or gene-level spatial autocorrelation.
when_to_use: Use for spatial graph construction and label-level adjacency, edge-count, or centrality analysis.
requires_toolsets: [scanpy_basic, squidpy_spatial]
---

# Squidpy Spatial Graph and Neighborhood Analysis

## Objective

Build exactly one graph that matches the acquisition geometry, verify its stored keys, and select one label-level statistic that answers the user's question:

- neighborhood enrichment for permutation-based adjacency evidence;
- interaction matrix for descriptive edge counts or row-normalized edge proportions;
- centrality for cluster-level graph topology.

Never describe spatial adjacency alone as cell-cell communication.

## Inputs and Outputs

| Item | Requirement or result |
|---|---|
| Coordinates | Numeric, finite `adata.obsm[spatial_key]` with `n_obs` rows and 2 or 3 columns |
| Labels | Non-missing `adata.obs[cluster_key]` with at least two groups |
| Libraries | `adata.obs[library_key]` when independent sections share one AnnData |
| Graph report | Bounded `dict`; capture separately |
| Full graph | `adata.obsp[key_added + '_connectivities']`, `adata.obsp[key_added + '_distances']`, parameters in `adata.uns[key_added]` |
| Statistics | Full matrices/tables in `adata.uns`; bounded reports returned to the agent |
| Figures | Matplotlib `Figure`; capture separately |

## Assignment Rules

All Squidpy analysis wrappers use report-return scheme B: the complete result remains in `adata`, while the function returns a bounded dictionary.

```python
schema_report = squidpy_validate_spatial_schema(adata, cluster_key='cell_type')
graph_report = squidpy_build_spatial_graph(adata, mode='knn', n_neighs=8)
nhood_report = squidpy_nhood_enrichment(adata, cluster_key='cell_type')
graph_figure = squidpy_plot_spatial_graph(adata, color_key='cell_type')
```

Never replace `adata` with a report or figure:

```python
adata = squidpy_build_spatial_graph(adata)                  # WRONG
adata = squidpy_nhood_enrichment(adata, 'cell_type')        # WRONG
adata = squidpy_plot_spatial_graph(adata, color_key='type') # WRONG
```

## Graph-Mode Decision Tree

| Geometry and question | Mode | Required choices | Reject when |
|---|---|---|---|
| Regular Visium-like lattice | `grid` | `n_neighs`, `n_rings` | Coordinates are irregular or radius pruning is requested |
| Irregular points with fixed local degree | `knn` | `n_neighs`; optional percentile pruning | A physical-distance cutoff is the scientific definition |
| Irregular points with known physical interaction radius | `radius` | positive `radius`; optional `radius_min` | Coordinate units are unknown |
| Geometry-derived topology | `delaunay` | optional radius/percentile pruning | Large gaps would create anatomically implausible edges without pruning |

Additional rules:

1. Pass `library_key` for independent sections or samples in one object.
2. Use unique `key_added` values when comparing graph definitions.
3. Keep `transform='none'` unless a downstream method explicitly requires spectral or cosine transformed weights.
4. Use `set_diag=False` for ordinary neighborhood analyses unless self-connectivity is explicitly required.

## Statistic Decision Tree

### Use neighborhood enrichment when the question asks:

- Are two labels adjacent more or less often than expected after label permutation?
- Is a label self-enriched in local neighborhoods?

Call `squidpy_nhood_enrichment`. Interpret `top_enriched` and `top_depleted` values as z-scores under the permutation design. Report `n_perms`, seed, group sizes, graph, and library restriction.

### Use interaction matrix when the question asks:

- Which label pairs have the most graph edges?
- What fraction of a source group's edges connect to each target group?

Call `squidpy_interaction_matrix`. These values are descriptive counts or row-normalized values. They have no null model and no significance claim.

### Use centrality when the question asks:

- Which cluster-level node has high degree, closeness, or local clustering in the aggregated spatial graph?

Call `squidpy_centrality_scores`. Centrality depends on the graph and grouping definition; it is not biological dominance.

## Canonical Workflow

```python
schema_report = squidpy_validate_spatial_schema(
    adata,
    spatial_key='spatial',
    cluster_key='cell_type',
    library_key='library_id',
)
print(schema_report)

if not schema_report['valid']:
    raise ValueError(schema_report['errors'])

graph_report = squidpy_build_spatial_graph(
    adata,
    mode='knn',
    spatial_key='spatial',
    library_key='library_id',
    n_neighs=8,
    n_rings=1,
    radius=0.0,
    radius_min=0.0,
    percentile=0.0,
    transform='none',
    set_diag=False,
    key_added='spatial',
    n_jobs=1,
    overwrite=False,
)
print(graph_report)

graph_figure = squidpy_plot_spatial_graph(
    adata,
    spatial_key='spatial',
    connectivity_key='spatial_connectivities',
    color_key='cell_type',
    point_size=8.0,
    edge_width=0.25,
    max_edges=20000,
)
```

Run only the statistic requested by the scientific question:

```python
nhood_report = squidpy_nhood_enrichment(
    adata,
    cluster_key='cell_type',
    connectivity_key='spatial_connectivities',
    library_key='library_id',
    n_perms=1000,
    seed=0,
    n_jobs=1,
    overwrite=False,
)
print(nhood_report)

nhood_figure = squidpy_plot_nhood_enrichment(
    adata,
    cluster_key='cell_type',
    mode='zscore',
    annotate=False,
)

result_inventory = squidpy_summarize_spatial_results(
    adata,
    cluster_key='cell_type',
)
print(result_inventory)
```

## Interpret Schema and Graph Reports

### Schema report

- Require `valid=True` before building a graph.
- Match `coordinate_shape[0]` to `n_obs`.
- Read `groups.cluster` and `groups.library` for missing values and group counts.
- Treat a warning about multiple `uns['spatial']` libraries without `library_key` as a required correction.

### Graph report

- Require `connectivities_shape == [n_obs, n_obs]`.
- Require `nonzero_entries > 0`.
- Use `mean_nonzero_entries_per_observation` as a graph-density diagnostic, not an exact undirected degree claim.
- Read `stored` and pass the exact connectivity key to later tools.
- Plot the graph and inspect long edges, cross-gap edges, isolated regions, and overconnection.

## Few-Shot Example 1: Visium Neighborhood Enrichment

**User request**

> Test whether tumor and immune domains are spatial neighbors in a Visium section.

**Agent actions**

```python
schema = squidpy_validate_spatial_schema(
    adata,
    spatial_key='spatial',
    cluster_key='domain',
)
print(schema)

graph = squidpy_build_spatial_graph(
    adata,
    mode='grid',
    spatial_key='spatial',
    n_neighs=6,
    n_rings=1,
    key_added='spatial',
)
print(graph)

enrichment = squidpy_nhood_enrichment(
    adata,
    cluster_key='domain',
    connectivity_key='spatial_connectivities',
    n_perms=1000,
    seed=0,
)
print(enrichment)
```

**Illustrative report structure; replace all values with actual output**

```text
schema.valid=True
graph.mode=grid
graph.connectivities_shape=[4200, 4200]
graph.mean_nonzero_entries_per_observation=6.8
enrichment.n_perms=1000
enrichment.top_enriched=[{source: tumor, target: macrophage, value: 8.4}]
enrichment.top_depleted=[{source: tumor, target: B_cell, value: -5.1}]
```

**Expected final-answer style**

> A one-ring grid graph was built for 4,200 spots. Under 1,000 within-graph label permutations, tumor-macrophage adjacency had a positive enrichment z-score of 8.4, while tumor-B-cell adjacency was depleted at -5.1. These results support non-random spatial adjacency on this graph; they do not establish ligand-receptor signaling or causal interaction.

## Few-Shot Example 2: Descriptive Interaction Matrix

**User request**

> Which cell-type pairs have the most spatial edges? I do not need a significance test.

**Agent actions**

```python
interaction_report = squidpy_interaction_matrix(
    adata,
    cluster_key='cell_type',
    connectivity_key='spatial_connectivities',
    normalized=False,
    weights=False,
)
print(interaction_report)

interaction_figure = squidpy_plot_interaction_matrix(
    adata,
    cluster_key='cell_type',
    annotate=False,
)
```

**Expected interpretation**

> The reported values are binarized graph-edge counts. Larger groups can contribute more edges, so the ranking is descriptive and must not be described as enrichment or statistical significance.

## Few-Shot Example 3: Multi-Library Safety Failure

**User request**

> Build one graph for an AnnData containing three independent sections.

If `schema_report['inferred_uns_spatial_libraries'] == 3` and no `library_key` was provided, stop and identify the correct `obs` library column. Do not build a graph that can connect independent coordinate systems.

## Result Validation

1. Confirm schema validity and group counts.
2. Confirm graph shape, nonzero entries, stored keys, and visual geometry.
3. Confirm the statistic's stored result key with `squidpy_summarize_spatial_results`.
4. For enrichment, report permutations and both positive and negative z-scores.
5. For interaction counts, report whether values are normalized or weighted.
6. For centrality, report the exact score and graph definition.
7. Check robustness to one nearby graph scale when the main conclusion depends on a single edge definition.

## Troubleshooting

- **Missing or non-finite coordinates**: stop and repair `obsm[spatial_key]`.
- **Multiple libraries without `library_key`**: supply the correct sample/section column.
- **Radius mode without units**: do not invent a radius; use a relative graph or obtain coordinate units.
- **Existing result key**: inspect/reuse it or create a new graph key; overwrite only explicitly.
- **Extreme z-scores in tiny groups**: report group size and treat the result as unstable.
- **Long Delaunay edges across tissue gaps**: add justified radius or percentile pruning.

## Final Answer Contract

Report coordinate and library keys, group counts, graph mode and every active parameter, graph shape/density and geometry checks, selected statistic and reason, its actual top values, permutations/normalization/weights as applicable, result keys, figures, sensitivity checks, and the distinction between adjacency, descriptive edge counts, topology, and communication.

## Official Documentation

- Squidpy stable documentation: https://squidpy.readthedocs.io/en/stable/
- Building spatial neighbors: https://squidpy.readthedocs.io/en/stable/notebooks/examples/graph/compute_spatial_neighbors.html
- Neighborhood enrichment: https://squidpy.readthedocs.io/en/stable/notebooks/examples/graph/compute_nhood_enrichment.html
- Interaction matrix: https://squidpy.readthedocs.io/en/stable/notebooks/examples/graph/compute_interaction_matrix.html
- Centrality scores: https://squidpy.readthedocs.io/en/stable/notebooks/examples/graph/compute_centrality_scores.html
