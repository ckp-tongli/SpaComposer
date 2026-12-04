---
name: moscot_lineage_transport
description: Prepare and solve a moslin LineageProblem that combines gene-expression similarity with lineage barcode or lineage-distance geometry, then compare annotation transitions and descendant or ancestor scores. Use this skill for lineage-traced cells sampled at multiple real time points. Do not use it when lineage information is absent, unvalidated, or shared as a hard ground-truth cell pairing.
when_to_use: Use for fused Gromov-Wasserstein temporal mapping with lineage barcodes, lineage trees, or custom lineage-distance matrices.
requires_toolsets: [scanpy_basic, moscot_transport]
---

# Moslin LineageProblem

## Objective

Integrate two independent evidence sources:

- the linear OT term from a shared expression representation;
- the quadratic GW term from within-time lineage geometry.

Use the solved coupling for annotation transitions or push/pull queries, and compare it with an expression-only TemporalProblem when the scientific question requires evidence that lineage information improves the mapping.

## Input Contract

- Require real ordered `obs[time_key]` values with at least two observations per time.
- Require one jointly computed expression representation such as `obsm['X_pca']`.
- For `lineage_cost='custom'`, require an `n_obs x n_obs` distance matrix in `obsp` or `obsm`.
- For `barcode_distance`, require a valid barcode representation in `obsm`.
- For `leaf_distance`, require a lineage-tree-derived distance matrix.
- Confirm that lineage observations from different individuals are scientifically comparable under the chosen design.

## Assignment Contract

```python
lineage_problem = moscot_prepare_lineage_problem(
    adata, time_key='time', lineage_key='lineage_cost'
)
solve_report = moscot_solve_problem(lineage_problem, alpha=0.9)
transition_report = moscot_cell_transition(
    lineage_problem, 0, 1, 'state', 'state'
)
push_report = moscot_apply_transport(lineage_problem, 0, 1, mode='push')
```

Never assign a solve or transition report back to `lineage_problem` or `adata`.

## Canonical Workflow

```python
state = scanpy_describe_adata(adata)
print(adata.obs['time'].value_counts().sort_index())
print({
    'joint_representation': 'X_pca' in adata.obsm,
    'lineage_matrix': 'cost_matrices' in adata.obsp,
    'shape': [state['n_obs'], state['n_vars']],
})

lineage_problem = moscot_prepare_lineage_problem(
    adata,
    time_key='time',
    lineage_key='cost_matrices',
    joint_attr='X_pca',
    lineage_attr='obsp',
    lineage_cost='custom',
    policy='sequential',
)

solve_report = moscot_solve_problem(
    lineage_problem,
    alpha=0.99,
    epsilon=1e-3,
    tau_a=0.99,
    tau_b=1.0,
    rank=-1,
    scale_cost='mean',
    max_iterations=2000,
)
print(solve_report)
```

Here `alpha` near one emphasizes lineage geometry; it does not prove that one value is optimal. Compare nearby values and an expression-only baseline.

```python
lineage_transition = moscot_cell_transition(
    lineage_problem,
    source=8,
    target=12,
    source_group_key='state',
    target_group_key='state',
    forward=True,
    key_added='moslin_state_transition',
)
print(lineage_transition)

transition_figure = moscot_plot_cell_transition(
    lineage_problem,
    key_added='moslin_state_transition',
)

descendant_report = moscot_apply_transport(
    lineage_problem,
    source=8,
    target=12,
    mode='push',
    data='state',
    subset=['6'],
    key_added='state6_descendants',
)
print(descendant_report)
```

## Validation Strategy

1. Require `problem_kind='lineage'` and all pairwise solutions converged.
2. Report `alpha`, epsilon, tau values, rank, and each coupling shape.
3. Compare at least one nearby alpha when the main transition changes with lineage weight.
4. Prepare an expression-only `TemporalProblem` with the same time key, representation, epsilon, and marginal assumptions for a fair baseline.
5. If known held-out clones or simulated ground truth exist, evaluate them without using them to fit the cost.
6. Check whether rare-state conclusions are driven by a small number of barcodes or individuals.

## Interpret Results

- A high forward transition value means source-state transport mass is assigned to that target state under the fused model.
- A high push score means a target cell receives more descendant mass from the selected source group.
- `alpha=1` removes the linear expression term; lower alpha increases its influence.
- `tau<1` permits mass creation or destruction and must be justified by biology or sampling.
- Better agreement with known clones supports predictive utility, not causal molecular regulation.

## Few-Shot Example 1: Rare-State Descendants

**User request**

> Use lineage distances and expression to map state 6 at time 8 to descendants at time 12.

**Illustrative result; replace values with actual output**

```text
problem_kind=lineage
alpha=0.99
solution={source: 8, target: 12, shape: [256, 8192], converged: true}
top transition={source_group: 6, target_group: 2, value: 0.64}
```

**Expected final-answer style**

> The fused lineage-expression coupling converged. Under `alpha=0.99`, state 6 assigned 0.64 of its normalized forward transport mass to state 2. Push scores localized the corresponding target-cell distribution. This is a moslin soft correspondence supported by lineage geometry and expression, not a hard clone assignment.

## Few-Shot Example 2: Compare with Expression-Only OT

**User request**

> Does lineage information improve the mapping?

Prepare a TemporalProblem using the same `X_pca`, epsilon, tau, and time pair. Compare against held-out lineage truth or another independent metric. Do not claim improvement merely because the heatmap is sharper.

**Correct conclusion style**

> The lineage model improved the preregistered held-out clone metric relative to expression-only OT and retained the result across alpha 0.9-0.99.

**Incorrect conclusion style**

> Moslin is better because its transition matrix has larger maximum values.

## Few-Shot Example 3: Invalid Lineage Matrix

If a custom lineage matrix is not square or does not have `n_obs` rows, stop before prepare and report the exact shape mismatch. Do not pad, truncate, or silently reorder it.

## Troubleshooting

- **Only one time point**: a LineageProblem cannot map across time.
- **Custom matrix shape mismatch**: restore exact observation order and dimensions.
- **Sparse matrix densification warning**: assess memory before continuing; moscot may densify lineage costs.
- **No alpha robustness**: report the transition as model-sensitive.
- **Lineage and expression disagree**: report both evidence sources; do not force a single narrative.

## Final Answer Contract

Report the lineage source and cost type, observation/time counts, expression representation, prepared pairs, alpha/epsilon/tau/rank, convergence, actual transitions or push/pull results, expression-only and alpha sensitivity comparisons, held-out validation if available, stored keys, figures, and the distinction between soft mapping and observed lineage.

## Official Documentation

- Moslin lineage tutorial: https://moscot.readthedocs.io/en/latest/notebooks/tutorials/100_lineage.html
- LineageProblem API: https://moscot.readthedocs.io/en/latest/user/genapi/moscot.problems.time.LineageProblem.html
- Moscot user API: https://moscot.readthedocs.io/en/latest/user/index.html
