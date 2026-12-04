---
name: spatial_gene_modules
description: Discover spatially autocorrelated genes and group significant genes into local-correlation modules with Hotspot, storing gene statistics, module assignments, bounded local correlations, and per-observation module scores. Use this skill for exploratory discovery of spatial gene programs from a bounded feature set. Do not use it for a few prespecified genes, causal co-regulation claims, or count-based null models without raw integer counts.
when_to_use: Use when finite spatial coordinates and a documented count or continuous-expression source are available and the task requires discovery of spatially informative genes and local co-expression modules.
requires_toolsets: [hotspot_modules]
---

# Hotspot Spatial Gene Modules

## Objective

Build a spatial KNN graph, detect spatially autocorrelated genes, calculate bounded pairwise local correlations among significant genes, derive modules, and validate module scores against anatomy, composition, and technical gradients.

## Input Contract

- Require `AnnData` with finite 2D or 3D `obsm[spatial_key]` coordinates.
- Declare exactly one expression source. The default is `adata.layers['counts']`.
- Require raw non-negative integer counts for `model='danb'` or `model='bernoulli'`.
- Use `normal` or `none` only when the continuous-expression assumptions are appropriate and documented.
- Require at least three observations and at least two genes passing `min_cells`.
- Bound `max_genes` and `max_module_genes`; local correlation is approximately quadratic in the number of selected genes.
- Analyze independent sections separately and compare module reproducibility across biological samples.

## Assignment Contract

The single registered tool mutates `adata.var`, `adata.obsm`, and `adata.uns`, then returns a bounded report:

```python
hotspot_report = hotspot_spatial_modules(
    adata,
    spatial_key='spatial',
    layer='counts',
)
```

Never assign the report to `adata`:

```python
adata = hotspot_spatial_modules(
    adata,
    spatial_key='spatial',
    layer='counts',
)  # WRONG: the return value is a report
```

Full results remain in the exact keys reported by the tool.

## Parameter Decisions

| Parameter | Decision rule |
|---|---|
| `model` | Use `danb` for count overdispersion, `bernoulli` for detection patterns, and `normal`/`none` only for justified continuous inputs |
| `n_neighbors` | Match spatial density and expected pattern scale; larger neighborhoods improve robustness but can erase fine structure |
| `weighted_graph` | Use distance weights only when coordinate scale and sampling density justify them |
| `min_cells` | Remove genes with inadequate detection before autocorrelation testing |
| `max_genes` | Bound the high-variance discovery set, maximum 5,000 in the wrapper |
| `fdr_threshold` | Prespecify gene and branch FDR, normally `0.05` |
| `max_module_genes` | Bound genes entering local-correlation analysis; maximum 1,000 |
| `min_module_genes` | Require modules large enough to support a coherent score; compare a nearby value when results are fragile |
| `jobs` | Use bounded parallelism, maximum 8 |
| `key_added` | Use a section/model/scale-specific prefix |

## Canonical Workflow

```python
print({
    'shape': adata.shape,
    'coordinate_shape': adata.obsm['spatial'].shape,
    'count_layer': 'counts',
})

hotspot_report = hotspot_spatial_modules(
    adata,
    spatial_key='spatial',
    layer='counts',
    model='danb',
    n_neighbors=30,
    weighted_graph=False,
    min_cells=10,
    max_genes=3000,
    fdr_threshold=0.05,
    max_module_genes=500,
    min_module_genes=20,
    jobs=4,
    key_added='hotspot_section1_k30',
    overwrite=False,
)
print(hotspot_report)

gene_stats = adata.var[
    ['hotspot_section1_k30_C', 'hotspot_section1_k30_Z',
     'hotspot_section1_k30_FDR', 'hotspot_section1_k30_module']
]
module_scores = adata.obsm['X_hotspot_section1_k30_modules']
print(gene_stats.sort_values('hotspot_section1_k30_FDR').head())
print(module_scores.describe())
```

## Interpret the Report and Stored State

- `n_tested_genes` is the bounded autocorrelation discovery set.
- `n_significant_genes` is the number entering the significant list at the declared FDR threshold, capped before local correlation.
- `n_modules` and `module_sizes` describe non-negative module assignments; `-1` means unassigned.
- `top_spatial_genes` reports autocorrelation Z scores and FDR, not module membership strength.
- `C`, `Z`, and `FDR` columns store full gene-level statistics.
- `X_<key>_modules` stores per-observation module scores.
- `uns[key]` stores parameters plus bounded local-correlation genes and matrix.
- A module represents genes with correlated local spatial behavior under this graph; it does not prove shared regulation or a single cell type.

## Validation Checklist

1. Confirm expression source matches the selected Hotspot null model.
2. Report coordinate dimensions, units, section, neighborhood size, and weighting.
3. Report genes passing detection, tested genes, significant genes, and genes entering local correlation.
4. Inspect module sizes and top genes; reject modules dominated by low-quality or ubiquitous technical genes.
5. Plot or otherwise inspect module scores over tissue coordinates using an existing visualization tool.
6. Compare module scores with total counts, detected genes, mitochondrial fraction, tissue edges, and cell-type composition.
7. Repeat with a nearby neighbor count and module-size threshold when a conclusion depends on one setting.
8. Analyze sections separately and match modules by gene overlap or score pattern rather than module number.
9. Report a null result instead of increasing FDR until modules appear.

## Few-Shot Example 1: Slide-seq Spatial Programs

**User request**

> Discover spatial gene modules from raw Slide-seq counts.

**Agent actions**

```python
report = hotspot_spatial_modules(
    adata,
    spatial_key='spatial',
    layer='counts',
    model='danb',
    n_neighbors=30,
    max_genes=3000,
    max_module_genes=500,
    min_module_genes=20,
    key_added='hotspot_slide_k30',
)
print(report)
```

**Illustrative output; replace values with actual output**

```text
n_tested_genes=3000
n_significant_genes=412
n_modules=5
module_sizes={0: 84, 1: 72, 2: 55, 3: 41, 4: 28}
top_spatial_genes=[{gene: MBP, Z: 18.7, FDR: 0.0002}]
```

**Expected final-answer style**

> Hotspot tested 3,000 detected genes using a 30-neighbor count model and found 412 genes at FDR 0.05, yielding five local-correlation modules. Module numbers are run-specific; interpretation used module genes, tissue score patterns, and nearby-neighborhood sensitivity rather than numbering alone.

## Few-Shot Example 2: Normalized Input with a Count Model

**User request**

> Use log-normalized expression with `model='danb'`.

**Expected response**

> Do not use `danb` on log-normalized values. Recover raw integer counts or choose a supported continuous model only after confirming its assumptions and documenting the expression source.

## Few-Shot Example 3: No Modules at FDR 0.05

**User request**

> Raise FDR until Hotspot creates a module.

**Expected response**

> Report the null result at the prespecified threshold. First inspect detection, graph scale, coordinate quality, and model choice; a post hoc threshold increase would change the error criterion to obtain a desired result.

## Troubleshooting

- **Count-model validation fails**: select the raw count layer or change the model with a scientific rationale.
- **Fewer than two genes pass `min_cells`**: inspect detection and depth; do not proceed to local correlation.
- **Local-correlation stage is too slow**: reduce `max_module_genes` through prespecified FDR or bounded selection, not arbitrary removal after seeing results.
- **No assigned modules**: inspect significant-gene count, `min_module_genes`, FDR, and neighborhood scale; retain the null when justified.
- **Scores follow library size**: report technical confounding and reconsider preprocessing or interpretation.
- **Output key exists**: use a section/parameter-specific prefix or explicitly authorize overwrite.

## Final Answer Contract

Report section and coordinate system, expression layer and model, neighbor and weighting settings, detection/feature/module bounds, FDR and module-size parameters, tested/significant/module counts, top genes and module sizes, score storage keys and spatial patterns, QC/cell-composition checks, cross-section and parameter stability, and limitations. Describe modules as local spatial co-expression patterns, not causal regulatory programs.

## Official Documentation

- Hotspot spatial tutorial: https://hotspot.readthedocs.io/en/latest/Spatial_Tutorial.html
- Hotspot documentation: https://hotspot.readthedocs.io/en/latest/
- Hotspot repository: https://github.com/YosefLab/Hotspot
- Hotspot paper: https://doi.org/10.1016/j.cels.2021.04.005
