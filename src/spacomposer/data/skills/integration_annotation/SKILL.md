---
name: integration_annotation
description: Build and validate a batch-balanced BBKNN neighbor graph from an existing representation without modifying the expression matrix. Use this skill when a merged, normalized AnnData contains identifiable technical batches and downstream UMAP or Leiden analysis needs a named batch-balanced graph. Do not use it when batch is fully confounded with condition, when the task is reference label transfer, or when the user expects corrected expression values.
when_to_use: Use for BBKNN graph integration of identifiable technical batches on a precomputed representation.
requires_toolsets: [scanpy_basic, scanpy_advanced]
---

# BBKNN Batch-Balanced Graph Integration

## Objective

Construct a named BBKNN graph that samples neighbors within each technical batch, then evaluate both batch mixing and biological signal preservation. Keep `adata.X` unchanged. Use the graph for UMAP and Leiden by passing the exact `neighbors_key`.

## Inputs and Outputs

| Item | Requirement or result |
|---|---|
| Input state | One normalized/log1p `AnnData` containing all batches |
| Batch variable | Non-missing `obs[batch_key]` with at least two technical batches |
| Representation | Existing `obsm[use_rep]`, normally `X_pca` |
| Report | `dict` returned by `scanpy_bbknn` |
| Persistent graph | `uns[key_added]`, `obsp[key_added + '_connectivities']`, and `obsp[key_added + '_distances']` |
| Expression | `adata.X` remains unchanged |

## Hard Stop Conditions

Stop before calling BBKNN when any condition holds:

- batch is identical to disease, treatment, genotype, time, or another target biological variable;
- a batch contains no biological overlap with the other batches;
- `use_rep` is missing or was computed separately within each batch;
- any batch has `<= neighbors_within_batch` observations;
- the user asks for a corrected count or expression matrix, which this tool does not produce.

## Decision Tree

1. Cross-tabulate batch against condition, sample, and any known cell labels.
2. If the design is fully confounded, do not integrate. Report that the technical and biological effects are not identifiable.
3. If a common representation exists, use `scanpy_bbknn`.
4. If the task maps a query onto an annotated reference, use `reference_label_transfer` instead.
5. If BBKNN succeeds, use its named graph for all downstream graph operations.

## Canonical Workflow

```python
state_before = scanpy_describe_adata(adata)
print(adata.obs.groupby(['batch', 'condition'], observed=True).size())
print(adata.obs['batch'].value_counts())

bbknn_report = scanpy_bbknn(
    adata,
    batch_key='batch',
    use_rep='X_pca',
    key_added='bbknn',
    n_pcs=40,
    neighbors_within_batch=3,
    trim=0,
    metric='euclidean',
    random_state=0,
    overwrite=False,
)
print(bbknn_report)

adata = scanpy_run_umap(
    adata,
    neighbors_key='bbknn',
    min_dist=0.5,
    spread=1.0,
    random_state=0,
)
adata = scanpy_run_leiden(
    adata,
    resolution=1.0,
    key_added='leiden_bbknn_r10',
    neighbors_key='bbknn',
    random_state=0,
)

batch_figure = scanpy_plot_embedding(
    adata,
    basis='umap',
    colors=['batch', 'condition', 'leiden_bbknn_r10'],
    point_size=8.0,
)
```

Capture `bbknn_report`; never assign it to `adata`:

```python
adata = scanpy_bbknn(adata, batch_key='batch')  # WRONG: report replaces AnnData
```

## Interpret the Returned Report

Read and report these fields:

- `n_batches` and `batch_counts`: verify the expected batches and severe imbalance;
- `use_rep` and `n_pcs`: verify the intended representation and actual dimensions;
- `neighbors_within_batch`: report the per-batch neighborhood contribution;
- `graph_shape`: require `[n_obs, n_obs]`;
- `nonzero_entries`: require a non-empty graph;
- `stored`: use these exact keys in downstream calls.

Do not infer integration quality from `status='ok'`. It only confirms successful graph construction.

## Biological Validation

Evaluate both sides of integration:

1. **Technical mixing**: inspect batch composition within known shared cell populations.
2. **Biological conservation**: inspect known markers, labels, condition structure, and rare populations.
3. **Graph sensitivity**: compare a small number of `neighbors_within_batch` or `n_pcs` settings when conclusions change materially.
4. **No expression correction claim**: confirm that conclusions based on expression use the original normalized matrix, not graph coordinates.

## Few-Shot Example 1: Valid Technical-Batch Integration

**User request**

> Integrate three sequencing runs with BBKNN and cluster the result.

**Agent actions**

```python
print(adata.obs.groupby(['sequencing_run', 'cell_type'], observed=True).size().unstack(fill_value=0))
report = scanpy_bbknn(
    adata,
    batch_key='sequencing_run',
    use_rep='X_pca',
    key_added='bbknn_run',
    n_pcs=40,
    neighbors_within_batch=3,
    random_state=0,
)
print(report)
```

**Illustrative report structure; replace values with actual output**

```text
n_batches=3
batch_counts={run1: 4100, run2: 3900, run3: 4200}
use_rep=X_pca
n_pcs=40
neighbors_within_batch=3
graph_shape=[12200, 12200]
nonzero_entries=241806
stored.connectivities=adata.obsp['bbknn_run_connectivities']
```

**Expected final-answer style**

> BBKNN constructed a 12,200-by-12,200 graph from 40 PCs, selecting three neighbors per sequencing run. All three runs contained the major reference cell populations. The graph is stored under `bbknn_run`; downstream UMAP and Leiden used that named graph. Shared cell populations mixed across runs while their marker programs remained distinct. `adata.X` was not modified, so this is graph integration rather than corrected expression.

## Few-Shot Example 2: Confounded Design

**User request**

> Remove batch effects where all controls are in batch A and all treated samples are in batch B.

**Agent action**

```python
design = adata.obs.groupby(['batch', 'condition'], observed=True).size().unstack(fill_value=0)
print(design)
```

If the table shows complete confounding, do not call `scanpy_bbknn`.

**Expected final-answer style**

> I did not perform batch integration because batch and treatment are completely confounded. A method that mixes these batches cannot distinguish technical variation from the treatment effect and could remove the biological signal of interest.

## Troubleshooting

- **Representation missing**: run PCA on the combined preprocessed object or use the exact existing representation key.
- **Smallest batch too small**: reduce `neighbors_within_batch` only if the smaller value remains scientifically useful; otherwise stop.
- **Output key already exists**: inspect and reuse it, or choose a new key; set `overwrite=True` only with explicit intent.
- **UMAP ignores BBKNN**: pass `neighbors_key=key_added` to both `scanpy_run_umap` and `scanpy_run_leiden`.
- **Biological types overmix**: treat the integration as failed or overcorrected; do not report visual mixing alone as success.

## Final Answer Contract

Report the design cross-tabulation, batch counts, identifiability decision, input representation, BBKNN parameters, graph shape and keys, downstream graph key, technical-mixing evidence, biological-conservation evidence, sensitivity checks, and the explicit statement that `X` was unchanged.

## Official Documentation

- Scanpy ingest and BBKNN tutorial: https://scanpy.scverse.org/en/stable/tutorials/basics/integrating-data-using-ingest.html
- Scanpy BBKNN API: https://scanpy.scverse.org/en/stable/generated/scanpy.external.pp.bbknn.html
- BBKNN repository: https://github.com/Teichlab/bbknn
