---
name: cellrank_cytotrace_kernel
description: Compute CellRank 2's adapted CytoTRACE developmental-potential score and a directed CytoTRACEKernel transition matrix from normalized or imputed expression and a Scanpy neighbor graph. Use this skill when no velocity or real-time prior exists and a gene-count-based potency prior is defensible. Do not use it for lineage-tracing claims, terminal-state proof, or data with shallow gene detection.
when_to_use: Use when broad gene detection or a documented imputed expression layer can support a CytoTRACE developmental-potential estimate and a Scanpy neighbor graph exists.
requires_toolsets: [cellrank_dynamics, scanpy_basic]
---

# CellRank CytoTRACE Kernel

## Objective

Compute CellRank's adapted CytoTRACE developmental-potential score, write its diagnostics into `adata.obs`, and build one row-stochastic directed transition matrix biased toward decreasing developmental potential. The score is a gene-count-based proxy for potency, not a measured time point or lineage label.

## Input Contract

- Require normalized or imputed expression; the default `layer='Ms'` suits scVelo-preprocessed objects, and an explicitly created `imputed` layer follows the official tutorial.
- Require a Scanpy neighbor graph in `adata.obsp` (`distances` and `connectivities`).
- Require finite values and broad gene detection; CytoTRACE is implausible for shallow or strongly targeted panels.
- The tool writes `ct_score`, `ct_pseudotime`, and `ct_num_exp_genes` to `adata.obs`; inspect them before trusting the transition matrix.
- Endpoint claims still require `cellrank_state_estimation` plus independent evidence.

## Assignment Contract

The tool mutates `adata.obs` with score columns and returns a kernel state object:

```python
kernel = cellrank_cytotrace_kernel(adata, layer='imputed')  # state: capture the kernel
projection_figure = kernel.plot_projection(basis='umap', color='ct_pseudotime', show=False)
```

Never discard the returned state or overwrite an unrelated state with it:

```python
cellrank_cytotrace_kernel(adata)          # WRONG: kernel state is lost
adata = cellrank_cytotrace_kernel(adata)  # WRONG: replaces AnnData with a kernel
```

## Parameter Decisions

| Parameter | Decision rule |
|---|---|
| `layer` | Match a documented normalized/imputed layer; `Ms` is the default and `imputed` must actually exist |
| `use_raw` | Use only when `adata.raw` holds the intended normalized expression and `layer` semantics are documented |
| `aggregation` | Keep `mean`; `median`, `hmean`, or `gmean` only as declared sensitivity analyses |
| `n_genes` | Number of top correlated genes used in score smoothing; keep `200` and compare a nearby value when results are fragile |
| `threshold_scheme` | `soft` is the default; compare `hard` for a sparser directional baseline |
| `frac_to_keep` / `b` / `nu` | Pseudotime-edge controls shared with PseudotimeKernel; keep defaults unless a declared sensitivity analysis changes them |
| `backward` | Keep `False`; reverse only deliberately and label it |

## Canonical Workflow

```python
print({
    'shape': adata.shape,
    'layers': list(adata.layers.keys()),
    'obsp': list(adata.obsp.keys()),
})

kernel = cellrank_cytotrace_kernel(
    adata,
    layer='Ms',
    aggregation='mean',
    use_raw=False,
    n_genes=200,
    backward=False,
    threshold_scheme='soft',
    frac_to_keep=0.3,
    b=10.0,
    nu=0.5,
)
print(kernel)

print(adata.obs[['ct_score', 'ct_pseudotime', 'ct_num_exp_genes']].describe())
projection_figure = kernel.plot_projection(basis='umap', color='ct_pseudotime', show=False)
```

## Interpret the Diagnostics

- `ct_score` ranks developmental potential; higher means less differentiated under the gene-count model.
- `ct_pseudotime` is the derived ordering used to direct edges; it is inferred, not observed time.
- `ct_num_exp_genes` reports the detected-gene basis of the score; very low values undermine it.
- Require finite score columns and a row-stochastic, non-negative transition matrix.

## Validation Checklist

1. Report the expression layer and its provenance.
2. Inspect score distributions stratified by known stage, sample, or cluster before using transitions.
3. Compare the score ordering with independent developmental time or markers without forcing agreement.
4. Require row-stochastic, finite transitions.
5. Compare one alternative aggregation or `n_genes` setting when the direction drives a conclusion.
6. Stop when sequencing depth, strong cell-cycle effects, or missing broad expression make a gene-count proxy implausible.

## Few-Shot Example 1: Imputed Layer

**User request**

> Run CytoTRACE transitions on the imputed layer.

**Agent actions**

```python
kernel = cellrank_cytotrace_kernel(adata, layer='imputed', threshold_scheme='soft')
print(kernel)
projection_figure = kernel.plot_projection(basis='umap', color='ct_pseudotime', show=False)
```

**Illustrative diagnostics; replace values with actual output**

```text
kernel=CytoTRACEKernel, shape=[2200, 2200], row_sum_max_error=4e-7
obs written: ct_score, ct_pseudotime, ct_num_exp_genes
```

**Expected final-answer style**

> CytoTRACE potential scores and a directed row-stochastic transition matrix were computed on the documented imputed layer. Score ordering agrees broadly with the recorded stage labels; transitions remain model-based local evidence, and no endpoint was claimed without GPCCA analysis.

## Few-Shot Example 2: Missing Layer

**User request**

> Use `layer='imputed'` when it does not exist.

**Expected response**

> Stop and create or select a validated expression layer first. Silently substituting an unrelated layer would change the score's meaning without any record of the change.

## Few-Shot Example 3: Fate Overclaim

**User request**

> Label terminal cells directly from the CytoTRACE score.

**Expected response**

> CytoTRACE ranks developmental potential only. Endpoint labels require GPCCA macrostate and fate analysis in `cellrank_state_estimation` and `cellrank_fate_analysis`, supported by independent biological evidence.

## Troubleshooting

- **`KeyError` for the requested layer**: create the documented layer or choose an existing one explicitly.
- **Missing neighbor graph**: run `scanpy_build_neighbors` first.
- **Score contradicts known stages**: report the conflict; inspect depth, cell cycle, and layer provenance before interpreting transitions.
- **Non-finite score columns**: repair expression input; do not interpret the kernel.

## Final Answer Contract

Report the expression layer and provenance, aggregation and `n_genes` settings, written score keys with distribution checks, threshold scheme and direction parameters, transition diagnostics, projection basis, concordance with independent stage or marker evidence, sensitivity checks, and limitations. State that CytoTRACE is a developmental-potential proxy, not lineage tracing or a measured time point.

## Official Documentation

- CellRank meets CytoTRACE tutorial: https://cellrank.readthedocs.io/en/stable/notebooks/tutorials/kernels/400_cytotrace.html
- CytoTRACEKernel API: https://cellrank.readthedocs.io/en/stable/api/_autosummary/cellrank.kernels.CytoTRACEKernel.html
- CytoTRACE paper (Gulati et al., Science 2020): https://doi.org/10.1126/science.aax0249
- CellRank 2 paper (Weiler et al., Nature Methods 2024): https://doi.org/10.1038/s41592-024-02303-9
