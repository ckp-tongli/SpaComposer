---
name: cellrank_pseudotime_kernel
description: Construct and validate a CellRank 2 PseudotimeKernel transition matrix from a finite numeric pseudotime column and a Scanpy neighbor graph, with soft or hard edge directionality. Use this skill when a documented pseudotime ordering exists and transitions should follow increasing developmental order. Do not use it for categorical labels, for experimental-time transport, or to claim that inferred pseudotime is clock time.
when_to_use: Use when a continuous numeric pseudotime column and a Scanpy neighbor graph are available and the requested CellRank transition model should follow the pseudotime ordering.
requires_toolsets: [cellrank_dynamics, scanpy_basic]
---

# CellRank Pseudotime Kernel

## Objective

Bias the edges of an existing neighbor graph toward increasing pseudotime, producing one row-stochastic directed transition matrix whose projection can be inspected on an embedding. This skill builds the kernel only; macrostate and fate analysis belong to `cellrank_state_estimation` and `cellrank_fate_analysis`.

## Input Contract

- Require a finite numeric `adata.obs[time_key]` with at least two distinct values from a documented method (DPT, Palantir, or another justified ordering).
- Record how the pseudotime root and orientation were chosen; the kernel cannot verify them.
- Require a Scanpy neighbor graph in `adata.obsp` (`distances` and `connectivities`).
- Pseudotime is an inferred ordering, not experimental time. For real sampling times use `temporal_dynamics` and `cellrank_realtime_kernel`.

## Assignment Contract

The tool returns a kernel state object; plotting is a method on that state:

```python
kernel = cellrank_pseudotime_kernel(adata, time_key='dpt_pseudotime')  # state
projection_figure = kernel.plot_projection(basis='umap', recompute=True, show=False)  # figure
```

Never discard the returned state or overwrite an unrelated state with it:

```python
cellrank_pseudotime_kernel(adata, time_key='dpt')  # WRONG: kernel state is lost
adata = cellrank_pseudotime_kernel(adata, 'dpt')   # WRONG: replaces AnnData with a kernel
```

## Parameter Decisions

| Parameter | Decision rule |
|---|---|
| `time_key` | Use an exact existing numeric `obs` column; the tool rejects non-finite values |
| `threshold_scheme` | Use `hard` for a sparse directional baseline; use `soft` to retain graded edge evidence, then compare against hard |
| `frac_to_keep` | Fraction of neighborhood edges retained per cell under hard thresholding; start at `0.3` and compare a nearby value when conclusions are sensitive |
| `b` | Sigmoid boundary sharpness for the soft scheme; keep `10.0` unless a documented sensitivity analysis changes it |
| `nu` | Weight of the pseudotime correction in the soft scheme; keep `0.5` unless justified otherwise |
| `backward` | Keep `False`; use `True` only for a deliberately reversed process and label it everywhere |

## Canonical Workflow

```python
print({
    'time_key': 'dpt_pseudotime',
    'time_range': [float(adata.obs['dpt_pseudotime'].min()),
                   float(adata.obs['dpt_pseudotime'].max())],
    'n_distinct': int(adata.obs['dpt_pseudotime'].nunique()),
    'obsp': list(adata.obsp.keys()),
})

kernel = cellrank_pseudotime_kernel(
    adata,
    time_key='dpt_pseudotime',
    backward=False,
    threshold_scheme='hard',
    frac_to_keep=0.3,
    b=10.0,
    nu=0.5,
)
print(kernel)

projection_figure = kernel.plot_projection(basis='umap', recompute=True, show=False)
```

## Interpret the Diagnostics

- Require transition shape `[n_obs, n_obs]`, non-negative finite entries, and row sums near one.
- Verify that projected arrows generally follow increasing pseudotime; systematic disagreement indicates a root, orientation, or graph problem rather than new biology.

## Validation Checklist

1. Report the pseudotime method, root choice, and orientation.
2. Confirm the neighbor graph provenance and parameters.
3. Require row-stochastic, finite, non-negative transitions.
4. Check arrows against known biology and sampling time when available.
5. Compare `threshold_scheme='soft'` or a nearby `frac_to_keep` when a conclusion depends on one setting.
6. Check that transitions are not driven by one isolated cluster disconnected from the rest.

## Few-Shot Example 1: DPT Kernel

**User request**

> Build CellRank transitions along DPT and project them on UMAP.

**Agent actions**

```python
kernel = cellrank_pseudotime_kernel(adata, time_key='dpt_pseudotime')
print(kernel)
projection_figure = kernel.plot_projection(basis='umap', recompute=True, show=False)
```

**Illustrative diagnostics; replace values with actual output**

```text
kernel=PseudotimeKernel, shape=[1800, 1800], row_sum_max_error=2e-7
```

**Expected final-answer style**

> The PseudotimeKernel produced a row-stochastic 1,800-by-1,800 transition matrix following increasing DPT on the existing neighbor graph with hard thresholding at `frac_to_keep=0.3`. Direction depends on the documented DPT root choice; pseudotime remains an inferred ordering, not clock time.

## Few-Shot Example 2: Categorical Key

**User request**

> Use the cell-type label column as the pseudotime key.

**Expected response**

> Stop. PseudotimeKernel requires a finite numeric continuous column. Categorical labels need either an explicitly justified numeric ordering or a different analysis.

## Few-Shot Example 3: Pseudotime as Real Time

**User request**

> Feed this pseudotime column to moscot as the experimental day.

**Expected response**

> Do not do this automatically. moscot TemporalProblem and RealTimeKernel expect real sampling times; pseudotime is derived from the same expression data and would introduce circular evidence. Keep the two time concepts separate and report the distinction.

## Troubleshooting

- **`ValueError` on non-finite pseudotime**: repair or subset the time column before calling.
- **`frac_to_keep` out of range**: pass a value in `(0, 1]`; the tool validates it.
- **Missing neighbor graph**: run `scanpy_build_neighbors` first.
- **Arrows reverse the known direction**: check pseudotime orientation; relabel or recompute pseudotime rather than silently using `backward=True`.

## Final Answer Contract

Report the pseudotime method, key, root and orientation, neighbor graph provenance, threshold scheme and its parameters, backward setting, transition shape and row-sum diagnostics, projection basis, sensitivity checks, and the explicit distinction between inferred pseudotime and experimental time.

## Official Documentation

- CellRank meets Pseudotime tutorial: https://cellrank.readthedocs.io/en/stable/notebooks/tutorials/kernels/300_pseudotime.html
- PseudotimeKernel API: https://cellrank.readthedocs.io/en/stable/api/_autosummary/cellrank.kernels.PseudotimeKernel.html
- CellRank 2 paper (Weiler et al., Nature Methods 2024): https://doi.org/10.1038/s41592-024-02303-9
