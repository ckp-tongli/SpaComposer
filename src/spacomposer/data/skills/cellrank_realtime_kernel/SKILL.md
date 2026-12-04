---
name: cellrank_realtime_kernel
description: Convert solved moscot TemporalProblem, LineageProblem, or SpatioTemporalProblem couplings into one CellRank 2 RealTimeKernel with validated across-time and within-time transitions. Use this skill when real sampling times and fully converged moscot couplings exist. Do not use it for alignment, mapping, translation, pseudotime orderings, or unconverged problems.
when_to_use: Use when a solved moscot temporal problem with real experimental times should become a single CellRank transition matrix for macrostate and fate analysis.
requires_toolsets: [cellrank_dynamics, moscot_transport, scanpy_basic]
---

# CellRank Real-Time Kernel

## Objective

Assemble moscot across-time transport couplings and a within-time transition rule into one row-stochastic RealTimeKernel. This is the official moscot-to-CellRank bridge: it converts couplings, it does not solve or repair them.

## Input Contract

- Require a solved `TemporalProblem`, `LineageProblem`, or `SpatioTemporalProblem`; the tool raises `TypeError` for any other problem class, including `MappingProblem` and `AlignmentProblem`.
- Require every coupling in the problem to have converged; an unconverged pair makes downstream fate results unauditable.
- Require observation order unchanged since solving; the kernel indexes couplings by position.
- For `self_transitions='connectivities'` or `'all'`, require a Scanpy neighbor graph in the underlying AnnData.
- Treat couplings as soft transport summaries, not traced cell ancestry.

## Assignment Contract

The tool returns a kernel state object; the moscot problem remains a separate state:

```python
kernel = cellrank_realtime_kernel(problem, self_transitions='all')  # state: capture
projection_figure = kernel.plot_projection(basis='umap', show=False)  # figure: capture
```

Never overwrite the problem or AnnData with the kernel:

```python
problem = cellrank_realtime_kernel(problem)      # WRONG: destroys the solved problem state
adata = cellrank_realtime_kernel(problem)        # WRONG: replaces AnnData with a kernel
```

Inspect the moscot solve report before conversion; do not convert a problem you have not verified.

## Parameter Decisions

| Parameter | Decision rule |
|---|---|
| `sparse_mode` | Keep `percentile` to sparsify each coupling by mass threshold; use `threshold` for an absolute cutoff or `none` only for small problems |
| `sparsify_value` | With `percentile`, `90.0` keeps the top 90 percent mass entries; compare a nearby percentile when conclusions are sensitive |
| `transition_threshold` | Keep `auto`; use `auto_local`, `none`, or an explicit percentage only with a documented reason |
| `self_transitions` | `'all'` (tutorial default) combines uniform, diagonal, and connectivity within-time blocks and requires a neighbor graph; choose `'diagonal'` or `'uniform'` deliberately when no trustworthy graph exists |
| `connectivity_weight` | With `'all'`, `0.2` weights within-time connectivities; lower it when within-time continuity would dominate real transport |

## Canonical Workflow

```python
# The moscot problem must already be solved upstream; re-verify before conversion.
print({str(key): getattr(sol, 'converged', None) for key, sol in problem.solutions.items()})

kernel = cellrank_realtime_kernel(
    problem,
    sparse_mode='percentile',
    sparsify_value=90.0,
    transition_threshold='auto',
    self_transitions='all',
    connectivity_weight=0.2,
)
print(kernel)

projection_figure = kernel.plot_projection(basis='umap', show=False)
```

## Interpret the Diagnostics

- Require transition shape `[n_obs, n_obs]`, non-negative finite entries, and row sums near one.
- Report the chosen sparsification, threshold, and self-transition policy; they define which transport mass survives.
- A smooth projection is a numerical property, not evidence of correct temporal direction.

## Validation Checklist

1. Report the moscot problem class and confirm every coupling converged before conversion.
2. Confirm observation counts per time point match the solved problem.
3. Require row-stochastic, finite, non-negative transitions.
4. Plot the projection and check that flows follow increasing real time.
5. Compare `connectivity_weight` or the self-transition policy when within-time continuity could dominate the result.
6. Require independently supported endpoints before any fate interpretation downstream.

## Few-Shot Example 1: Converged Temporal Problem

**User request**

> Build a real-time kernel from the solved TemporalProblem.

**Agent actions**

```python
kernel = cellrank_realtime_kernel(problem, self_transitions='all')
print(kernel)
projection_figure = kernel.plot_projection(basis='umap', show=False)
```

**Illustrative diagnostics; replace values with actual output**

```text
kernel=RealTimeKernel, shape=[1200, 1200], row_sum_max_error=2e-7
```

**Expected final-answer style**

> The converged moscot couplings were converted into a row-stochastic RealTimeKernel over 1,200 observations, combining across-time transport with within-time connectivity at weight 0.2 under percentile sparsification. The matrix is now ready for GPCCA macrostate analysis; the couplings remain soft model correspondences.

## Few-Shot Example 2: Unconverged Coupling

**User request**

> Continue to CellRank even though one moscot pair did not converge.

**Expected response**

> Stop. Resolve the unconverged pair with a documented solver sensitivity analysis, or explicitly exclude that pair, before conversion. A kernel silently containing a failed coupling makes every downstream fate result unauditable.

## Few-Shot Example 3: Wrong Problem Type

**User request**

> Convert a MappingProblem into a RealTimeKernel.

**Expected response**

> Reject. MappingProblem represents cross-domain imputation between molecular and spatial space, not a real-time cell-state chain; the tool raises `TypeError` for it. Use `moscot_spatial_mapping` products for mapping questions.

## Troubleshooting

- **`TypeError` on the problem class**: only TemporalProblem, LineageProblem, and SpatioTemporalProblem are accepted.
- **Missing connectivities for `'all'`**: build a Scanpy neighbor graph or switch to a deliberate `'diagonal'`/`'uniform'` policy.
- **Flows ignore within-time structure**: lower `connectivity_weight` or change the self-transition policy and report the comparison.
- **Observation count mismatch**: the AnnData changed since solving; re-solve the moscot problem instead of forcing conversion.

## Final Answer Contract

Report the moscot problem class, per-pair convergence, sparsification mode and value, transition threshold, self-transition policy and connectivity weight, neighbor-graph provenance, matrix shape and row-stochastic diagnostics, projection basis, sensitivity checks, and limitations. State that the kernel combines soft transport couplings with a within-time rule and is not traced lineage.

## Official Documentation

- CellRank meets experimental time tutorial: https://cellrank.readthedocs.io/en/stable/notebooks/tutorials/kernels/500_real_time.html
- RealTimeKernel API: https://cellrank.readthedocs.io/en/stable/api/_autosummary/cellrank.kernels.RealTimeKernel.html
- moscot documentation: https://moscot.readthedocs.io/en/latest/user/index.html
- CellRank 2 paper (Weiler et al., Nature Methods 2024): https://doi.org/10.1038/s41592-024-02303-9
