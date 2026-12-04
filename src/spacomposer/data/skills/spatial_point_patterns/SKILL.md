---
name: spatial_point_patterns
description: Analyze distance-dependent label co-occurrence or Ripley F, G, and L point-pattern statistics with Squidpy, including distance-scale selection, simulation diagnostics, per-section analysis, and bounded plots. Use this skill for coordinate-based spatial relationships across distances. Do not use it for direct graph adjacency, gene autocorrelation, ligand-receptor inference, or pooled coordinates from independent sections.
when_to_use: Use for label co-occurrence curves and Ripley point-pattern statistics on finite two-dimensional coordinates.
requires_toolsets: [squidpy_spatial]
---

# Squidpy Distance-Dependent Point-Pattern Analysis

## Objective

Choose one coordinate-based statistic, analyze each independent section separately, and report the spatial scale at which a pattern appears. These methods use coordinates directly; they do not require the stored Squidpy neighbor graph.

## Method Selection

| Question | Method | Main output |
|---|---|---|
| How does the relative occurrence of label B around focal label A change with distance? | `squidpy_co_occurrence` | Group-pair co-occurrence curves over distance intervals |
| How far is an arbitrary tissue location from the nearest event of a label? | Ripley `mode='F'` | Empty-space distribution |
| How far is an event from neighboring events of the same label? | Ripley `mode='G'` | Nearest-neighbor event distribution |
| Is a label clustered or dispersed across scales relative to a simulated process? | Ripley `mode='L'` | Variance-stabilized K-derived curve with simulations |

Use direct graph adjacency and permutation z-scores from `spatial_basic` when the question is only about immediate graph neighbors.

## Input Contract

- Require finite two-dimensional coordinates for Ripley analysis.
- Require non-missing labels with at least two groups.
- Know the coordinate unit before reporting micrometers or another physical distance.
- Treat every independent section, sample, or field of view as a separate coordinate system.
- Require enough points per group to estimate distance curves; report sparse groups explicitly.

## Multi-Section Rule

The co-occurrence and Ripley wrappers do not accept `library_key`. Subset and copy each section before analysis:

```python
section = adata[adata.obs['library_id'] == 'section_1'].copy()
schema = squidpy_validate_spatial_schema(
    section,
    spatial_key='spatial',
    cluster_key='cell_type',
)
print(schema)
```

Never run one coordinate-distance statistic on concatenated independent sections. Coordinate origin reuse or arbitrary offsets create meaningless cross-section distances.

## Assignment Contract

Both compute tools mutate `adata.uns` and return bounded dictionaries:

```python
co_report = squidpy_co_occurrence(section, cluster_key='cell_type')
ripley_report = squidpy_ripley(section, cluster_key='cell_type', mode='L')
```

Capture plot figures separately. Never assign reports or figures back to the AnnData state.

## Co-Occurrence Workflow

```python
schema = squidpy_validate_spatial_schema(
    section,
    spatial_key='spatial',
    cluster_key='cell_type',
)
if not schema['valid']:
    raise ValueError(schema['errors'])

print(section.obs['cell_type'].value_counts())

co_report = squidpy_co_occurrence(
    section,
    cluster_key='cell_type',
    spatial_key='spatial',
    interval=50,
    overwrite=False,
)
print(co_report)

co_figure = squidpy_plot_co_occurrence(
    section,
    cluster_key='cell_type',
    focal_groups=['Tumor'],
    figure_width=10.0,
    figure_height=6.0,
    dpi=100,
)
```

Interpret the report fields:

- `occurrence_shape`: verify group-by-group-by-distance structure;
- `n_intervals`: report curve resolution;
- `distance_range`: report with units only when known;
- `top_pairs_at_largest_distance`: a bounded endpoint summary, not a substitute for inspecting the full curve;
- `stored_at`: use the full stored result for scale-specific interpretation.

Inspect the complete result when the question asks for a particular distance:

```python
co_full = section.uns['cell_type_co_occurrence']
print({
    'occ_shape': co_full['occ'].shape,
    'intervals': co_full['interval'],
})
```

## Ripley Workflow

```python
ripley_report = squidpy_ripley(
    section,
    cluster_key='cell_type',
    mode='L',
    spatial_key='spatial',
    metric='euclidean',
    n_neigh=2,
    n_simulations=100,
    n_observations=1000,
    max_dist=0.0,
    n_steps=50,
    seed=0,
    overwrite=False,
)
print(ripley_report)

ripley_figure = squidpy_plot_ripley(
    section,
    cluster_key='cell_type',
    mode='L',
    plot_simulations=True,
    figure_width=10.0,
    figure_height=6.0,
    dpi=100,
)
```

Interpret the report fields:

- `mode`: verify F, G, or L;
- `n_groups`: compare with label counts;
- `n_steps` and `distance_range`: state the evaluated scale;
- `observed_shape` and `simulated_shape`: require non-empty compatible results;
- `minimum_pvalue`: exploratory summary across groups/scales, not sufficient alone for a claim;
- `stored_at`: inspect observed and simulated curves in the full result.

## Parameter Decisions

- Set `interval` or `n_steps` high enough to show scale changes but not so high that the curve is visually noisy.
- Set `max_dist` from tissue dimensions and the scientific range of interest; leave zero only when Squidpy inference is acceptable and report the returned range.
- Increase `n_simulations` for a final Ripley analysis; 100 is an exploratory starting point, not a universal final standard.
- Set `n_observations` to represent the simulated process adequately without exceeding runtime limits.
- Keep `seed` fixed.
- Limit `focal_groups` to one-six explicit labels per plot.

## Validation Checklist

1. Confirm coordinates are finite, two-dimensional, and in one section.
2. Report group counts and flag rare labels.
3. Confirm distance range is meaningful in the coordinate units.
4. Inspect curves across distance, not only the largest-distance or minimum-p-value summary.
5. Treat the largest distances cautiously because fewer valid spatial neighborhoods and boundary effects remain.
6. Repeat each section independently and compare direction and scale across biological replicates.
7. Check whether non-uniform sampling density, tissue holes, segmentation, or field boundaries explain the pattern.

## Few-Shot Example 1: Tumor-Immune Co-Occurrence

**User request**

> At what distance are macrophages enriched around tumor cells in each section?

**Agent actions**

```python
for library_id in adata.obs['library_id'].astype(str).unique():
    section = adata[adata.obs['library_id'].astype(str) == library_id].copy()
    report = squidpy_co_occurrence(
        section,
        cluster_key='cell_type',
        spatial_key='spatial',
        interval=60,
    )
    print(library_id, report)
    figure = squidpy_plot_co_occurrence(
        section,
        cluster_key='cell_type',
        focal_groups=['Tumor'],
    )
```

Then inspect each stored interval and occurrence curve; do not use only `top_pairs_at_largest_distance` to answer "at what distance."

**Illustrative result; replace all values with actual curves**

```text
section_1: tumor-macrophage curve peaks over 35-55 micrometers
section_2: tumor-macrophage curve peaks over 40-60 micrometers
section_3: no clear elevation
```

**Expected final-answer style**

> Tumor-macrophage co-occurrence was highest at approximately 35-60 micrometers in two of three sections; the third section did not reproduce the pattern. The analysis was performed separately per section in known micrometer coordinates. This supports a distance-dependent spatial association, not direct signaling.

## Few-Shot Example 2: Ripley L Clustering

**User request**

> Are B cells spatially clustered, and at what scale?

**Agent actions**

Run Ripley `L` per section, plot simulations, and inspect the B-cell observed curve against the simulated reference across distances.

**Illustrative report structure**

```text
mode=L
n_groups=6
n_steps=50
distance_range=[0.0, 220.0]
observed_shape=[300, 3]
simulated_shape=[30000, 3]
minimum_pvalue=0.01
```

**Correct interpretation**

> The B-cell observed L curve exceeded the simulated reference over the reported middle-distance range in two sections, consistent with clustering at those scales. The minimum p-value alone was not used to locate or validate the range.

**Incorrect interpretation**

> B cells are clustered because the minimum p-value is 0.01.

The incorrect answer ignores which label and distance generated the minimum and ignores multiple comparisons and replication.

## Few-Shot Example 3: Unknown Coordinate Units

**User request**

> Report the interaction distance in micrometers.

If metadata do not establish that spatial coordinates are in micrometers, report only coordinate units and request/locate the scale factor. Never relabel arbitrary coordinate units as micrometers.

## Troubleshooting

- **Ripley rejects coordinates**: require exactly two coordinate dimensions.
- **Focal group missing**: inspect categorical labels and pass an existing label exactly.
- **Result key already exists**: reuse the stored result or analyze a fresh section copy; overwrite only intentionally.
- **Curves become unstable at large distance**: restrict `max_dist` to a defensible range and report boundary limitations.
- **Rare cell type**: report low point count; do not claim a stable curve.
- **Independent sections concatenated**: subset by library before computing distances.

## Final Answer Contract

Report the statistic and reason, section handling, coordinate units, group counts, interval/steps, distance range, simulation count and seed, the actual scale-specific curve result, per-section consistency, density/boundary checks, stored keys, figures, and the distinction between spatial association, direct contact, communication, and causality.

## Official Documentation

- Squidpy stable documentation: https://squidpy.readthedocs.io/en/stable/
- Co-occurrence example: https://squidpy.readthedocs.io/en/stable/notebooks/examples/graph/compute_co_occurrence.html
- Co-occurrence API: https://squidpy.readthedocs.io/en/stable/api/squidpy.gr.co_occurrence.html
- Ripley example: https://squidpy.readthedocs.io/en/stable/notebooks/examples/graph/compute_ripley.html
- Ripley API: https://squidpy.readthedocs.io/en/stable/api/squidpy.gr.ripley.html
