---
name: totalvi_rna_protein
description: Validate, train, export, and interpret a scvi-tools totalVI model for fully paired RNA UMI and antibody-derived protein count data in MuData, including joint latent representations, bounded denoised outputs, protein foreground probabilities, and Bayesian RNA/protein differential expression. Use this skill for CITE-seq-like paired measurements. Do not use unpaired modalities, normalized model inputs, or cell-level groups as biological replicates.
when_to_use: Use when every observation has aligned nonzero raw RNA and protein counts and the analysis requires a joint totalVI latent model or model-based RNA/protein outputs.
requires_toolsets: [scvi_multimodal]
---

# totalVI RNA-Protein Modeling

## Objective

Validate a strictly paired RNA-protein `MuData`, train one reproducible totalVI model, save the model and H5MU state, optionally export a bounded set of decoded values, and perform clearly scoped Bayesian differential analysis.

## Input Contract

- Require `mdata.mod['rna']` and `mdata.mod['protein']`, or explicitly pass alternative modality names.
- Require non-negative integer-like raw counts in the selected RNA and protein matrices.
- Require identical ordered `obs_names` across RNA and protein modalities. The WorkAgent wrapper rejects missing or all-zero modality rows.
- Require unique observation and feature identifiers.
- Put the optional `batch_key` in RNA `obs`; require no missing batch labels.
- Preserve raw-count artifacts before training. Do not substitute normalized, log-transformed, scaled, CLR-transformed, or imputed values.
- Treat spatial coordinates as retained metadata only; totalVI does not use them in this wrapper.
- Define output paths before training and avoid silently overwriting prior models or H5MU artifacts.

## Tool and Package Boundary

This skill uses only the existing `scvi_multimodal` toolset:

- `multimodal_validate_schema`
- `totalvi_train`
- `totalvi_export_results`
- `totalvi_differential_expression`

Runtime packages are `scvi-tools`, PyTorch, MuData, AnnData, NumPy, pandas, SciPy, and HDF5 support. Do not call MultiVI tools for RNA-protein data.

## Assignment Contract

Keep MuData, model state, and returned reports in distinct variables:

```python
schema_report = multimodal_validate_schema(mdata, workflow='totalvi')
totalvi_model = totalvi_train(mdata)
export_report = totalvi_export_results(totalvi_model, mdata, 'results/totalvi.h5mu')
de_report = totalvi_differential_expression(
    totalvi_model, 'condition', 'treated', 'results/totalvi_de.csv'
)
```

Never assign a report back to `mdata` or the trained model:

```python
mdata = multimodal_validate_schema(mdata, workflow='totalvi')  # WRONG
totalvi_model = totalvi_export_results(totalvi_model, mdata, 'out.h5mu')  # WRONG
```

## Parameter Decisions

| Stage | Decision rule |
|---|---|
| `batch_key` | Include a known technical batch when represented across relevant biology; do not use it to hide condition confounding |
| `n_latent` | Start with `20`; compare a nearby dimension when neighborhood conclusions are sensitive |
| `gene_likelihood` | Use `nb` by default; use `zinb` only with an explicit modeling rationale |
| `latent_distribution` | Use `normal` normally; use logistic-normal (`ln`) only for a documented reason |
| `max_epochs` | Set an upper bound and retain early stopping; judge convergence from training history, not the requested maximum |
| `batch_size` | Fit available memory while preserving stable optimization |
| `learning_rate` | Retain the wrapper default unless training diagnostics justify a documented change |
| `random_seed` | Fix and report; compare seeds when embeddings or differential rankings are unstable |
| `export_decoded` | Keep `False` unless decoded RNA/protein outputs are required |
| feature lists | Bound `gene_list` and `protein_list`; never request an unrestricted dense export without checking `max_export_values` |
| `mode` and `delta` | Predefine Bayesian change versus vanilla analysis and a biologically meaningful effect threshold |

## Canonical Workflow

```python
schema_report = multimodal_validate_schema(
    mdata,
    workflow='totalvi',
    rna_modality='rna',
    secondary_modality='protein',
    rna_layer='',
    secondary_layer='',
    batch_key='batch',
    spatial_key='spatial',
    require_spatial=False,
)
print(schema_report)

totalvi_model = totalvi_train(
    mdata,
    rna_modality='rna',
    protein_modality='protein',
    batch_key='batch',
    n_latent=20,
    gene_likelihood='nb',
    latent_distribution='normal',
    max_epochs=400,
    batch_size=128,
    learning_rate=0.004,
    train_size=0.9,
    early_stopping=True,
    accelerator='auto',
    random_seed=0,
)

export_report = totalvi_export_results(
    totalvi_model,
    mdata,
    output_h5mu='results/totalvi.h5mu',
    model_dir='results/totalvi_model',
    latent_key='X_totalVI',
    export_decoded=True,
    gene_list=['CD3D', 'MS4A1', 'LYZ'],
    protein_list=['CD3', 'CD19', 'CD14'],
    max_export_values=20000000,
    overwrite=False,
)
print(export_report)
```

Run differential analysis only after defining groups and the inferential unit:

```python
de_report = totalvi_differential_expression(
    totalvi_model,
    groupby='condition',
    group1='treated',
    group2='control',
    output_csv='results/totalvi_treated_vs_control.csv',
    mode='change',
    delta=0.25,
    fdr_target=0.05,
    n_samples=1000,
    top_n=20,
    overwrite=False,
)
print(de_report)
```

## Interpret Schema, Export, and Differential Reports

- Require `pairing.fully_paired=True`, no RNA-only rows, and no protein-only rows before training.
- Confirm modality shapes, raw-count diagnostics, batch count, package versions, and optional spatial-coordinate preservation.
- `totalvi_train` returns the model state; inspect its training history for adequate optimization and overfitting signals.
- Export always writes `mdata.obsm['X_totalVI']`, saves the model directory, and writes the H5MU artifact.
- Decoded export optionally stores normalized RNA, normalized protein, and protein foreground probabilities. Foreground probability is a model-based separation from protein background, not a binary truth label.
- Differential output writes the complete CSV. The report contains comparison sizes, posterior ranking column, FDR count when available, and a bounded top-feature preview.
- For `group1='treated'` and `group2='control'`, describe the result as treated versus control.
- Bayesian cell-level differential analysis does not make cells independent biological replicates. For condition claims, require donor/sample-aware validation or a sample-level analysis.

## Validation Checklist

1. Require the schema report to pass before training; report pairing counts and count sources.
2. Verify RNA and protein observation order exactly matches.
3. Inspect per-cell library sizes, protein panel quality, batch distribution, and condition-batch confounding.
4. Inspect training history and actual epochs; compare seeds or latent dimensions for unstable conclusions.
5. Validate the latent representation with known biology and quantify residual batch association without assuming mixing is always desirable.
6. Confirm all exported matrices are finite, have expected feature order, and remain below the dense-value bound.
7. Compare denoised RNA/protein with measured values; do not present decoded values as direct observations.
8. For differential output, report group sizes, mode, `delta`, posterior FDR target, and complete artifact path.
9. Validate leading RNA and protein effects across independent biological samples and with orthogonal markers.

## Few-Shot Example 1: Fully Paired CITE-seq

**User request**

> Train totalVI on paired RNA and ADT counts and save a reusable model.

**Agent actions**

```python
schema = multimodal_validate_schema(mdata, workflow='totalvi', batch_key='batch')
print(schema)
model = totalvi_train(mdata, batch_key='batch', max_epochs=400, random_seed=0)
artifact = totalvi_export_results(
    model, mdata, 'results/citeseq_totalvi.h5mu',
    model_dir='results/citeseq_totalvi_model',
)
print(artifact)
```

**Illustrative output; replace values with actual output**

```text
pairing={n_paired: 12000, n_rna_only: 0, n_secondary_only: 0, fully_paired: true}
model=TOTALVI
latent_shape=[12000, 20]
stored=["mdata.obsm['X_totalVI']"]
```

**Expected final-answer style**

> All 12,000 observations had aligned nonzero RNA and protein counts. The trained totalVI model produced a 20-dimensional joint latent representation and was saved with the H5MU state. Decoded matrices were not exported. Batch balance and training-history diagnostics were checked separately.

## Few-Shot Example 2: Misaligned Protein Rows

**User request**

> RNA and protein contain the same barcodes in different orders. Train anyway.

**Expected response**

> Stop before training. The strict wrapper requires identical ordered observation names. Reindex the protein modality explicitly to RNA order, verify one-to-one uniqueness and count preservation, then rerun schema validation.

## Few-Shot Example 3: Cell-Level Condition Significance

**User request**

> There is one treated donor and one control donor but thousands of cells. Report significant totalVI differential proteins.

**Expected response**

> A model-based cell-level ranking can be exploratory, but it cannot establish a replicated treatment effect because donor and condition are confounded. Do not describe posterior cell-level FDR as donor-level evidence.

## Troubleshooting

- **Schema reports RNA-only or protein-only rows**: repair modality alignment or use a workflow designed for missing modalities; do not bypass validation.
- **Counts are not integer-like**: locate raw UMI/ADT counts and rerun validation.
- **GPU memory failure**: reduce `batch_size` or use CPU; do not change biological inputs silently.
- **Training is unstable**: inspect history, lower the learning rate if justified, and compare seeds.
- **Decoded export exceeds the limit**: provide explicit gene/protein subsets or leave `export_decoded=False`.
- **Output path exists**: use a versioned path or explicitly authorize overwrite.
- **Differential groups have fewer than two observations**: stop; the wrapper rejects the comparison.

## Final Answer Contract

Report modality names and count sources, exact pairing status, observation/feature counts, batch and spatial metadata handling, totalVI parameters and seed, training diagnostics, latent key and shape, decoded feature subsets and semantics, model/H5MU paths, differential comparison/mode/delta/FDR settings, complete CSV path, independent-sample validation, and limitations. Never call denoised values measurements or cell-level posterior evidence a replicated condition effect.

## Official Documentation

- totalVI tutorial: https://docs.scvi-tools.org/en/stable/tutorials/notebooks/multimodal/totalVI.html
- totalVI model guide: https://docs.scvi-tools.org/en/stable/user_guide/models/totalvi.html
- `scvi.model.TOTALVI` API: https://docs.scvi-tools.org/en/stable/api/reference/scvi.model.TOTALVI.html
- scverse scvi-tools repository: https://github.com/scverse/scvi-tools
- scvi-tools tutorial repository: https://github.com/scverse/scvi-tutorials
