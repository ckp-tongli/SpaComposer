---
name: multivi_rna_atac
description: Validate, train, export, and interpret a scvi-tools MultiVI model for RNA and ATAC raw-count modalities in MuData, supporting fully paired data or partially unpaired observations with verified paired anchors, bounded decoded RNA/accessibility outputs, and Bayesian RNA differential expression or ATAC differential accessibility. Do not use unmatched identifiers, absent paired anchors, normalized model inputs, or cell-level groups as biological replicates.
when_to_use: Use when RNA and ATAC count modalities have compatible observation identities and verified paired multiome anchors and require a joint latent representation or missing-modality estimates.
requires_toolsets: [scvi_multimodal]
---

# MultiVI RNA-ATAC Modeling

## Objective

Validate RNA/ATAC modality structure, train a reproducible MultiVI model across paired and supported unpaired observations, save the model and H5MU state, optionally export bounded decoded values, and perform clearly labeled RNA or ATAC differential analysis.

## Input Contract

- Require RNA and ATAC modalities in one `MuData`, using raw non-negative integer-like counts from the selected matrices.
- Require unique observation names and feature names in each modality.
- Represent missing modalities consistently; the wrapper detects RNA-present and ATAC-present rows from nonzero counts.
- Require at least the declared `min_paired_observations` with nonzero RNA and ATAC as cross-modality anchors. Two is a software minimum, not a scientific adequacy threshold.
- Verify paired anchors are genuinely the same cells or nuclei, not equal row positions from unrelated assays.
- Harmonize RNA gene identifiers and ATAC peak coordinates within each modality before constructing MuData.
- Put optional batch labels in RNA `obs` without missing values and inspect whether modality availability is confounded with batch or condition.
- Preserve raw artifacts and define output paths before training.

## Tool and Package Boundary

This skill uses only the existing `scvi_multimodal` toolset:

- `multimodal_validate_schema`
- `multivi_train`
- `multivi_export_results`
- `multivi_differential_analysis`

Runtime packages are `scvi-tools`, PyTorch, MuData, AnnData, NumPy, pandas, SciPy, and HDF5 support. Do not substitute totalVI tools for RNA-ATAC data.

## Assignment Contract

Keep MuData, model, and reports separate:

```python
schema_report = multimodal_validate_schema(mdata, workflow='multivi')
multivi_model = multivi_train(mdata)
export_report = multivi_export_results(multivi_model, mdata, 'results/multivi.h5mu')
da_report = multivi_differential_analysis(
    multivi_model, 'accessibility', 'condition', 'treated', 'results/multivi_da.csv'
)
```

Never replace state with a report:

```python
mdata = multimodal_validate_schema(mdata, workflow='multivi')  # WRONG
multivi_model = multivi_export_results(multivi_model, mdata, 'out.h5mu')  # WRONG
```

## Parameter Decisions

| Stage | Decision rule |
|---|---|
| `min_paired_observations` | Set a scientifically meaningful anchor minimum based on dataset scale; report paired and unpaired counts |
| `batch_key` | Include known technical batches only when not perfectly confounded with modality or biology |
| `n_latent` | Start with `20`; compare a nearby dimension if neighborhoods or imputation conclusions change |
| `modality_weights` | Use `equal` as a transparent baseline; use `cell` or `universal` only with a stated integration objective |
| `modality_penalty` | Retain `Jeffreys` unless a justified sensitivity analysis compares `MMD` or `None` |
| `gene_likelihood` | Use the likelihood matching RNA count assumptions; document departures from `zinb` |
| optimization | Fix seed, retain early stopping, and diagnose history rather than relying on `max_epochs` alone |
| `export_decoded` | Keep `False` unless imputed/denoised values are required |
| feature lists | Bound genes and regions explicitly before dense export |
| differential `analysis` | Use `expression` for genes or `accessibility` for peaks; never leave the modality implicit |
| `delta` | Predefine a domain-appropriate effect threshold separately for RNA and ATAC |

## Canonical Workflow

```python
schema_report = multimodal_validate_schema(
    mdata,
    workflow='multivi',
    rna_modality='rna',
    secondary_modality='atac',
    rna_layer='',
    secondary_layer='',
    batch_key='batch',
    min_paired_observations=100,
)
print(schema_report)

multivi_model = multivi_train(
    mdata,
    rna_modality='rna',
    atac_modality='atac',
    batch_key='batch',
    n_latent=20,
    modality_weights='equal',
    modality_penalty='Jeffreys',
    gene_likelihood='zinb',
    max_epochs=500,
    batch_size=128,
    learning_rate=0.0001,
    train_size=0.9,
    early_stopping=True,
    accelerator='auto',
    random_seed=0,
)

export_report = multivi_export_results(
    multivi_model,
    mdata,
    output_h5mu='results/multivi.h5mu',
    model_dir='results/multivi_model',
    latent_key='X_multiVI',
    export_decoded=True,
    gene_list=['GATA3', 'TBX21', 'MS4A1'],
    region_list=['chr10:8000000-8000500', 'chr17:100000-100500'],
    max_export_values=20000000,
    overwrite=False,
)
print(export_report)
```

Run each differential modality as a separate artifact:

```python
rna_de_report = multivi_differential_analysis(
    multivi_model,
    analysis='expression',
    groupby='condition',
    group1='treated',
    group2='control',
    output_csv='results/multivi_rna_treated_vs_control.csv',
    mode='change',
    delta=0.25,
    fdr_target=0.05,
)

atac_da_report = multivi_differential_analysis(
    multivi_model,
    analysis='accessibility',
    groupby='condition',
    group1='treated',
    group2='control',
    output_csv='results/multivi_atac_treated_vs_control.csv',
    mode='change',
    delta=0.05,
    fdr_target=0.05,
)
```

## Interpret Schema, Export, and Differential Reports

- Report `pairing.n_paired`, `n_rna_only`, `n_secondary_only`, and `fully_paired`. Partial pairing is supported only with verified anchors.
- Confirm raw-count diagnostics, modality shapes, batch structure, spatial metadata preservation, and package versions.
- The returned MultiVI model is a persistent state; inspect training history and actual epochs.
- Export always stores `mdata.obsm['X_multiVI']`, saves a model directory, and writes an H5MU artifact.
- Optional normalized RNA and accessibility probability matrices are model-based estimates. Do not call imputed accessibility observed peaks.
- Differential reports declare `analysis`, comparison, mode, `delta`, FDR target, ranking column, and full CSV path.
- RNA and ATAC effect thresholds are not automatically interchangeable.
- Cells are not condition-level biological replicates. Validate condition-associated genes or peaks across donors/samples or with sample-level models.

## Validation Checklist

1. Require schema validation before training and report all pairing categories.
2. Confirm paired identifiers are genuine same-cell anchors and not positional coincidences.
3. Inspect whether unpaired modality, batch, donor, and condition are confounded.
4. Compare observed feature distributions and depth across paired and unpaired subsets.
5. Inspect training history; compare seeds, latent dimensions, or modality weighting when conclusions are sensitive.
6. Validate latent neighborhoods without demanding artificial RNA/ATAC mixing where biology differs.
7. Evaluate imputation on held-out measured pairs when possible; never validate imputation on the same values used for training alone.
8. Bound decoded output and confirm finite matrices, expected shapes, and exact feature order.
9. Validate differential genes/peaks across independent samples and link peaks to genes only with an explicit genomic rule or external evidence.

## Few-Shot Example 1: Paired and Unpaired Multiome

**User request**

> Integrate paired multiome cells plus RNA-only and ATAC-only cells.

**Agent actions**

```python
schema = multimodal_validate_schema(
    mdata, workflow='multivi', batch_key='batch', min_paired_observations=200
)
print(schema['pairing'])
model = multivi_train(mdata, batch_key='batch', random_seed=0)
artifact = multivi_export_results(model, mdata, 'results/multivi.h5mu')
print(artifact)
```

**Illustrative output; replace values with actual output**

```text
pairing={n_paired: 2400, n_rna_only: 3100, n_secondary_only: 1800, fully_paired: false}
model=MULTIVI
latent_shape=[7300, 20]
```

**Expected final-answer style**

> MultiVI used 2,400 verified paired anchors to connect 3,100 RNA-only and 1,800 ATAC-only observations. The 20-dimensional joint latent state was saved with the H5MU artifact. Modality availability was checked against batch and condition before interpreting integration.

## Few-Shot Example 2: No Verified Anchors

**User request**

> RNA and ATAC have equal cell counts but no shared barcodes. Treat rows as paired.

**Expected response**

> Do not infer pairing from equal dimensions or row order. MultiVI needs genuine paired anchors under this wrapper. Obtain validated cell identities or use an explicitly unpaired integration method outside this toolset.

## Few-Shot Example 3: Accessibility Export Is Too Large

**User request**

> Export accessibility probabilities for every cell and all 250,000 peaks.

**Expected response**

> Do not request the unrestricted dense export. Supply a hypothesis-driven `region_list`, increase the bound only after a memory calculation, or keep `export_decoded=False`. The joint latent representation is exported regardless.

## Troubleshooting

- **Too few paired anchors**: repair pairing metadata or stop; do not lower the minimum to create artificial alignment.
- **Counts are normalized or binary semantics are unclear**: recover documented raw RNA and ATAC inputs before training.
- **Modality availability equals condition**: integration cannot separate missing-modality structure from condition without stronger design support.
- **GPU memory failure**: reduce `batch_size`, reduce bounded exports, or use CPU.
- **Training instability**: inspect history, compare seeds, and adjust learning rate only with documented evidence.
- **Decoded output exceeds the limit**: provide explicit gene/region lists.
- **Differential analysis is ambiguous**: specify `analysis='expression'` or `'accessibility'` and a modality-specific `delta`.
- **Output exists**: use versioned paths or explicitly authorize overwrite.

## Final Answer Contract

Report modality/count sources, feature namespaces, paired/RNA-only/ATAC-only counts, anchor verification, batch and missing-modality confounding, MultiVI parameters and seed, training diagnostics, latent key and shape, decoded feature subsets and semantics, model/H5MU paths, differential modality/comparison/mode/delta/FDR settings, CSV paths, held-out and sample-level validation, and limitations. Never label imputed accessibility as observed or use cell count as biological replication.

## Official Documentation

- MultiVI tutorial: https://docs.scvi-tools.org/en/stable/tutorials/notebooks/multimodal/MultiVI_tutorial.html
- MultiVI model guide: https://docs.scvi-tools.org/en/stable/user_guide/models/multivi.html
- `scvi.model.MULTIVI` API: https://docs.scvi-tools.org/en/stable/api/reference/scvi.model.MULTIVI.html
- scverse scvi-tools repository: https://github.com/scverse/scvi-tools
- scvi-tools tutorial repository: https://github.com/scverse/scvi-tutorials
