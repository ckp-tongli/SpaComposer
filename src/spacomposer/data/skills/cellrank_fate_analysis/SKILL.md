---
name: cellrank_fate_analysis
description: Compute CellRank 2 fate probabilities toward terminal states and rank lineage-driver expression associations from a fitted GPCCA estimator, with embedding and aggregate visualizations. Use this skill after terminal states are validated. Do not use it before state selection, or to present expression-fate correlations as causal regulators.
when_to_use: Use when initial and terminal states are selected and the user asks for per-cell fate probabilities, aggregate fate visualization, or putative lineage drivers.
requires_toolsets: [cellrank_dynamics, scanpy_basic]
---

# Fate Probabilities and Lineage Drivers

## Objective

Solve absorption probabilities from transient cells to selected terminal states, verify their numerical validity, rank genes correlated with fate probability, and visualize both. Fate probabilities inherit every kernel and endpoint assumption; drivers are statistical associations, not causal regulation.

## Input Contract

- Require a fitted GPCCA estimator with selected terminal states; the tool raises an error when terminal states are missing.
- Require normalized expression in `X`, a named layer, or `raw` for driver correlation.
- Require an existing embedding for fate plots.
- Fate probabilities toward k selected lineages are normalized to sum to one per cell; they are relative within the selected set.

## Assignment Contract

```python
fate_report = cellrank_compute_fate_probabilities(estimator)          # report
driver_report = cellrank_lineage_drivers(estimator, method='perm_test')  # report
fate_figure = cellrank_plot_fate_probabilities(estimator, basis='umap')  # figure
driver_figure = cellrank_plot_lineage_drivers(estimator, lineage='Beta')  # figure
```

Never replace the estimator with a report or figure:

```python
estimator = cellrank_compute_fate_probabilities(estimator)  # WRONG
estimator = cellrank_lineage_drivers(estimator)             # WRONG
```

Compute tools mutate the estimator in place and return bounded reports; plotting tools return Matplotlib figures.

## Parameter Decisions

| Parameter | Decision rule |
|---|---|
| `lineages` | Restrict to a justified subset of terminal states; probabilities renormalize within the selected set |
| `solver` | Use `gmres` for large sparse systems; `direct` is limited to 5,000 observations and the tool rejects larger inputs |
| `tolerance` | Keep `1e-6`; loosen only with a stated numerical reason |
| `top_cells` | Bounded preview of highest-probability cells per lineage; not a hard state assignment |
| driver `method` | `fisher` is the fast default; use `perm_test` with fixed `n_permutations` when a null distribution is required |
| `cluster_key` / `clusters` | Restrict drivers to relevant intermediate clusters only with biological justification; report the restriction |
| driver `layer` / `use_raw` | Use one documented normalized expression source |
| `overwrite` | Keep `False`; recompute only deliberately |

## Canonical Workflow

```python
fate_report = cellrank_compute_fate_probabilities(
    estimator,
    lineages=None,
    solver='gmres',
    tolerance=1e-6,
    n_jobs=1,
    top_cells=5,
    overwrite=False,
)
print(fate_report)

fate_figure = cellrank_plot_fate_probabilities(
    estimator, lineages=None, basis='umap', same_plot=False, point_size=20.0
)
aggregate_figure = cellrank_plot_aggregate_fate_probabilities(
    estimator, mode='violin', cluster_key='cell_type'
)

driver_report = cellrank_lineage_drivers(
    estimator,
    lineages=None,
    cluster_key='cell_type',
    clusters=None,
    layer='',
    use_raw=False,
    method='perm_test',
    n_permutations=1000,
    n_jobs=1,
    top_n=10,
    overwrite=False,
)
print(driver_report)

driver_figure = cellrank_plot_lineage_drivers(estimator, lineage='Beta', n_genes=8)
```

## Interpret the Reports

- Verify probability rows sum to approximately one across the selected lineages; report the observed row-sum range.
- `top_cells` highlights likely committed cells; it is a ranking, not a threshold.
- Driver tables report correlation direction and multiple-testing output; report q-values, not only gene names.
- Aggregate plots summarize fate distributions per cluster; use them to check plausibility, not to select the preferred narrative.

## Validation Checklist

1. Confirm terminal states exist and were validated in `cellrank_state_estimation`.
2. Require finite probabilities and near-one row sums.
3. Inspect top cells by lineage on the embedding for spatial or transcriptomic plausibility.
4. Check driver direction and q-values; inspect whether drivers are dominated by cell-cycle, depth, or one cluster.
5. Compare solver settings or lineage subsets when conclusions are sensitive.
6. Treat time or state confounding explicitly when interpreting drivers.

## Few-Shot Example 1: Two Fates

**User request**

> Estimate Alpha and Beta fate probabilities and list candidate drivers.

**Agent actions**

```python
fate_report = cellrank_compute_fate_probabilities(estimator, lineages=['Alpha', 'Beta'])
driver_report = cellrank_lineage_drivers(estimator, cluster_key='cell_type', method='perm_test', top_n=20)
print(fate_report, driver_report)
```

**Illustrative result; replace values with actual output**

```text
fate_probabilities.shape=[2400, 2]
row_sum_range=[0.999999, 1.000001]
top_cells.Beta indices reported
drivers.Beta top: Pdx1, Mnx1 (positive direction, q < 0.05)
```

**Expected final-answer style**

> Fate probabilities toward Alpha and Beta were solved with the gmres solver at tolerance 1e-6; per-cell probabilities summed to one within the two selected lineages. Driver analysis ranked Pdx1 and Mnx1 among genes positively associated with Beta fate at q < 0.05. These are expression-fate associations conditional on the kernel and endpoint choices, not causal regulators.

## Few-Shot Example 2: Missing Terminal States

**User request**

> Compute fate probabilities immediately after creating the GPCCA estimator.

**Expected response**

> Stop. Fit GPCCA and identify terminal states first through `cellrank_state_estimation`; an estimator without terminal states has no absorption targets, and the tool raises an error.

## Few-Shot Example 3: Causal Claim

**User request**

> List the genes that cause Beta fate.

**Expected response**

> The analysis yields putative expression-fate associations only. Causality requires perturbation experiments or independent regulatory evidence; report the drivers as ranked associations with their uncertainty.

## Troubleshooting

- **Terminal states missing**: run `cellrank_identify_states` first.
- **Direct solver refused above 5,000 observations**: switch to `gmres` or `lgmres`.
- **Rows do not sum to one**: report the deviation and check the selected lineage set and solver convergence.
- **Driver plot requests an uncomputed lineage**: run `cellrank_lineage_drivers` for that lineage first.
- **Unknown clusters passed for restriction**: use exact category names from `adata.obs[cluster_key]`.

## Final Answer Contract

Report terminal lineages and their evidence, solver and tolerance, probability shape and row-sum range, top cells, driver method, cluster restriction, direction and q-values, figures, sensitivity checks, and limitations. Distinguish absorption probabilities from observed fate and drivers from causal regulation.

## Official Documentation

- Fate probabilities and driver genes tutorial: https://cellrank.readthedocs.io/en/stable/notebooks/tutorials/estimators/700_fate_probabilities.html
- GPCCA estimator API: https://cellrank.readthedocs.io/en/stable/api/_autosummary/cellrank.estimators.GPCCA.html
- CellRank 2 paper (Weiler et al., Nature Methods 2024): https://doi.org/10.1038/s41592-024-02303-9
