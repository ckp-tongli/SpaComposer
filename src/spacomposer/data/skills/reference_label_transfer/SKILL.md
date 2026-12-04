---
name: reference_label_transfer
description: Transfer labels from an annotated reference to a comparable query with strict Scanpy Ingest or joint Harmony plus distance-weighted KNN, then validate coverage, confidence, and marker consistency. Use this skill when a fixed annotated reference is available. Do not use it for unsupervised annotation, ordinary batch integration, or when the reference does not cover the query biology.
when_to_use: Use for supervised query annotation from a documented reference with comparable features and preprocessing.
requires_toolsets: [scanpy_basic, scanpy_advanced]
---

# Reference Label Transfer

## Objective

Choose one transparent transfer method, write predicted labels and embeddings to the query, and report uncertainty without forcing novel states into known reference classes.

## Method Selection

| Condition | Choose | Reason |
|---|---|---|
| Reference already has PCA/neighbors and query/reference have identical ordered `var_names` | `scanpy_ingest` | Projects query into a fixed reference model; fast and transparent |
| Query/reference are comparably normalized but require a joint source-adjusted representation | `harmony_transfer_labels` | Builds joint HVGs, PCA, Harmony coordinates, then distance-weighted KNN |
| Gene order differs but can be aligned only by changing reference features | Stop and rebuild the reference model | Silent intersection invalidates fitted PCA loadings for Ingest |
| Reference lacks a query state | Stop or retain an explicit unknown state | Nearest-class assignment is not evidence that the state is present in the reference |

Do not chain Ingest and Harmony-KNN and treat them as independent evidence. Use them as alternatives or a declared sensitivity analysis.

## Input Contract

- Confirm that both objects use comparable normalization and gene identifiers.
- Confirm that the reference label column has no missing values and at least two classes.
- Record class sizes and inspect severe imbalance.
- Verify that reference labels have a documented biological source.
- Preserve pre-existing query columns unless `overwrite=True` is explicitly justified.

## Ingest Workflow

```python
query_state = scanpy_describe_adata(query_adata)
reference_state = scanpy_describe_adata(reference_adata)

same_ordered_features = (
    query_adata.n_vars == reference_adata.n_vars
    and query_adata.var_names.equals(reference_adata.var_names)
)
print({
    'same_ordered_features': same_ordered_features,
    'reference_label_counts': reference_adata.obs['cell_type'].value_counts().to_dict(),
    'reference_obsm': reference_state['obsm'],
    'reference_uns': reference_state['uns'],
})

ingest_report = scanpy_ingest(
    query_adata,
    reference_adata,
    obs_keys=['cell_type'],
    embedding_method='both',
    neighbors_key='',
    overwrite=False,
)
print(ingest_report)
```

Expected report fields:

- `n_query`, `n_reference`, and `n_vars`;
- `transferred_obs`;
- `embedding_methods`;
- `label_counts` for each transferred column;
- `stored_embeddings`, normally `X_pca` and `X_umap` in the query.

Ingest does not return a confidence score. Validate it through reference coverage, marker agreement, class proportions, and, when available, held-out known labels.

## Harmony-KNN Workflow

```python
harmony_report = harmony_transfer_labels(
    query_adata,
    reference_adata,
    label_key='cell_type',
    output_label_key='harmony_predicted_cell_type',
    embedding_key='X_pca_harmony_transfer',
    confidence_key='harmony_prediction_confidence',
    n_top_genes=2000,
    n_comps=30,
    n_neighbors=15,
    random_state=0,
    overwrite=False,
)
print(harmony_report)

confidence_by_label = query_adata.obs.groupby(
    'harmony_predicted_cell_type', observed=True
)['harmony_prediction_confidence'].agg(['count', 'mean', 'median', 'min'])
print(confidence_by_label)
```

Interpret these report fields:

- `n_common_genes`: must be at least 50; low overlap weakens transfer;
- `n_hvg` and `harmony_clusters`: record the actual joint model size;
- `n_classes` and `predicted_counts`: detect class collapse or implausible expansion;
- `mean_confidence`: a model diagnostic, not a calibrated biological probability;
- `stored`: use the exact query keys in plots and summaries.

## Validation Checklist

1. Confirm every transferred column and embedding has `query_adata.n_obs` rows.
2. Compare reference and predicted class distributions; investigate missing or dominant classes.
3. Check several positive and exclusion markers for each important predicted class.
4. Stratify predictions and confidence by query batch, sample, and condition.
5. Define an unknown/low-confidence rule from validation evidence, not an arbitrary universal threshold.
6. Preserve both raw predicted labels and confidence; do not delete uncertain observations to improve apparent performance.
7. State whether the query contains plausible states absent from the reference.

## Few-Shot Example 1: Ingest with an Exact Feature Match

**User request**

> Map cell-type labels from the annotated reference to a query processed with the same genes.

**Agent actions**

```python
assert query_adata.var_names.equals(reference_adata.var_names)
report = scanpy_ingest(
    query_adata,
    reference_adata,
    obs_keys=['cell_type'],
    embedding_method='both',
)
print(report)
print(query_adata.obs['cell_type'].value_counts())
```

**Illustrative report structure; replace values with actual output**

```text
n_query=5200
n_reference=18000
n_vars=16500
transferred_obs=['cell_type']
embedding_methods=['pca', 'umap']
label_counts.cell_type={T_cell: 2200, B_cell: 1200, Myeloid: 1500, NK: 300}
```

**Expected final-answer style**

> Ingest projected 5,200 query cells into the fixed 18,000-cell reference using 16,500 identically ordered genes. It transferred one label column and stored PCA and UMAP reference projections. The predicted distribution includes all four major reference classes. Marker checks supported the major classes, but Ingest provides no calibrated confidence, so rare or novel query states remain uncertain.

## Few-Shot Example 2: Harmony Confidence Requires Qualification

**User request**

> Transfer labels across platforms and report confidence.

**Agent actions**

Run `harmony_transfer_labels`, then inspect per-label confidence and marker agreement rather than reporting only the mean.

**Illustrative result**

```text
n_common_genes=14320
n_hvg=2000
n_classes=8
mean_confidence=0.82
predicted_counts={class_A: 4100, class_B: 760, class_C: 25, ...}
class_C median confidence=0.43
```

**Correct interpretation**

> The overall mean KNN confidence was 0.82, but class C had only 25 predictions and a median confidence of 0.43. I therefore retain those predictions as uncertain rather than claiming a confidently mapped rare type.

**Incorrect interpretation**

> Label transfer accuracy is 82%.

`mean_confidence` is not measured accuracy and must not be described as such.

## Failure Examples

### Mismatched Ingest features

```python
report = scanpy_ingest(query_adata[:, common], reference_adata[:, common], ['cell_type'])
```

Do not use this shortcut with a pre-fitted reference. Rebuild reference PCA/neighbors after aligning both objects, or choose a justified alternative.

### Destructive report assignment

```python
query_adata = harmony_transfer_labels(query_adata, reference_adata, 'cell_type')
```

This is wrong because the tool returns a report dictionary. Capture it in `harmony_report`.

## Final Answer Contract

Report reference provenance and class sizes, query/reference shapes, preprocessing comparability, method choice, feature overlap/order, all model parameters, predicted counts, confidence diagnostics when available, marker and batch checks, unknown-state policy, written query keys, and limitations. Never call confidence accuracy.

## Official Documentation

- Scanpy Ingest API: https://scanpy.scverse.org/en/stable/generated/scanpy.tl.ingest.html
- Scanpy Ingest tutorial: https://scanpy.scverse.org/en/stable/tutorials/basics/integrating-data-using-ingest.html
- Scanpy Harmony wrapper: https://scanpy.scverse.org/en/stable/generated/scanpy.external.pp.harmony_integrate.html
- Harmony Python implementation: https://github.com/slowkow/harmonypy
