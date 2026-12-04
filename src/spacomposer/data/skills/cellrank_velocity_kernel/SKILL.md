---
name: cellrank_velocity_kernel
description: Build and validate a CellRank 2 VelocityKernel transition matrix from precomputed scVelo velocity outputs and a Scanpy neighbor graph, then inspect the directed projection on an existing embedding. Use this skill when AnnData already contains matched smoothed-expression and velocity arrays. Do not use it to fit scVelo models, to estimate initial or terminal fate states, or to claim experimentally measured lineage direction.
when_to_use: Use when the user asks for velocity-driven CellRank transitions and the AnnData already contains finite scVelo outputs plus a Scanpy neighbor graph.
requires_toolsets: [cellrank_dynamics, scanpy_basic]
---

# CellRank Velocity Kernel

## Objective

Convert existing scVelo velocity vectors and a Scanpy neighbor graph into one row-stochastic directed transition matrix, inspect its numerical diagnostics, and project the transitions onto an existing embedding. This skill builds the kernel only; macrostate and fate analysis belong to `cellrank_state_estimation` and `cellrank_fate_analysis`.

## Input Contract

- Require matched velocity inputs: `layers['Ms']` and `layers['velocity']` by default, or explicitly named arrays with `attr='obsm'`.
- Require a Scanpy neighbor graph in `adata.obsp` (`distances` and `connectivities`); build one with `scanpy_build_neighbors` first if absent.
- Require finite values and unique observation names.
- Treat the kernel as a graph-based transition model under splicing assumptions, not experimental lineage tracing or causal regulation.
- Use `rna_velocity` first when the object does not yet contain velocity layers; this skill never fits scVelo.

## Assignment Contract

The tool returns a kernel state object; plotting is a method on that state:

```python
kernel = cellrank_velocity_kernel(adata, model='deterministic')  # state: capture
projection_figure = kernel.plot_projection(basis='umap', show=False)  # figure: capture
```

Never discard the returned state or overwrite an unrelated state with it:

```python
cellrank_velocity_kernel(adata)          # WRONG: kernel state is lost
adata = cellrank_velocity_kernel(adata)  # WRONG: replaces AnnData with a kernel
```

Keep `adata` and `kernel` as separate variables; later GPCCA tools consume the kernel.

## Parameter Decisions

| Parameter | Decision rule |
|---|---|
| `model` | Declare which scVelo model produced the stored velocity layer: `deterministic` as baseline, `stochastic` when second-order moments were fitted, `monte_carlo` only when that layer exists |
| `attr` | Use `layers` normally; use `obsm` only with explicitly named velocity arrays |
| `xkey` / `vkey` | Match the actual stored keys; the tool raises `KeyError` when either is missing |
| `similarity` | Keep `correlation`; compare `cosine` or `dot_product` only as a declared sensitivity analysis |
| `backward` | Keep `False`; use `True` only for a deliberately reversed process and label every downstream result accordingly |

## Canonical Workflow

```python
state = scanpy_describe_adata(adata)
print({
    'shape': [state['n_obs'], state['n_vars']],
    'layers': state['layers'],
    'obsp': state['obsp'],
    'obsm': state['obsm'],
})

kernel = cellrank_velocity_kernel(
    adata,
    model='deterministic',
    backward=False,
    attr='layers',
    xkey='Ms',
    vkey='velocity',
    similarity='correlation',
)
print(kernel)

projection_figure = kernel.plot_projection(basis='umap', show=False)
```

## Interpret the Diagnostics

- The printed kernel line reports the kernel class and transition-matrix shape; require `[n_obs, n_obs]`.
- The tool validates non-negative entries, finite values, and row sums near one; report any row-sum deviation it prints.
- A numerically valid matrix confirms construction only; it is not evidence of correct biological direction.

## Validation Checklist

1. Confirm `Ms` and `velocity` provenance from an earlier scVelo stage before building the kernel.
2. Confirm the neighbor graph key and parameters used by the kernel.
3. Require non-negative, finite, row-stochastic transitions.
4. Check projected arrows against known markers, sampling time, and biological expectation without forcing agreement.
5. Compare one alternative `similarity` setting when a direction drives a conclusion.
6. Keep the kernel for downstream GPCCA; do not rebuild it with different settings and compare silently.

## Few-Shot Example 1: Standard Velocity Kernel

**User request**

> Compute a deterministic CellRank velocity transition matrix and show it on UMAP.

**Agent actions**

```python
kernel = cellrank_velocity_kernel(adata, model='deterministic')
print(kernel)
projection_figure = kernel.plot_projection(basis='umap', show=False)
```

**Illustrative diagnostics; replace values with actual output**

```text
kernel=VelocityKernel, shape=[2500, 2500], row_sum_max_error=3e-7
```

**Expected final-answer style**

> The deterministic VelocityKernel produced a 2,500-by-2,500 row-stochastic transition matrix from the existing `Ms` and `velocity` layers with correlation similarity. The UMAP projection is a local model-based direction field under splicing assumptions, not measured cell movement; no fate states were estimated here.

## Few-Shot Example 2: Missing Velocity Layer

**User request**

> Build a velocity kernel from a freshly normalized AnnData.

**Expected response**

> Stop. The object has no `Ms` or `velocity` layer, and this skill does not fit scVelo. Run the `rna_velocity` workflow first, then build the kernel from its outputs.

## Few-Shot Example 3: Overclaimed Direction

**User request**

> The arrows prove progenitor cells become neurons.

**Expected response**

> The kernel supports a directed local transition hypothesis only. A fate claim requires endpoint analysis with `cellrank_state_estimation` and `cellrank_fate_analysis` plus independent time, marker, or lineage evidence.

## Troubleshooting

- **`KeyError` for `Ms` or `velocity`**: run scVelo preprocessing/velocity first or pass the correct `attr`, `xkey`, `vkey`.
- **Missing neighbor graph**: run `scanpy_build_neighbors` on a documented representation first.
- **Arrows contradict known time order**: report the contradiction; inspect velocity quality, similarity setting, and neighbor scale before interpreting.
- **Backward result needed**: set `backward=True` explicitly and label the reversed direction in the final answer.

## Final Answer Contract

Report velocity layer keys and scVelo model provenance, neighbor graph provenance, kernel model/similarity/backward settings, transition shape and row-stochastic diagnostics, projection basis, sensitivity checks, biological concordance or conflict, and limitations. State explicitly that no scVelo fitting or fate estimation was performed.

## Official Documentation

- CellRank meets RNA Velocity tutorial: https://cellrank.readthedocs.io/en/stable/notebooks/tutorials/kernels/200_rna_velocity.html
- VelocityKernel API: https://cellrank.readthedocs.io/en/stable/api/_autosummary/cellrank.kernels.VelocityKernel.html
- CellRank 2 paper (Weiler et al., Nature Methods 2024): https://doi.org/10.1038/s41592-024-02303-9
- scVelo paper (Bergen et al., Nature Biotechnology 2020): https://doi.org/10.1038/s41587-020-0591-3
- RNA velocity paper (La Manno et al., Nature 2018): https://doi.org/10.1038/s41586-018-0414-6
