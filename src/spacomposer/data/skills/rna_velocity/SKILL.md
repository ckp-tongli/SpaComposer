---
name: rna_velocity
description: Validate matched spliced and unspliced counts, run the basic scVelo steady-state deterministic or stochastic workflow, compute moments and a directed velocity graph, project vectors into an existing embedding, and return bounded cell, grid, or stream visualizations. Use this skill for exploratory RNA-velocity directionality with valid count layers. Do not use it for dynamical modeling, lineage proof, pseudotime from expression alone, or data without spliced/unspliced measurements.
when_to_use: Use when AnnData contains matched raw spliced and unspliced count layers and the question requires a basic steady-state RNA-velocity field in an existing embedding.
requires_toolsets: [scvelo_velocity]
---

# Basic Steady-State RNA Velocity with scVelo

## Objective

Validate splicing layers, preprocess counts, compute neighborhood moments, fit deterministic or stochastic steady-state velocities, build the directed cosine graph, project it into an existing embedding, and report whether the inferred direction is technically and biologically supported.

## Supported Boundary

The current `scvelo_velocity` toolset supports:

- steady-state `deterministic` velocity;
- steady-state `stochastic` velocity;
- velocity graph construction;
- projection to an existing embedding;
- cell-arrow, grid-arrow, or streamline figures.

It does not expose `recover_dynamics`, dynamical velocity, latent time, differential kinetics, terminal-state inference, or phase-portrait plotting. Do not claim those analyses were performed.

## Input Contract

- Require one `AnnData` with matched `adata.layers['spliced']` and `adata.layers['unspliced']` of the same shape as `adata.X`.
- Require finite, non-negative, integer-like raw spliced and unspliced counts before preprocessing.
- Require observation and variable order to be aligned across both layers.
- Preserve the original raw-count artifact externally because `scvelo_preprocess` filters genes and mutates `X`, `spliced`, and `unspliced`.
- Require enough shared spliced/unspliced evidence across genes and at least three observations.
- Require an existing finite embedding such as `adata.obsm['X_umap']` before projection.
- Treat velocity as a model-based local direction under splicing assumptions, not a traced lineage, transition time, or causal fate.

## Assignment Contract

All computational tools mutate `adata` and return reports; the plotting tool returns a Figure:

```python
schema_report = scvelo_validate_schema(adata)
preprocess_report = scvelo_preprocess(adata)
moments_report = scvelo_compute_moments(adata)
velocity_report = scvelo_estimate_velocity(adata)
graph_report = scvelo_build_velocity_graph(adata)
projection_report = scvelo_project_velocity(adata)
velocity_figure = scvelo_plot_velocity_embedding(adata)
```

Never replace `adata` with a report:

```python
adata = scvelo_preprocess(adata)  # WRONG
```

Keep each report and figure in a distinct variable for auditability.

## Parameter Decisions

| Stage | Decision rule |
|---|---|
| `require_raw_counts` | Keep `True` before preprocessing; use `False` only to audit an already preprocessed intermediate |
| `min_shared_counts` | Start with `20`; lower only when count support and retained-gene diagnostics justify it |
| `n_top_genes` | Use a bounded informative set, normally `2000`; report the actual retained count |
| `target_sum` | Use `0` for scVelo's median target unless reproducing a documented normalization target |
| `n_pcs` / `n_neighbors` | Start with `30`/`30`; compare nearby neighborhood scales when directions are sensitive |
| `use_rep` | Use a documented corrected representation only when its biological geometry is appropriate |
| velocity `mode` | Use `stochastic` for second-order moments or `deterministic` as a first-order baseline; this is not the dynamical model |
| `min_r2` | Exclude poorly fit genes using a prespecified threshold; report retained velocity-gene count |
| graph options | Retain documented defaults unless sparse transitions or scale require sensitivity analysis |
| `basis` | Project only into an existing embedding; the embedding changes visualization, not fitted gene-space velocities |
| plot `style` | Use `cell` for local vectors, `grid` for coarse summaries, and `stream` for a smoothed field |
| `overwrite` | Keep `False`; recompute from a clean stage or use a distinct velocity key for alternatives |

## Canonical Workflow

```python
schema_report = scvelo_validate_schema(
    adata,
    require_raw_counts=True,
    embedding_basis='umap',
)
print(schema_report)

preprocess_report = scvelo_preprocess(
    adata,
    min_shared_counts=20,
    n_top_genes=2000,
    target_sum=0.0,
)
print(preprocess_report)

moments_report = scvelo_compute_moments(
    adata,
    n_pcs=30,
    n_neighbors=30,
    use_rep='',
    mode='connectivities',
    neighbor_method='umap',
    use_highly_variable=True,
    overwrite=False,
)
print(moments_report)

velocity_report = scvelo_estimate_velocity(
    adata,
    mode='stochastic',
    velocity_key='velocity',
    fit_offset=False,
    fit_offset2=False,
    min_r2=0.01,
    use_highly_variable=True,
    overwrite=False,
)
print(velocity_report)

graph_report = scvelo_build_velocity_graph(
    adata,
    velocity_key='velocity',
    expression_layer='Ms',
    mode_neighbors='distances',
    approx=False,
    sqrt_transform=False,
    n_jobs=1,
    overwrite=False,
)
print(graph_report)

projection_report = scvelo_project_velocity(
    adata,
    basis='umap',
    velocity_key='velocity',
    scale=10.0,
    self_transitions=True,
    use_negative_cosines=True,
    retain_scale=False,
    autoscale=True,
    overwrite=False,
)
print(projection_report)

velocity_figure = scvelo_plot_velocity_embedding(
    adata,
    basis='umap',
    velocity_key='velocity',
    style='stream',
    color_key='cell_type',
    density=1.0,
    smooth=0.5,
    min_mass=1.0,
    figure_width=8.0,
    figure_height=6.0,
    dpi=120,
)
```

## Interpret Each Stage

### Schema

- Confirm `spliced` and `unspliced` shapes equal `adata.shape` and finite fractions are complete.
- Review nonzero counts and stage flags. Existing moments or velocity results indicate the object is no longer a clean raw starting point.
- Confirm the requested embedding key and dimensions before projection.

### Preprocessing and moments

- Report shape before and after filtering and the actual retained gene count.
- `X` becomes normalized/log1p; spliced and unspliced layers become normalized.
- `Ms` and `Mu` are neighborhood moments. Finite fractions should be complete.
- The neighbor graph determines which local state changes are considered, so neighborhood sensitivity matters.

### Velocity and graph

- `n_velocity_genes` reports genes passing the fitted velocity criteria. A very small number weakens the field.
- Require finite gene-space velocities.
- The positive/negative velocity graphs store cosine consistency between fitted velocity vectors and candidate cell-state changes.
- Graph density or a visually smooth field is not evidence of correct temporal direction.

### Projection and figure

- Confirm `adata.obsm['velocity_umap']` or the corresponding custom key exists and is finite.
- Projection depends on the chosen embedding. Compare another justified representation or neighborhood scale when conclusions rely on a local branch.
- Streamlines are smoothed summaries and can hide heterogeneity; inspect cell or grid arrows for local support.
- Arrow length after autoscaling is a visualization quantity, not an absolute biological speed.

## Validation Checklist

1. Confirm raw spliced/unspliced count provenance and preserve an untouched source artifact.
2. Inspect spliced/unspliced depth and their proportions across samples, batches, and cell types.
3. Report genes retained after shared-count filtering and the number of fitted velocity genes.
4. Require finite `Ms`, `Mu`, velocity vectors, graph values, and projected vectors.
5. Compare deterministic and stochastic modes when the inferred direction drives a conclusion.
6. Compare nearby `n_neighbors`, `n_pcs`, or `min_r2` settings; report branch directions that are unstable.
7. Check that velocity direction agrees with known sampling time, marker progression, and plausible biology without forcing agreement.
8. Treat cell-cycle, batch, low depth, and embedding topology as possible confounders.
9. Do not infer lineage ancestry, terminal fate, latent time, or kinetic rates from this basic workflow alone.

## Few-Shot Example 1: Stochastic Velocity on UMAP

**User request**

> Estimate RNA velocity from spliced and unspliced counts and show streamlines by cell type.

**Agent actions**

```python
schema = scvelo_validate_schema(adata, embedding_basis='umap')
prep = scvelo_preprocess(adata, min_shared_counts=20, n_top_genes=2000)
moments = scvelo_compute_moments(adata, n_pcs=30, n_neighbors=30)
velocity = scvelo_estimate_velocity(adata, mode='stochastic')
graph = scvelo_build_velocity_graph(adata)
projection = scvelo_project_velocity(adata, basis='umap')
figure = scvelo_plot_velocity_embedding(
    adata, basis='umap', style='stream', color_key='cell_type'
)
print(schema, prep, moments, velocity, graph, projection)
```

**Illustrative output; replace values with actual output**

```text
shape_after=[4200, 2000]
moment_shape=[4200, 2000]
n_velocity_genes=612
graph_shape=[4200, 4200]
stored_at="adata.obsm['velocity_umap']"
```

**Expected final-answer style**

> The stochastic steady-state workflow retained 2,000 genes, including 612 fitted velocity genes. Moments, gene-space velocities, the directed graph, and UMAP projection were finite. Streamlines suggested movement from progenitor toward differentiated states, but this remains embedding-dependent model evidence rather than lineage tracing; neighborhood and deterministic-mode sensitivity were also checked.

## Few-Shot Example 2: Missing Unspliced Layer

**User request**

> Infer velocity from a standard expression matrix without unspliced counts.

**Expected response**

> Stop. This scVelo workflow requires matched spliced and unspliced measurements. Expression similarity or pseudotime cannot substitute for the missing kinetic layer.

## Few-Shot Example 3: Dynamical Model Request

**User request**

> Recover full kinetics and latent time with the current WorkAgent tools.

**Expected response**

> The registered toolset supports only deterministic and stochastic steady-state velocity. It does not expose `recover_dynamics` or latent-time tools, so I cannot claim a dynamical-model result with this skill.

## Troubleshooting

- **Schema detects non-integer raw layers**: locate the original spliced/unspliced counts or stop.
- **Few genes pass `min_shared_counts`**: inspect count depth and only lower the threshold with a documented rationale.
- **Downstream results already exist before preprocessing**: restart from the preserved raw AnnData rather than layering incompatible states.
- **Moments already exist**: use a clean preprocessed object or explicitly overwrite only when all dependent velocity results have been removed.
- **Very few velocity genes**: inspect depth, model assumptions, `min_r2`, and mode; do not rely on the projected field.
- **Velocity graph is sparse or unstable**: inspect neighbor construction and compare graph parameters.
- **Embedding is missing**: compute or provide a justified embedding before projection; the velocity tools do not create one here.
- **Streamlines contradict known time**: report the contradiction and inspect confounding, gene support, mode, and neighborhood sensitivity.

## Final Answer Contract

Report count-layer provenance, schema and embedding checks, destructive preprocessing warning, retained genes, moment and neighbor settings, velocity mode/key and fitted-gene count, graph parameters and diagnostics, projection basis/key, plot style, deterministic/stochastic and neighborhood sensitivity, agreement or conflict with sampling time and markers, stored locations, and limitations. Explicitly state that this is a basic steady-state model and not dynamical kinetics, lineage tracing, or absolute transition speed.

## Official Documentation

- scVelo getting started: https://scvelo.readthedocs.io/en/stable/getting_started.html
- RNA velocity basics tutorial: https://scvelo.readthedocs.io/en/stable/VelocityBasics.html
- scVelo API: https://scvelo.readthedocs.io/en/stable/api.html
- scVelo repository: https://github.com/theislab/scvelo
