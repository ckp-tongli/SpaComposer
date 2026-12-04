---
name: scrna_basic
description: Load, inspect, quality-control, filter, normalize, and select highly variable genes from single-cell or spatial expression data with Scanpy. Use this skill when the input is raw or near-raw h5ad, 10x HDF5, or 10x Matrix Market data that must be prepared for downstream analysis. Do not use it to cluster cells, transfer labels, correct batches, or re-normalize an object that already records log1p processing.
when_to_use: Use for raw or near-raw expression preprocessing; reuse validated existing preprocessing when the object is already normalized.
requires_toolsets: [scanpy_basic]
---

# Scanpy Quality Control and Preprocessing

## Objective

Produce a non-empty, auditable `AnnData` with:

- dataset-specific cell and gene QC applied;
- raw counts preserved in a named layer;
- normalized and log1p-transformed expression in `X`;
- a reproducible highly-variable-gene mask;
- an explicit saved artifact when the user requests persistence.

Do not cluster, annotate, integrate batches, or infer biological differences in this skill.

## Inputs and Outputs

| Item | Required state | Output |
|---|---|---|
| Input file | `.h5ad`, 10x `.h5`, or 10x Matrix Market directory | `AnnData` from `scanpy_load_data` |
| Expression | Non-negative raw counts in `X` before normalization | Counts preserved in `adata.layers['counts']`; normalized log1p values in `adata.X` |
| QC report | Raw-count `AnnData` | `DataFrame` from `scanpy_calculate_qc`; QC columns also added to `obs` and `var` |
| Filtered state | QC columns present | New filtered `AnnData` from `scanpy_filter_qc` |
| HVG state | Normalized `X` and, for Seurat v3, a raw-count layer | `adata.var['highly_variable']` and method-specific columns |
| Artifact | Processed `AnnData` and an explicit `.h5ad` path | Absolute path returned by `scanpy_save_h5ad` |

## Mandatory Assignment Rules

Follow the WorkAgent return contract exactly:

```python
adata = scanpy_load_data(input_path)              # state: replace/capture as AnnData
structure = scanpy_describe_adata(adata)          # report: never assign to adata
qc_df = scanpy_calculate_qc(adata)                 # report: mutates QC columns, returns DataFrame
adata_qc = scanpy_filter_qc(adata, min_genes=200) # state: returns a filtered copy
adata_qc = scanpy_normalize_log1p(adata_qc)        # state: replace
qc_figure = scanpy_plot_qc(adata)                  # figure: capture separately
artifact_path = scanpy_save_h5ad(adata_qc, output_path)  # artifact: capture path
```

Never do either of the following:

```python
adata = scanpy_calculate_qc(adata)  # WRONG: replaces AnnData with a DataFrame
adata = scanpy_plot_qc(adata)       # WRONG: replaces AnnData with a Figure
```

## Decision Tree

### 1. Determine whether preprocessing is needed

1. Call `scanpy_describe_adata` before any transform.
2. If `adata.uns` already contains `log1p` or `workagent_normalization`, do not call `scanpy_normalize_log1p` again.
3. If a documented raw-count layer exists but `X` is normalized, do not pretend `X` contains raw counts. State the mismatch and select a workflow that preserves the documented source.
4. If the expression source cannot be established, stop before filtering or normalization.

### 2. Select species-specific QC annotations

- Use `mitochondrial_prefix='MT-'` only after confirming human-style symbols in `var_names`.
- Use `mitochondrial_prefix='Mt-'` only after confirming mouse-style symbols.
- Change ribosomal prefixes or disable the hemoglobin regex only when the gene identifier system requires it.
- Treat zero detected mitochondrial genes as a schema warning, not evidence of perfect cell quality.

### 3. Select QC thresholds from the observed distributions

Inspect quantiles by sample when a sample column exists. Choose thresholds from the current platform and tissue. Do not copy PBMC thresholds into spatial spots or nuclei.

```python
qc_quantiles = qc_df[
    ['total_counts', 'n_genes_by_counts', 'pct_counts_mt']
].quantile([0.01, 0.5, 0.99])
print(qc_quantiles)
```

Use `max_genes=0` or `max_pct_mito=0` to disable an unsupported upper threshold. If filtering removes all observations or variables, stop and revise the biological justification once; do not repeatedly relax thresholds merely to make the tool run.

### 4. Select an HVG method

- Use `flavor='seurat'` or `flavor='cell_ranger'` on log-normalized `X`.
- Use `flavor='seurat_v3'` or `flavor='seurat_v3_paper'` only with raw counts in `counts_layer`.
- Pass `batch_key` when batches should contribute separately to feature selection.
- Record the actual number of selected genes; the tool caps `n_top_genes` at `n_vars`.

## Canonical Workflow

```python
adata = scanpy_load_data(
    file_path=input_path,
    file_format='auto',
    gex_only=True,
)
before = scanpy_describe_adata(adata)

qc_df = scanpy_calculate_qc(
    adata,
    mitochondrial_prefix='MT-',
    ribosomal_prefixes=['RPS', 'RPL'],
    hemoglobin_regex='^HB[^(P)]',
)
qc_figure = scanpy_plot_qc(
    adata,
    metrics=['n_genes_by_counts', 'total_counts', 'pct_counts_mt'],
)

# Set these values only after inspecting qc_df, preferably by sample.
adata_qc = scanpy_filter_qc(
    adata,
    min_genes=200,
    min_cells=3,
    max_pct_mito=20.0,
    max_genes=0,
)
after_filter = scanpy_describe_adata(adata_qc)

adata_qc = scanpy_normalize_log1p(
    adata_qc,
    target_sum=10000.0,
    counts_layer='counts',
)
adata_qc = scanpy_select_hvg(
    adata_qc,
    n_top_genes=2000,
    flavor='seurat',
    batch_key='',
    counts_layer='counts',
)
after_preprocessing = scanpy_describe_adata(adata_qc)
print({'n_hvg': int(adata_qc.var['highly_variable'].sum())})
```

## Result Validation

Do not continue until all applicable checks pass:

1. Confirm `after_filter['n_obs'] > 0` and `after_filter['n_vars'] > 0`.
2. Compute and report the retained-cell and retained-gene fractions from the two structure reports.
3. Confirm every required biological sample retains observations.
4. Confirm `counts` exists after normalization and `log1p` or `workagent_normalization` exists in `uns`.
5. Confirm `adata_qc.var['highly_variable']` exists and selects at least two genes.
6. Confirm the processed matrix contains finite values.
7. Record `adata_qc.uns['workagent_qc_filter']` and `adata_qc.uns['workagent_normalization']` rather than reconstructing parameters from memory.

## Few-Shot Example 1: Raw Human 10x Data

**User request**

> Load `PBMC_filtered_feature_bc_matrix.h5`, perform QC and normalization, retain raw counts, and prepare 2,000 HVGs.

**Agent actions**

```python
adata = scanpy_load_data('PBMC_filtered_feature_bc_matrix.h5', file_format='10x_h5')
before = scanpy_describe_adata(adata)
qc_df = scanpy_calculate_qc(adata, mitochondrial_prefix='MT-')
print(qc_df.quantile([0.01, 0.5, 0.99]).to_dict())
```

After reading the returned distribution, choose and state the thresholds:

```python
adata_qc = scanpy_filter_qc(
    adata,
    min_genes=250,
    min_cells=3,
    max_pct_mito=15.0,
    max_genes=6000,
)
adata_qc = scanpy_normalize_log1p(adata_qc, target_sum=10000, counts_layer='counts')
adata_qc = scanpy_select_hvg(adata_qc, n_top_genes=2000, flavor='seurat')
after = scanpy_describe_adata(adata_qc)
print({
    'before_shape': [before['n_obs'], before['n_vars']],
    'after_shape': [after['n_obs'], after['n_vars']],
    'n_hvg': int(adata_qc.var['highly_variable'].sum()),
    'qc_filter': adata_qc.uns['workagent_qc_filter'],
    'normalization': adata_qc.uns['workagent_normalization'],
})
```

**Illustrative result shape; never copy these values without observing them**

```text
before_shape=[12000, 22000]
after_shape=[10840, 19850]
n_hvg=2000
qc_filter={min_genes: 250, min_cells: 3, max_pct_mito: 15.0, max_genes: 6000}
normalization={method: normalize_total_log1p, target_sum: 10000, counts_layer: counts}
```

**Expected final-answer style**

> Loaded 12,000 cells and 22,000 genes from the 10x HDF5 file. Thresholds were chosen from the observed QC tails: 250-6,000 detected genes and at most 15% mitochondrial counts. The filtered object retains 10,840 cells (90.3%) and 19,850 genes. Raw counts are preserved in `layers['counts']`; `X` contains CP10k log1p expression. The Seurat workflow selected 2,000 HVGs. These values describe preprocessing, not biological enrichment.

## Few-Shot Example 2: Already-Normalized h5ad

**User request**

> Normalize this processed h5ad and continue.

**Agent actions**

```python
adata = scanpy_load_data('processed.h5ad')
state = scanpy_describe_adata(adata)
print({
    'uns_has_log1p': 'log1p' in adata.uns,
    'normalization_record': adata.uns.get('workagent_normalization'),
    'layers': state['layers'],
})
```

If normalization is already recorded, do not call `scanpy_normalize_log1p`.

**Expected final-answer style**

> The object already records log1p normalization, so I did not normalize it again. I preserved the existing expression state and will only reuse it after confirming the documented count layer and preprocessing provenance.

## Troubleshooting

- **`QC columns missing`**: call `scanpy_calculate_qc` before `scanpy_filter_qc`.
- **All cells or genes removed**: inspect QC distributions and sample-specific retention; revise one justified threshold set.
- **`adata already records log1p`**: stop; do not normalize twice.
- **Seurat v3 requests a missing counts layer**: preserve raw counts first or use a normalized-data HVG flavor.
- **Mitochondrial fraction is uniformly zero**: verify gene identifiers and prefix; disable that threshold if the source omitted mitochondrial genes.

## Final Answer Contract

Report the input path and format, expression source, before/after shape, per-sample retention, QC distributions and chosen thresholds, count layer, normalization method, HVG flavor and count, warnings, all written keys, and artifact path. Derive every number from tool output or the current `AnnData`.

## Official Documentation

- Scanpy preprocessing API: https://scanpy.scverse.org/en/stable/api/preprocessing.html
- Scanpy preprocessing and clustering tutorial: https://scanpy.scverse.org/en/stable/tutorials/basics/clustering.html
- AnnData structure: https://anndata.readthedocs.io/en/stable/generated/anndata.AnnData.html
