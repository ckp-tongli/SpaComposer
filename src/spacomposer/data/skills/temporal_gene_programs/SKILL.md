---
name: temporal_gene_programs
description: Prepare, fit, save, summarize, and visualize a single-view MEFISTO model that separates smooth temporal latent factors from covariate-independent expression variation, optionally modeling comparable groups or aligning one-dimensional time covariates. Use this skill for normalized continuous expression with at least three numeric time values. Do not use raw counts, two-group differential expression, unidentifiable group-time designs, or latent factors as causal regulatory pathways.
when_to_use: Use when cells, spots, or sample-level profiles have a finite numeric temporal covariate and the task requires smooth latent gene programs, interpolation, or comparable group trajectories.
requires_toolsets: [mefisto_temporal]
---

# MEFISTO Temporal Gene Programs

## Objective

Fit smooth Gaussian-process latent factors along a numeric temporal covariate, save a reproducible HDF5 model, summarize variance and signed gene weights, visualize interpolated trajectories with uncertainty, and validate factor stability and group-time identifiability.

## Supported Boundary

The current `mefisto_temporal` wrapper supports one Gaussian expression view and one numeric temporal covariate. It can model multiple comparable groups and optionally warp their one-dimensional time axes. It does not expose multi-view construction, spatial multi-dimensional covariates, GPU training, formal differential-expression tests, or causal network inference.

## Input Contract

- Require normalized continuous expression from exactly one of `X`, `raw`, or a named layer; do not pass raw integer counts.
- Require a finite numeric `obs[time_key]` with at least three distinct values and adequate coverage across the range.
- Use `group_key` only for comparable trajectories such as individuals, conditions, species, or lineages sampled along the same temporal concept.
- Require group and time to overlap sufficiently. A group confined to one time interval is confounded with time.
- Prespecify high-variance feature selection through `max_features` and `min_feature_variance`.
- Keep the dense selected matrix below the wrapper's 100-million-value bound.
- Define a new `.h5` or `.hdf5` output path before fitting.

## Assignment Contract

Preparation returns persistent state; fitting mutates the state and returns an artifact report; summary returns a report; plotting returns a Figure:

```python
mefisto_state = mefisto_prepare_data(adata, time_key='day')
fit_report = mefisto_fit_model(mefisto_state, output_path='mefisto.hdf5')
factor_summary = mefisto_summarize_factors('mefisto.hdf5')
factor_figure = mefisto_plot_temporal_factors('mefisto.hdf5')
```

Never replace the state with a fit report:

```python
mefisto_state = mefisto_fit_model(
    mefisto_state,
    output_path='results/mefisto.hdf5',
)  # WRONG: the return value is a report
```

## Preparation Decisions

| Parameter | Decision rule |
|---|---|
| expression source | Use documented normalized/log-transformed values; select `use_raw` or `layer`, never both |
| `group_key` | Use only for comparable trajectories with adequate overlapping temporal coverage |
| `max_features` | Bound high-variance features, normally no more than 1,000 in this wrapper |
| `min_feature_variance` | Exclude constant or near-constant features using a prespecified threshold |
| `scale_views` | Usually unnecessary for a single view; use only with a documented scaling objective |
| `scale_groups` | Consider when group variance scales differ technically; report biological consequences |

## Fit Decisions

| Parameter | Decision rule |
|---|---|
| `factors` | Compare a small set of plausible dimensions; avoid choosing solely by total variance explained |
| `iterations` / `convergence_mode` | Use enough iterations and inspect `converged`; use `medium` or `slow` for final fits if `fast` is insufficient |
| `seed` | Fix and report; compare seeds for factor stability |
| `scale_covariates` | Keep `True` unless raw time scale is explicitly required |
| `model_groups` | Learn factor-specific group relationships only when multiple comparable groups exist |
| `warping` | Use only for misaligned one-dimensional comparable trajectories with a justified reference group |
| `warping_reference` | Zero-based group index; document the corresponding biological group |
| `sparse_gp` | Use inducing points for large datasets; cannot be combined with warping in the wrapper |
| `inducing_fraction` | Report the approximation fraction when sparse GP is enabled |
| `prediction_points` | Use a bounded interpolation grid and avoid claims outside observed temporal support |

## Canonical Workflow

```python
print(adata.obs.groupby(['group', 'day'], observed=True).size())

mefisto_state = mefisto_prepare_data(
    adata,
    time_key='day',
    group_key='group',
    layer='lognorm',
    use_raw=False,
    max_features=1000,
    min_feature_variance=0.01,
    scale_views=False,
    scale_groups=False,
)

fit_report = mefisto_fit_model(
    mefisto_state,
    output_path='results/mefisto_temporal.hdf5',
    factors=5,
    iterations=1000,
    convergence_mode='medium',
    seed=0,
    scale_covariates=True,
    model_groups=True,
    warping=False,
    sparse_gp=False,
    prediction_points=50,
    overwrite=False,
)
print(fit_report)

factor_summary = mefisto_summarize_factors(
    'results/mefisto_temporal.hdf5',
    top_n_features=10,
)
print(factor_summary)

factor_figure = mefisto_plot_temporal_factors(
    'results/mefisto_temporal.hdf5',
    factors=['Factor1', 'Factor2', 'Factor3'],
    groups=None,
    show_observed=True,
    show_uncertainty=True,
    columns=3,
)
```

## Interpret the Reports

### Fit

- `model_path` is the persistent HDF5 artifact used by downstream tools.
- `n_factors` is the requested latent dimension, not the number of validated biological programs.
- `groups` reports modeled observations per group.
- `time_range` and `prediction_points` delimit the saved interpolation grid.
- `converged=False` requires stopping scientific interpretation; `None` means the backend did not expose a definitive flag.
- Warping produces an inferred alignment relative to the chosen group; it does not establish that biological clocks are identical.

### Factor summary

- `variance_explained` reports factor contributions by view/group.
- `smoothness` reports how strongly factors follow the temporal GP structure.
- `spearman_time` describes monotonic association; non-monotonic smooth factors can have low correlation.
- Positive and negative gene weights are opposite ends of the same factor axis.
- Factor signs are arbitrary. A refit may flip all scores and weights without changing the underlying program.
- Smooth factors are latent associations, not causal regulatory pathways.

### Trajectory figure

- Show observed values with interpolated means and uncertainty whenever possible.
- Treat predictions beyond dense observed support cautiously and do not call extrapolation measured biology.
- Compare group-specific trajectories only where their observed time ranges overlap.

## Validation Checklist

1. Report the analysis unit: cell, spot, or independent sample-level profile.
2. Report time values and counts per group-time combination.
3. Reject group-time confounding or explicitly limit interpretation to observed support.
4. Report expression source, selected features, scaling, and dense matrix size.
5. Require the model artifact to exist and report convergence status.
6. Compare plausible factor counts and seeds; align factors across fits by scores/weights, not number.
7. Require important factors to be stable in temporal shape and top signed genes.
8. Inspect uncertainty and avoid extrapolating beyond observed ranges.
9. Validate programs across biological replicates and with independent pathway or marker evidence.

## Few-Shot Example 1: Shared Developmental Programs

**User request**

> Find smooth expression programs across five developmental days in three donors.

**Agent actions**

```python
state = mefisto_prepare_data(
    adata,
    time_key='day',
    group_key='donor',
    layer='lognorm',
    max_features=1000,
)
fit = mefisto_fit_model(
    state,
    output_path='results/donor_mefisto.hdf5',
    factors=5,
    iterations=1000,
    convergence_mode='medium',
    seed=0,
    model_groups=True,
)
summary = mefisto_summarize_factors('results/donor_mefisto.hdf5')
figure = mefisto_plot_temporal_factors('results/donor_mefisto.hdf5')
print(fit, summary)
```

**Illustrative output; replace values with actual output**

```text
model_path=results/donor_mefisto.hdf5
n_factors=5
groups={donor_1: 820, donor_2: 790, donor_3: 845}
time_range=[1.0, 14.0]
converged=true
```

**Expected final-answer style**

> The converged five-factor MEFISTO model identified smooth latent expression patterns across days 1-14 while modeling three donor groups. Interpretation focused on factors stable across seeds and donors and reported both positive and negative gene modules. These are latent temporal associations, not causal regulatory pathways.

## Few-Shot Example 2: Confounded Group and Time

**User request**

> Compare controls sampled only at days 1-3 with treated samples only at days 7-14.

**Expected response**

> Do not interpret separate group and time effects because condition and temporal range are confounded. MEFISTO can fit smooth structure, but it cannot identify treatment-specific trajectories without overlapping temporal support or stronger design information.

## Few-Shot Example 3: Warping with Sparse GP

**User request**

> Enable both temporal warping and sparse GP.

**Expected response**

> The registered wrapper explicitly rejects that combination. Choose warping for a bounded aligned-group analysis or sparse GP for scale, then document the tradeoff.

## Troubleshooting

- **Time is non-numeric or has fewer than three values**: repair the covariate or use another analysis.
- **Expression contains raw counts or non-finite values**: normalize/log-transform and verify the selected source.
- **Fewer than two variable features**: revisit feature filtering and input quality.
- **Matrix exceeds the dense bound**: subset observations/features with a prespecified strategy.
- **Model does not converge**: increase iterations, tighten convergence mode, inspect scaling, and compare seeds before interpretation.
- **Warping has one group**: disable warping; alignment requires at least two groups.
- **Output file exists**: use a versioned path or explicitly authorize overwrite.
- **Factors flip sign across fits**: align by absolute score/weight similarity and report sign arbitrariness.

## Final Answer Contract

Report analysis unit, time and group coverage, expression source and selected features, scaling, factor/iteration/convergence/seed settings, GP group/warping/sparse parameters, model path and convergence, variance/smoothness/time summaries, signed top genes, uncertainty-aware trajectories, factor-count/seed stability, replicate validation, and limitations. Never interpret arbitrary factor sign, interpolation, or smoothness as causal regulation or measured values outside observed support.

## Official Documentation

- MEFISTO overview and tutorial index: https://biofam.github.io/MOFA2/MEFISTO.html
- MEFISTO temporal and case-study tutorials: https://github.com/bioFAM/MEFISTO_tutorials
- Evolution-development Python tutorial: https://github.com/bioFAM/MEFISTO_tutorials/blob/master/MEFISTO_evodevo.ipynb
- MEFISTO paper: https://doi.org/10.1038/s41592-021-01343-9
