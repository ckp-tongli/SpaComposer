---
name: moscot_spatiotemporal_trajectories
description: Prepare and solve a moscot SpatioTemporalProblem that combines expression similarity, within-time spatial geometry, and optional proliferation/apoptosis marginals, then compute annotation transitions and spatial descendant or ancestor scores. Use this skill for real developmental time series with comparable spatial coordinates. Do not use it for static sections, arbitrary coordinate frames, or experimental lineage-tracing claims.
when_to_use: Use for fused-Gromov-Wasserstein trajectories across real time points when both expression and spatial geometry are informative.
requires_toolsets: [scanpy_basic, moscot_transport]
---

# Moscot SpatioTemporalProblem

## Objective

Infer sequential temporal couplings using:

- a linear expression-similarity term;
- a quadratic within-time spatial-geometry term;
- optional birth/death marginals from proliferation and apoptosis scores.

Use the couplings to summarize state transitions or map selected tissue programs across time and space.

## Input Contract

- Require one normalized `AnnData` with real ordered time values.
- Require finite spatial coordinates for every observation and the same coordinate semantics across times.
- Use a shared representation or `local_pca=True` on comparable normalized expression.
- Use built-in human/mouse marginal genes only after verifying gene symbols and organism; otherwise provide explicit marker lists.
- Preserve each time point's sampling and coordinate metadata.
- Require at least two observations per time and independently validate important time pairs.

## Parameter Meaning

- `alpha` controls spatial relational geometry versus expression similarity. It is not a biological mixing fraction.
- `epsilon` controls coupling smoothness. Official low-rank workflows may use `epsilon=0` only with `rank>0`.
- `rank` controls low-rank approximation and memory. Compare with a nearby rank when conclusions depend on it.
- `tau_a` and `tau_b` relax source and target marginals. Use balanced values unless growth/death or sampling justifies relaxation.
- Marginal gene scores become model priors; they are not observed proliferation/death rates.

## Canonical Workflow

```python
state = scanpy_describe_adata(adata)
print(adata.obs['time'].value_counts().sort_index())
print({
    'shape': [state['n_obs'], state['n_vars']],
    'spatial_shape': list(adata.obsm['spatial'].shape),
})

spatiotemporal_problem = moscot_prepare_problem(
    adata,
    time_key='time',
    joint_attr='',
    problem_kind='spatiotemporal',
    spatial_key='spatial',
    normalize_spatial=True,
    local_pca=True,
    proliferation_species='mouse',
    apoptosis_species='mouse',
    proliferation_genes=None,
    apoptosis_genes=None,
    proliferation_key='proliferation',
    apoptosis_key='apoptosis',
)

solve_report = moscot_solve_problem(
    spatiotemporal_problem,
    alpha=0.5,
    epsilon=0.0,
    tau_a=1.0,
    tau_b=1.0,
    rank=200,
    scale_cost='mean',
    threshold=1e-3,
    max_iterations=2000,
)
print(solve_report)
```

Do not use `epsilon=0` with `rank=-1`; the unified solver rejects that unsupported combination.

```python
transition_report = moscot_cell_transition(
    spatiotemporal_problem,
    source=9.5,
    target=10.5,
    source_group_key='annotation',
    target_group_key='annotation',
    forward=True,
    normalize=True,
    key_added='annotation_9_5_to_10_5',
    top_n=20,
)
print(transition_report)

heart_report = moscot_apply_transport(
    spatiotemporal_problem,
    source=9.5,
    target=10.5,
    mode='push',
    data='annotation',
    subset=['Heart'],
    key_added='heart_descendant_score_10_5',
    normalize=True,
    scale_by_marginals=True,
)
print(heart_report)

heart_figure = moscot_plot_transport(
    spatiotemporal_problem,
    mode='push',
    key_added='heart_descendant_score_10_5',
    basis='spatial',
    time_points=[9.5, 10.5],
)
```

## Result Validation

1. Verify proliferation/apoptosis score keys exist only when requested and have finite variation.
2. Require `problem_kind='spatiotemporal'` and every sequential coupling converged.
3. Record each coupling shape, rank, alpha, epsilon, tau, and cost.
4. Check transition orientation and row/column annotation order.
5. Plot push/pull values at both source and target times.
6. Compare alpha, rank, and marginal choices; report transitions that reverse or disappear.
7. Check whether coordinate density, section shape, or time-specific composition drives the result.

## Interpret Results

- Annotation transitions are conditional transport probabilities under fused expression-spatial costs.
- Push scores indicate where selected source mass is transported at later times.
- Pull scores indicate which earlier observations contribute mass to selected later states.
- Spatial geometry constrains relational structure; it does not provide cell tracking.
- A smooth spatial score can arise from the cost and regularization and is not evidence of migration by itself.

## Few-Shot Example 1: Mouse Heart Trajectory

**User request**

> Map the spatial trajectory of Heart annotations from E9.5 to E10.5.

**Illustrative result; replace values with actual output**

```text
problem_kind=spatiotemporal
solution={source: 9.5, target: 10.5, shape: [18000, 24000], converged: true, rank: 200}
alpha=0.5
heart push max at E10.5=0.87
```

**Expected final-answer style**

> The low-rank E9.5-to-E10.5 coupling converged with rank 200 and equal expression/spatial weighting. Heart-source mass concentrated in a defined E10.5 region with a maximum soft score of 0.87. This is a model-based spatial descendant distribution, not tracked cell migration.

## Few-Shot Example 2: Growth Priors Change the Result

**User request**

> The balanced and proliferation-informed transitions differ. Which should I report?

Report both models, verify gene-set coverage and score distributions, and use independent proliferation evidence. Do not select the prior-informed result simply because it matches expectations.

**Expected conclusion style**

> The transition is sensitive to growth marginals. Because proliferation markers matched only a small fraction of genes and no independent proliferation measurement is available, I treat the prior-informed mapping as a sensitivity analysis rather than the primary result.

## Few-Shot Example 3: Incomparable Spatial Frames

If coordinates at different times use unrelated orientation or scale and only represent separate tissue crops, stop before interpreting spatial trajectories. Normalize scale does not establish anatomical correspondence.

## Troubleshooting

- **Built-in marker set has poor gene overlap**: use validated explicit markers or omit growth priors.
- **Score key exists**: use a versioned key or reuse documented scores; do not overwrite silently.
- **Zero epsilon with full rank**: choose positive epsilon or a positive rank.
- **Pair does not converge**: adjust a small declared solver grid and report sensitivity.
- **Spatial plot key mismatch**: confirm the plotting basis exists in `obsm` with the form expected by moscot plotting.
- **Transition dominated by one time-specific annotation**: inspect sampling and marginal assumptions.

## Final Answer Contract

Report time order and sizes, spatial coordinate semantics, expression geometry, marginal marker source and score coverage, alpha/epsilon/tau/rank, pairwise convergence, exact transition or push/pull values and orientation, spatial plots, parameter and prior sensitivity, stored keys, and the distinction between modeled transport and lineage/migration evidence.

## Official Documentation

- Spatiotemporal tutorial: https://moscot.readthedocs.io/en/latest/notebooks/tutorials/500_spatiotemporal.html
- SpatioTemporalProblem API: https://moscot.readthedocs.io/en/latest/user/genapi/moscot.problems.spatiotemporal.SpatioTemporalProblem.html
- Moscot user API: https://moscot.readthedocs.io/en/latest/user/index.html
