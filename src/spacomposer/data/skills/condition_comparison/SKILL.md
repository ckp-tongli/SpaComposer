---
name: condition_comparison
description: Run sample-level differential expression with PyDESeq2 from bulk RNA-seq or independently aggregated pseudobulk raw counts, using an explicit design formula and tested-versus-reference contrast. Use this skill when AnnData observations are independent biological samples. Do not use individual cells as replicates, normalized expression as counts, or a confounded design.
when_to_use: Use for condition-associated gene-expression changes when every AnnData row is an independent biological sample and a raw integer count matrix is available.
requires_toolsets: [pydeseq2_bulk]
---

# Sample-Level Differential Expression with PyDESeq2

## Objective

Fit a negative-binomial sample-level model, test one declared contrast, store the complete result table with provenance, and report effect direction, uncertainty, replicate structure, and design limitations.

## Input Contract

- Require a sample-by-gene `AnnData`; each observation must be an independent biological replicate.
- For single-cell or spatial data, aggregate counts by biological sample and the declared cell type or region before using this skill.
- Read non-negative integer counts from `adata.layers['counts']` by default. Do not pass normalized, log-transformed, scaled, or imputed values.
- Require all variables in `design` to exist in `adata.obs` without missing values.
- Require both contrast levels to occur in the tested factor and retain biological replication in each level.
- Verify that condition is not perfectly confounded with batch, donor, slide, or another design term.
- Treat technical replicates from the same specimen as one biological unit unless the study design justifies a different model.

## Assignment Contract

`pydeseq2_differential_expression` mutates `adata.uns` and returns a bounded report:

```python
de_report = pydeseq2_differential_expression(
    pseudobulk,
    design='~ batch + condition',
    contrast=['condition', 'treated', 'control'],
)
```

Never replace the sample-level state with the report:

```python
pseudobulk = pydeseq2_differential_expression(
    pseudobulk,
    design='~ condition',
    contrast=['condition', 'treated', 'control'],
)  # WRONG: the returned object is a report, not AnnData
```

The full table remains at `pseudobulk.uns[key_added]['results']`.

## Parameter Decisions

| Parameter | Decision rule |
|---|---|
| `design` | Encode the scientific design and justified nuisance covariates; keep it estimable and no more complex than replication supports |
| `contrast` | Use exactly `[factor, tested_level, reference_level]`; positive log2 fold change means higher in tested than reference |
| `layer` | Point to raw integer counts; use an empty string only when `X` itself is the raw-count matrix |
| `min_total_count` | Filter genes with negligible evidence; retain `10` unless depth or assay scale justifies another documented value |
| `fit_type` | Start with `parametric`; use `mean` only when the dispersion trend requires it |
| `size_factors_fit_type` | Use `ratio` normally; consider `poscounts` for pervasive zeros and `iterative` only with a stated reason |
| `alpha` | Set the adjusted-p-value threshold before inspecting results, normally `0.05` |
| `lfc_shrink_coeff` | Supply only an exact fitted design coefficient; shrinkage changes effect estimates, not the contrast definition |
| `key_added` | Use a contrast-specific name so separate analyses cannot overwrite one another |
| `overwrite` | Keep `False`; authorize replacement only when intentionally reproducing the same analysis |

## Canonical Workflow

```python
print({
    'shape': pseudobulk.shape,
    'samples_per_condition': pseudobulk.obs['condition'].value_counts().to_dict(),
    'samples_per_batch_condition': pseudobulk.obs.groupby(
        ['batch', 'condition'], observed=True
    ).size().to_dict(),
    'count_layer': 'counts',
})

de_report = pydeseq2_differential_expression(
    pseudobulk,
    design='~ batch + condition',
    contrast=['condition', 'treated', 'control'],
    layer='counts',
    min_total_count=10,
    fit_type='parametric',
    size_factors_fit_type='ratio',
    alpha=0.05,
    n_cpus=1,
    key_added='deseq2_treated_vs_control',
    overwrite=False,
)
print(de_report)

de_table = pseudobulk.uns['deseq2_treated_vs_control']['results']
print(de_table[['baseMean', 'log2FoldChange', 'pvalue', 'padj']].head())
```

## Interpret the Report and Stored Table

- `n_samples` is the number of modeled biological units, not the number of cells contributing to pseudobulk.
- `n_tested_genes` is the number passing `min_total_count`.
- `n_significant` counts genes with non-missing `padj <= alpha`; it is not an effect-size threshold.
- `contrast` establishes direction. For `['condition', 'treated', 'control']`, positive `log2FoldChange` means treated is higher.
- `top_results` is only a bounded preview. Use the stored full result table for downstream filtering.
- `baseMean` summarizes normalized abundance; low-count genes usually have less stable effect estimates.
- `pvalue` is the raw Wald-test p-value and `padj` is multiple-testing adjusted. Do not silently treat missing `padj` values as significant or non-significant evidence.
- If shrinkage is requested, state the exact coefficient and describe the returned log2 fold changes as shrunk estimates.

## Validation Checklist

1. Confirm observations are independent samples and report samples per contrast level.
2. Confirm the selected matrix is finite, non-negative, integer-like raw counts.
3. Inspect library sizes and the number of retained genes; investigate extreme samples.
4. Verify every design term varies as intended and the design is not confounded or over-parameterized.
5. Confirm the requested contrast order before interpreting the sign.
6. Inspect the distribution of p-values, adjusted p-values, base means, and log2 fold changes rather than reporting only the top genes.
7. Check whether leading genes are driven by one sample, batch, cell-composition shift, or poor pseudobulk depth.
8. For cell-type pseudobulk, report the cell-count contribution per sample and exclude unsupported sample-cell-type combinations by a prespecified rule.
9. Separate statistical significance from biological importance; report effect magnitude and uncertainty together.

## Few-Shot Example 1: Replicated Pseudobulk Contrast

**User request**

> Compare treated and control macrophages while adjusting for sequencing batch.

**Agent actions**

```python
print(pseudobulk.obs.groupby(['condition', 'batch'], observed=True).size())
report = pydeseq2_differential_expression(
    pseudobulk,
    design='~ batch + condition',
    contrast=['condition', 'treated', 'control'],
    layer='counts',
    key_added='macrophage_treated_vs_control',
)
print(report)
```

**Illustrative output; replace values with actual output**

```text
n_samples=12
n_tested_genes=14820
n_significant=317
contrast=['condition', 'treated', 'control']
top_results=[{gene: CXCL10, log2FoldChange: 2.31, padj: 0.0004}]
top_results_returned=20
```

**Expected final-answer style**

> Twelve independent macrophage pseudobulk samples were modeled with batch and condition. The tested contrast was treated versus control, so positive effects indicate higher expression after treatment. There were 317 genes at adjusted p-value <= 0.05; `CXCL10` had a positive estimated effect. The full table is stored under `pseudobulk.uns['macrophage_treated_vs_control']`. Sample-level outlier and composition checks remain part of interpretation.

## Few-Shot Example 2: Cells Are Not Replicates

**User request**

> Run DESeq2 on 8,000 treated cells and 7,500 control cells from one donor per condition.

**Expected response**

> Do not run PyDESeq2 on individual cells. There is one independent donor per condition, so cell count does not provide condition-level replication. Aggregate for descriptive summaries or obtain additional independent donors before inferential testing.

## Few-Shot Example 3: Contrast Direction Error

**User request**

> I want control versus treated, but use `['condition', 'treated', 'control']`.

**Expected response**

> That contrast tests treated versus control. Reverse it to `['condition', 'control', 'treated']` if positive log2 fold changes must mean higher expression in control.

## Troubleshooting

- **Counts are non-integer**: locate the raw-count layer or stop; never round normalized expression into counts.
- **One condition occurs in only one sample**: report insufficient replication and do not fit an inferential model.
- **Condition equals batch**: the condition effect is not identifiable; redesign the comparison or report the confounding.
- **Many zeros prevent ratio size factors**: consider `size_factors_fit_type='poscounts'` and document the change.
- **Parametric dispersion fit is unsuitable**: retry with `fit_type='mean'` and report sensitivity.
- **Shrink coefficient fails**: inspect the fitted coefficient names and use the exact coefficient; do not guess from the contrast label.
- **Result key already exists**: use a new contrast-specific key or explicitly authorize overwrite.

## Final Answer Contract

Report the biological unit, sample counts per group, pseudobulk construction if applicable, count source, design, exact tested/reference contrast, gene filter, size-factor and dispersion settings, shrinkage status, tested and significant gene counts, leading effects with direction and adjusted p-values, stored result key, sample-level diagnostics, sensitivity checks, and limitations. Never describe cells as replicates or adjusted p-value alone as biological relevance.

## Official Documentation

- PyDESeq2 minimal workflow: https://pydeseq2.readthedocs.io/en/latest/auto_examples/plot_minimal_pydeseq2_pipeline.html
- `DeseqDataSet` API: https://pydeseq2.readthedocs.io/en/latest/api/docstrings/pydeseq2.dds.DeseqDataSet.html
- `DeseqStats` API: https://pydeseq2.readthedocs.io/en/latest/api/docstrings/pydeseq2.ds.DeseqStats.html
- scverse PyDESeq2 repository: https://github.com/scverse/PyDESeq2
