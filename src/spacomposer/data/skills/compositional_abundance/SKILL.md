---
name: compositional_abundance
description: Test condition-associated cell-type composition changes with pertpy's scCODA implementation by aggregating cell-level annotations to independent sample-by-cell-type counts, selecting an explicit stable reference, fitting a Bayesian Dirichlet-multinomial model, and interpreting credible relative effects. Use this skill for replicated compositional comparisons, not gene-expression differential analysis or unreplicated cell counts.
when_to_use: Use when cell-level AnnData contains reliable sample, cell-type, and sample-constant covariate annotations and the question concerns relative cell-type abundance across independent samples.
requires_toolsets: [sccoda_composition]
---

# Differential Cell-Type Composition with scCODA

## Objective

Model sample-level cell-type counts as a composition, estimate covariate effects relative to a declared reference cell type, store posterior summaries and counts, and report reference sensitivity and sampling diagnostics.

## Input Contract

- Require cell-level `AnnData` with one biological `sample_key`, one trusted `cell_type_key`, and all model covariates in `adata.obs`.
- Require independent biological samples; cells from one sample are repeated observations contributing to one composition, not replicates.
- Require at least four samples because the wrapper enforces that minimum; scientific inference usually requires more and replication within every compared condition.
- Require at least two cell types and enough cells per sample to estimate a composition.
- Require each value in `covariate_keys` to be constant within a sample.
- Use a formula supported by the pertpy/scCODA design interface, such as `condition` or `condition + batch`.
- Choose a reference cell type that is prevalent and expected to be stable. Automatic selection is a starting point, not proof of stability.
- Do not use a compositional result to claim absolute expansion or depletion without orthogonal absolute-count information.

## Assignment Contract

The tool mutates `adata.uns` and returns a bounded report:

```python
coda_report = sccoda_compositional_analysis(
    adata,
    sample_key='sample',
    cell_type_key='cell_type',
    covariate_keys=['condition', 'batch'],
    formula='condition + batch',
)
```

Never assign the report back to `adata`:

```python
adata = sccoda_compositional_analysis(
    adata,
    sample_key='sample',
    cell_type_key='cell_type',
    covariate_keys=['condition'],
    formula='condition',
)  # WRONG: the returned object is a report, not AnnData
```

The complete sample counts, effects, intercept, parameters, and diagnostics remain under `adata.uns[key_added]`.

## Parameter Decisions

| Parameter | Decision rule |
|---|---|
| `sample_key` | Identify independent specimens, donors, animals, or experimental units |
| `cell_type_key` | Use a biologically validated annotation at a resolution supported across samples |
| `covariate_keys` | Include every formula variable and confirm it is sample-constant |
| `formula` | Encode the primary condition plus justified nuisance covariates without confounding |
| `reference_cell_type` | Prefer a stable, prevalent type; compare with another plausible reference when conclusions matter |
| `automatic_reference_absence_threshold` | Control how often automatic-reference candidates may be absent; retain `0.05` unless sparsity justifies a documented change |
| `num_samples` | Use enough retained posterior draws for inference; fewer than 500 triggers a smoke-test warning |
| `num_warmup` | Use enough adaptation draws and inspect diagnostics; do not reduce only to save time in a final analysis |
| `rng_key` | Fix and report for reproducibility; compare seeds when posterior conclusions are marginal |
| `key_added` | Use a formula/reference-specific name for parallel sensitivity analyses |

## Canonical Workflow

```python
sample_design = adata.obs[
    ['sample', 'condition', 'batch']
].drop_duplicates()
print(sample_design.groupby('condition', observed=True).size())

cells_per_sample_type = adata.obs.groupby(
    ['sample', 'cell_type'], observed=True
).size().unstack(fill_value=0)
print(cells_per_sample_type)

coda_report = sccoda_compositional_analysis(
    adata,
    sample_key='sample',
    cell_type_key='cell_type',
    covariate_keys=['condition', 'batch'],
    formula='condition + batch',
    reference_cell_type='T_cell',
    num_samples=2000,
    num_warmup=1000,
    rng_key=0,
    key_added='sccoda_condition_batch_ref_T',
    overwrite=False,
)
print(coda_report)

stored = adata.uns['sccoda_condition_batch_ref_T']
print(stored['effects'])
print(stored['parameters'])
```

## Interpret the Report

- `n_samples` counts independent compositions after aggregation.
- `n_cell_types` is the modeled composition dimension.
- `reference_cell_type` defines the denominator for all relative effects and must appear in the final answer.
- `acceptance_rate` is one sampling diagnostic, not a complete convergence guarantee.
- `effect_tables` identifies stored posterior summaries for design effects.
- `effect_preview` is bounded and may include `Final Parameter`, `Expected Sample`, and `Inclusion probability`. Read the complete stored tables before reporting all affected types.
- A positive final parameter means a positive relative association with the covariate under the model and coding used; a negative parameter means a negative relative association.
- The reference has no independently estimated effect because it anchors the log-ratio representation.
- `inference_warning` means the run is a smoke test and must not be presented as final scientific inference.

## Validation Checklist

1. Report the number of independent samples per condition and covariate combination.
2. Confirm covariates are constant within samples and the formula is identifiable.
3. Inspect sample-by-cell-type counts, zero fractions, and total cells per sample.
4. Verify that annotation quality and cell-capture protocol are comparable across conditions.
5. Justify the reference using prevalence and expected stability; rerun with another plausible reference when key conclusions depend on it.
6. Inspect acceptance rate and available posterior diagnostics; rerun with adequate warmup/draws if sampling is unstable.
7. Compare seeds for borderline effects.
8. Distinguish credible nonzero relative effects from small posterior shifts without sufficient evidence.
9. State that a relative increase can result from changes in other cell types; require absolute counts or orthogonal assays for absolute abundance claims.

## Few-Shot Example 1: Treatment Composition with a Stable Reference

**User request**

> Test whether treatment changes immune-cell composition across 16 donors.

**Agent actions**

```python
print(adata.obs[['donor', 'treatment']].drop_duplicates()['treatment'].value_counts())
report = sccoda_compositional_analysis(
    adata,
    sample_key='donor',
    cell_type_key='cell_type',
    covariate_keys=['treatment'],
    formula='treatment',
    reference_cell_type='T_cell',
    num_samples=2000,
    num_warmup=1000,
    rng_key=0,
    key_added='sccoda_treatment_ref_T',
)
print(report)
```

**Illustrative output; replace values with actual output**

```text
n_samples=16
n_cell_types=8
reference_cell_type=T_cell
acceptance_rate=0.91
effect_preview=[{effect: effect_df_treatment[T.treated], cell_type: Monocyte,
                 Final Parameter: 0.74, Inclusion probability: 0.98}]
effect_preview_rows=8
```

**Expected final-answer style**

> scCODA modeled 16 donor-level compositions using `T_cell` as the reference. The treatment coefficient for monocytes was positive and retained in the posterior effect table, supporting a relative increase versus the reference composition. This is not evidence of an absolute monocyte expansion. Results and sample counts are stored under `adata.uns['sccoda_treatment_ref_T']`.

## Few-Shot Example 2: Covariate Varies Within Sample

**User request**

> Use `stimulation` as a covariate even though cells from one sample contain both stimulated and unstimulated labels.

**Expected response**

> Stop. scCODA models one composition per independent sample, and every modeled covariate must be constant within that sample. Redefine the experimental unit only if the stimulated and unstimulated aliquots are genuinely independent sample-level units with appropriate pairing represented in the design.

## Few-Shot Example 3: Reference Sensitivity

**User request**

> Automatic reference selection and a B-cell reference give different signs.

**Expected response**

> Report the result as reference-sensitive. Inspect absence rates and biological stability of both candidates, then avoid an unconditional abundance claim. The sign describes a log-ratio relative to the selected reference, so changing the denominator can change the estimate.

## Troubleshooting

- **Fewer than four samples**: do not run the wrapper; report insufficient sample-level replication.
- **Covariate is not sample-constant**: fix the experimental-unit annotation or formula.
- **Reference is absent in several samples**: select a more prevalent reference or use automatic selection and report the limitation.
- **Many rare cell types**: validate or merge annotation levels using a prespecified biological rule; do not merge solely to obtain significance.
- **Short-run warning appears**: treat the result as a software smoke test and rerun with adequate sampling.
- **Acceptance or posterior diagnostics are poor**: increase warmup/draws, inspect design and sparsity, and compare seeds.
- **Result key exists**: use a new reference/formula-specific key rather than silently overwriting.

## Final Answer Contract

Report the biological sample definition, samples per condition, cell-type resolution, formula and covariates, reference cell type and justification, sample count/zero diagnostics, NUTS warmup/draws/seed, acceptance and available convergence diagnostics, credible effect tables with direction, reference-sensitivity analysis, stored key, and limitations. Use "relative composition" language and never convert a log-ratio association into an absolute abundance claim.

## Official Documentation

- pertpy scCODA tutorial: https://pertpy.readthedocs.io/en/latest/tutorials/notebooks/sccoda.html
- `pertpy.tools.Sccoda` API: https://pertpy.readthedocs.io/en/latest/api/tools/pertpy.tools.Sccoda.html
- scverse pertpy repository: https://github.com/scverse/pertpy
- pertpy tutorial notebooks: https://github.com/scverse/pertpy-tutorials
