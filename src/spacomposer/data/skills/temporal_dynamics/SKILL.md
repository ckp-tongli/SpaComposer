---
name: temporal_dynamics
description: Prepare and solve a moscot TemporalProblem across ordered experimental time points, aggregate annotation transitions, and compute descendant push or ancestor pull scores. Use this skill when one preprocessed AnnData contains real time labels and a shared expression representation. Do not use it for static pseudotime, lineage-barcode geometry, spatial alignment, or hard cell-to-cell lineage claims.
when_to_use: Use for expression-based optimal transport across real ordered time points and temporal push, pull, or annotation-transition queries.
requires_toolsets: [scanpy_basic, moscot_transport]
---

# Moscot TemporalProblem

## Objective

Infer soft couplings between experimentally sampled time points from a common expression representation, then answer one declared downstream question:

- source-to-target annotation transition probabilities;
- descendant distributions with `push`;
- ancestor distributions with `pull`;
- a CellRank fate model through `cellrank_realtime_kernel`, then
  `cellrank_state_estimation`, then `cellrank_fate_analysis`.

Treat every coupling as a model-based soft correspondence, not lineage tracing.

## Inputs and Outputs

| Item | Requirement or result |
|---|---|
| Input | One normalized `AnnData` containing all time points |
| Time | Non-missing ordered `obs[time_key]`, at least two observations per time |
| Geometry | One joint `obsm` representation, or bounded local PCA from normalized expression |
| Prepared state | `TemporalProblem` returned by `moscot_prepare_problem` |
| Solve result | Couplings in `problem.solutions`; bounded convergence report returned separately |
| Annotation result | Full matrix under `adata.uns['moscot_results']['cell_transition']` |
| Push/pull result | One soft score in `adata.obs[key_added]` |

## Assignment Contract

```python
temporal_problem = moscot_prepare_problem(adata, time_key='time')  # state
solve_report = moscot_solve_problem(temporal_problem)              # report
transition_report = moscot_cell_transition(
    temporal_problem, 0, 1, 'cell_type', 'cell_type'
) # report
pull_report = moscot_apply_transport(temporal_problem, 0, 1, mode='pull')
transition_figure = moscot_plot_cell_transition(
    temporal_problem, key_added='workagent_cell_transition'
)
```

Never replace a problem or AnnData with a report:

```python
temporal_problem = moscot_solve_problem(temporal_problem)  # WRONG
adata = moscot_apply_transport(temporal_problem, 0, 1)     # WRONG
```

## Decision Tree

1. Use `joint_attr='X_pca'` or another representation only when it was computed jointly across all times.
2. Use `joint_attr=''` with `local_pca=True` when moscot should compute local PCA from comparable normalized expression.
3. Use balanced transport (`tau_a=tau_b=1`) by default.
4. Use `tau < 1` only when unequal mass, proliferation, death, or sampling changes have a biological justification.
5. Add proliferation/apoptosis marker scoring in `moscot_prepare_problem` only on normalized expression and only with the correct organism or explicit genes.
6. Use `forward=True` for source-row-normalized descendant transitions. Use `forward=False` only when the target-conditioned orientation is the intended question.

## Canonical Workflow

```python
state = scanpy_describe_adata(adata)
print(adata.obs['time'].value_counts().sort_index())
print({'shape': [state['n_obs'], state['n_vars']], 'representations': state['obsm']})

temporal_problem = moscot_prepare_problem(
    adata,
    time_key='time',
    joint_attr='X_MultiVI',
    problem_kind='temporal',
    local_pca=False,
)

solve_report = moscot_solve_problem(
    temporal_problem,
    epsilon=1e-3,
    tau_a=1.0,
    tau_b=1.0,
    rank=-1,
    scale_cost='mean',
    threshold=1e-3,
    max_iterations=10000000,
    jit=True,
)
print(solve_report)
```

Stop if `all_converged` is false. Do not interpret only the successful pairs.

```python
transition_report = moscot_cell_transition(
    temporal_problem,
    source=14.5,
    target=15.5,
    source_group_key='cell_type',
    target_group_key='cell_type',
    forward=True,
    normalize=True,
    key_added='transition_14_5_to_15_5',
    top_n=15,
)
print(transition_report)

transition_figure = moscot_plot_cell_transition(
    temporal_problem,
    key_added='transition_14_5_to_15_5',
)
```

For target ancestors:

```python
ancestor_report = moscot_apply_transport(
    temporal_problem,
    source=14.5,
    target=15.5,
    mode='pull',
    data='cell_type',
    subset=['Delta'],
    key_added='delta_ancestor_score',
    normalize=True,
    scale_by_marginals=True,
)
print(ancestor_report)

ancestor_figure = moscot_plot_transport(
    temporal_problem,
    mode='pull',
    key_added='delta_ancestor_score',
    basis='umap',
    time_points=[14.5, 15.5],
)
```

## Interpret the Solve Report

- `problem_kind` must be `temporal`.
- `n_solutions` must equal the prepared policy's expected pairs.
- Require every `solutions[i].converged` and `all_converged=True`.
- Report source, target, coupling shape, rank, and cost per pair.
- Report `epsilon`, `tau_a`, `tau_b`, `rank_requested`, and `scale_cost` from the call.
- Do not compare raw solver costs across different cost definitions as if they were biological effect sizes.

## Interpret Downstream Reports

### Annotation transition

- Read `source`, `target`, `forward`, `normalized`, and `shape`.
- Report `row_groups` and `column_groups` to verify orientation.
- Report actual `strongest_transitions`, not only a heatmap impression.
- Row-stochastic forward values are conditional destination probabilities, not observed lineage fractions.

### Push or pull

- Confirm `mode`, source/target, data, and subset.
- Check `n_finite`, min/max, and `by_time` summaries.
- A high score indicates transported probability mass, not a deterministic ancestor or descendant label.

## Few-Shot Example 1: Pancreatic Delta Ancestors

**User request**

> Use the MultiVI representation to identify likely ancestors of Delta cells at E15.5.

**Agent actions**

Prepare and solve the TemporalProblem, verify every pair converged, then pull Delta mass from 15.5 to 14.5.

**Illustrative result; replace values with actual output**

```text
problem_kind=temporal
solutions=[{source: 14.5, target: 15.5, shape: [2100, 3400], converged: true}]
pull.n_finite=5500
pull.by_time=[{time: 14.5, mean: 0.08, max: 0.91}, {time: 15.5, mean: 0.12, max: 1.0}]
```

**Expected final-answer style**

> The 14.5-to-15.5 coupling converged. Pulling probability mass from E15.5 Delta cells assigned the highest ancestor scores to a subset of E14.5 endocrine progenitors. These are soft model-based ancestor probabilities under the MultiVI cost and sampling assumptions, not experimentally observed parent-child links.

## Few-Shot Example 2: Non-Converged Pair

**User request**

> Report the top transitions across all three time points.

If the report contains one non-converged pair, do not run transition interpretation for that chain.

**Expected response**

> I did not interpret the temporal chain because the 15.5-to-16.5 coupling did not converge. I will first adjust solver regularization or representation with a documented sensitivity analysis; a problem object containing one successful solution is not sufficient.

## Few-Shot Example 3: Pseudotime Is Not Real Time

**User request**

> Use a continuous pseudotime column as experimental time for moscot.

**Expected response**

> I did not construct a TemporalProblem because the requested key is inferred pseudotime rather than sampled experimental time. Discretizing the same expression-derived trajectory and transporting on expression would introduce circular evidence unless a separate design justifies it.

## Troubleshooting

- **Time values are unordered strings**: create an explicit ordered categorical or numeric time key.
- **Representation missing**: compute one joint representation; do not concatenate independently fitted PCs.
- **Non-convergence**: compare a small declared grid of epsilon, rank, and cost scale; report sensitivity.
- **`epsilon=0` error**: zero epsilon requires a positive low-rank solver rank.
- **Score key already exists**: use a versioned key; overwrite only deliberately.
- **Unexpected transition direction**: inspect `forward`, row/column labels, and normalization before interpretation.

## Final Answer Contract

Report the time order and counts, representation, marginal model, prepared pairs, solver parameters, convergence per pair, exact transition orientation and strongest values or push/pull summaries, sensitivity checks, stored keys, figures, and the soft-correspondence limitation.

## Official Documentation

- TemporalProblem tutorial: https://moscot.readthedocs.io/en/latest/notebooks/tutorials/200_temporal_problem.html
- TemporalProblem API: https://moscot.readthedocs.io/en/latest/user/genapi/moscot.problems.time.TemporalProblem.html
- Pull/push user guide: https://moscot.readthedocs.io/en/latest/user/problems.html
