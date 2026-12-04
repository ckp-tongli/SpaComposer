---
name: gene_signature_scoring
description: Score a documented gene signature in each cell or spatial observation with Scanpy expression-matched control genes, audit gene matching, inspect score distributions, and summarize results at the biological-sample level. Use this skill for explicit unweighted gene sets. Do not use it for weighted pathway networks, raw-count expression, or causal pathway claims.
when_to_use: Use when the user supplies or names a traceable gene set and requests a relative per-observation signature score.
requires_toolsets: [scanpy_basic, scanpy_advanced]
---

# Scanpy Gene-Signature Scoring

## Objective

Compute a relative signature score using expression-matched control genes, store it in `adata.obs`, and report gene coverage, score variation, confounding, and sample-level evidence.

## Input Contract

- Use normalized/log1p expression from exactly one of `X`, `raw`, or a named layer.
- Require a non-empty gene list with source, organism, identifier type, and direction.
- Split mixed up- and down-regulated genes into separate scores unless a signed combination rule was defined before analysis.
- Use case-sensitive matching by default. Use case-insensitive matching only when it is one-to-one and biologically appropriate.
- Require independent sample identifiers before making condition-level statistical claims.

## Assignment Contract

`scanpy_score_genes` mutates one `obs` column and returns a report dictionary:

```python
score_report = scanpy_score_genes(adata, gene_list=genes, score_name='ifn_score')
```

Never replace `adata` with the report:

```python
adata = scanpy_score_genes(adata, gene_list=genes)  # WRONG
```

## Parameter Decisions

| Parameter | Decision rule |
|---|---|
| `ctrl_size` | Use enough control genes per expression bin for a stable background; compare a nearby value for small signatures |
| `n_bins` | Retain 25 unless dataset size or expression sparsity gives a reason to change it |
| `ctrl_as_ref` | Keep `False` to match the wrapper's Scanpy 2.0-oriented default unless reproducing another specified workflow |
| `use_raw` | Use only when `adata.raw` exists and its normalization semantics are documented |
| `layer` | Use a named normalized layer; never combine with `use_raw=True` |
| `case_sensitive` | Keep `True` unless case conversion is verified unambiguous |
| `random_state` | Fix and report, normally `0` |
| `overwrite` | Keep `False`; use a new score name for sensitivity analyses |

## Canonical Workflow

```python
state = scanpy_describe_adata(adata)
signature = list(dict.fromkeys(signature))
print({
    'n_requested': len(signature),
    'expression_source': 'X',
    'layers': state['layers'],
})

score_report = scanpy_score_genes(
    adata,
    gene_list=signature,
    score_name='ifn_response_score',
    ctrl_size=50,
    n_bins=25,
    ctrl_as_ref=False,
    use_raw=False,
    layer='',
    case_sensitive=True,
    random_state=0,
    overwrite=False,
)
print(score_report)

score_by_sample = adata.obs.groupby(
    ['sample', 'condition'], observed=True
)['ifn_response_score'].agg(['count', 'mean', 'median', 'std'])
print(score_by_sample)
```

## Interpret the Returned Report

Read every field:

- `n_requested`: unique requested genes after de-duplication;
- `n_matched`: genes actually used;
- `matched_genes`: audit identifier correctness and biological coverage;
- `missing_genes`: report missing genes rather than hiding them;
- `score_summary`: require a finite, non-constant distribution;
- `parameters`: reproduce the exact background construction;
- `stored_at`: use the exact `obs` key in downstream summaries.

Calculate and report `n_matched / n_requested`. Stop if no genes match. Treat low coverage as a failed or weak signature rather than lowering standards silently.

## Validation Checklist

1. Confirm the score column exists and has one finite value per observation.
2. Confirm the score has non-zero variance.
3. Compare the score with total counts, detected genes, mitochondrial fraction, batch, and cell type.
4. For spatial data, inspect whether score patterns follow tissue edges or library-size gradients.
5. For condition comparisons, summarize within each independent sample before comparing conditions.
6. Re-score with a nearby `ctrl_size` or seed when the gene set is small; report whether the direction is stable.
7. Describe the score as relative enrichment against matched controls, not absolute pathway activity.

## Few-Shot Example 1: Interferon-Response Signature

**User request**

> Score the interferon-response signature `IFIT1, IFIT2, IFIT3, ISG15, MX1, OAS1` and compare treated and control samples.

**Agent actions**

```python
ifn_genes = ['IFIT1', 'IFIT2', 'IFIT3', 'ISG15', 'MX1', 'OAS1']
report = scanpy_score_genes(
    adata,
    gene_list=ifn_genes,
    score_name='ifn6_score',
    ctrl_size=50,
    n_bins=25,
    random_state=0,
)
print(report)
print(adata.obs.groupby(['sample', 'condition'], observed=True)['ifn6_score'].median())
```

**Illustrative report structure; replace values with actual output**

```text
n_requested=6
n_matched=5
missing_genes=['OAS1']
score_summary={mean: 0.18, std: 0.31, min: -0.42, max: 1.76}
sample medians={control_1: 0.02, control_2: 0.05, treated_1: 0.61, treated_2: 0.55}
```

**Expected final-answer style**

> Five of six requested genes matched the expression matrix; `OAS1` was absent. The score was variable rather than constant. Both treated samples had higher median scores than both controls, supporting a consistent relative interferon-signature increase. The score is relative to expression-matched controls and is not a direct measurement of pathway activity.

## Few-Shot Example 2: Identifier Mismatch

**User request**

> Score a human-symbol gene list in an Ensembl-indexed object.

**Agent action**

```python
state = scanpy_describe_adata(adata)
print(list(adata.var_names[:10]))
```

If none of the symbols match, do not call with `case_sensitive=False`; case conversion cannot map symbols to Ensembl IDs.

**Expected final-answer style**

> I did not compute the score because the signature uses human gene symbols while the object uses Ensembl identifiers. An explicit one-to-one identifier mapping is required before scoring.

## Few-Shot Example 3: Avoid Cell-Level Pseudoreplication

**User request**

> There are 10,000 treated cells and 10,000 control cells from one donor each. Is the score significantly different?

**Expected response**

> I can describe the two donors' score distributions, but I cannot perform a valid condition-level significance test because there is one independent donor per condition. Cells are not biological replicates.

## Troubleshooting

- **No genes match**: fix organism or identifier mapping; do not use case-insensitive matching as a substitute.
- **Case-insensitive match is ambiguous**: require explicit identifiers.
- **Score already exists**: use a versioned score name or explicitly authorize overwrite.
- **Score is nearly constant**: do not interpret group differences; inspect detection and control construction.
- **Score tracks total counts**: report technical confounding and reconsider the expression source or signature.

## Final Answer Contract

Report signature source, organism, direction, requested/matched/missing genes, coverage fraction, expression source, all control parameters and seed, score distribution, sample-level summaries, technical and biological confounder checks, sensitivity results, stored key, plots, and limitations.

## Official Documentation

- Scanpy `score_genes`: https://scanpy.scverse.org/en/stable/generated/scanpy.tl.score_genes.html
- Scanpy usage principles: https://scanpy.scverse.org/en/stable/tutorials/index.html
