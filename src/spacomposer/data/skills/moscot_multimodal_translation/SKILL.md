---
name: moscot_multimodal_translation
description: Translate a source single-cell modality into a target modality with moscot TranslationProblem using pure GW or fused GW, store the translated representation, evaluate verified paired cells with FOSCTTM, and aggregate cross-modality annotation mappings. Use this skill for ATAC-to-RNA or related multimodal translation. Do not use it without valid within-modality geometries, as a substitute for pairing validation, or to claim generated measurements.
when_to_use: Use for optimal-transport translation between two single-cell modalities with optional shared joint features and paired-cell evaluation.
requires_toolsets: [scanpy_basic, moscot_transport]
---

# Moscot Cross-Modality Translation

## Objective

Estimate cell-to-cell correspondence between source and target modalities, translate a representation by barycentric projection, and evaluate it with:

- FOSCTTM when one-to-one paired cells are known;
- cross-modality annotation transition matrices;
- biological marker and batch checks.

Use pure GW (`alpha=1`) as a geometry-only baseline and fused GW (`alpha<1`) only when a valid equal-width joint representation exists in both modalities.

## Input Contract

- `adata_src.obsm[src_attr]` and `adata_tgt.obsm[tgt_attr]` are finite within-modality representations.
- For ATAC, use a suitable normalized LSI representation; for RNA, use a comparable PCA representation.
- For fused GW, `joint_attr` exists in both objects with equal dimensions and the same feature semantics.
- For FOSCTTM, require unique paired identifiers or identical ordered `obs_names`; never assume row pairing from equal sizes alone.
- Source and target annotation keys are categorical for transition aggregation.

## Assignment Contract

```python
translation_problem = moscot_prepare_translation_problem(
    adata_src, adata_tgt, src_attr='X_lsi', tgt_attr='X_pca'
)
solve_report = moscot_solve_problem(translation_problem, alpha=1.0)
translation_report = moscot_translate(translation_problem)
foscttm_report = moscot_translation_foscttm(translation_problem)
transition_report = moscot_cross_domain_transition(
    translation_problem, 'cell_type', 'cell_type'
)
```

Do not replace the problem or either AnnData with a report. The translated representation is stored in the modality being translated.

## Pure-GW Baseline

```python
gw_problem = moscot_prepare_translation_problem(
    adata_src=adata_atac,
    adata_tgt=adata_rna,
    src_attr='ATAC_lsi_l2_norm',
    tgt_attr='GEX_X_pca',
    joint_attr='',
    batch_key='',
    cost='sq_euclidean',
)

gw_solve = moscot_solve_problem(
    gw_problem,
    alpha=1.0,
    epsilon=1e-3,
    tau_a=1.0,
    tau_b=1.0,
    rank=-1,
    max_iterations=2000,
)
print(gw_solve)

gw_translation = moscot_translate(
    gw_problem,
    source='src',
    target='tgt',
    forward=True,
    alternative_attr='',
    key_added='X_moscot_gw_translated',
)
print(gw_translation)
```

## Fused-GW Workflow

```python
fgw_problem = moscot_prepare_translation_problem(
    adata_src=adata_atac,
    adata_tgt=adata_rna,
    src_attr='ATAC_lsi_l2_norm',
    tgt_attr='GEX_X_pca',
    joint_attr='geneactivity_scvi',
    batch_key='',
    cost='sq_euclidean',
)

fgw_solve = moscot_solve_problem(
    fgw_problem,
    alpha=0.7,
    epsilon=0.005,
    tau_a=1.0,
    tau_b=1.0,
    rank=-1,
)
print(fgw_solve)

fgw_translation = moscot_translate(
    fgw_problem,
    source='src',
    target='tgt',
    forward=True,
    key_added='X_moscot_fgw_translated',
)
print(fgw_translation)
```

## Paired-Cell Evaluation

Use an explicit pairing key when observation names are not identical and ordered:

```python
foscttm_report = moscot_translation_foscttm(
    fgw_problem,
    translated_key='X_moscot_fgw_translated',
    target_attr='GEX_X_pca',
    forward=True,
    pairing_key='cell_id',
    batch_size=512,
    key_added='fgw_foscttm',
)
print(foscttm_report)
```

Interpret FOSCTTM correctly:

- lower is better;
- zero means every verified true pair is the nearest cross-domain match;
- report `n_pairs`, mean, median, and upper quantiles;
- do not calculate it when pairing is inferred or duplicated.

## Annotation Mapping

```python
transition_report = moscot_cross_domain_transition(
    fgw_problem,
    source_group_key='cell_type',
    target_group_key='cell_type',
    source='src',
    target='tgt',
    forward=True,
    normalize=True,
    key_added='atac_to_rna_cell_type',
    top_n=20,
)
print(transition_report)

transition_figure = moscot_plot_cell_transition(
    fgw_problem,
    key_added='atac_to_rna_cell_type',
)
```

Rows are source-modality cell types and columns are target-modality cell types when `forward=True`.

## Validation Checklist

1. Require all solutions converged and report coupling shape.
2. Verify translated shape is `[n_source, target_representation_width]` for forward translation.
3. Compare pure GW and fused GW using the same verified pairs and annotation metrics.
4. Inspect FOSCTTM distribution, not only the mean.
5. Examine rare-cell-type transition rows; a high global score can hide class-specific failure.
6. Check modality and batch mixing without erasing known biological separation.
7. Preserve source measurements; translated coordinates are predictions in target feature space.

## Few-Shot Example 1: ATAC-to-RNA Translation

**User request**

> Translate paired ATAC cells into RNA PCA space and compare pure GW with fused GW.

**Illustrative result; replace values with actual output**

```text
pure_GW mean_FOSCTTM=0.4686
fused_GW mean_FOSCTTM=0.0524
fused median_FOSCTTM=0.031
n_pairs=6224
```

**Expected final-answer style**

> On 6,224 verified pairs, fused GW reduced mean FOSCTTM from 0.4686 to 0.0524 and median FOSCTTM to 0.031. Lower FOSCTTM indicates that true paired cells rank closer across modalities. The improvement supports the joint representation for this paired benchmark; the translated ATAC coordinates remain model predictions in RNA PCA space.

## Few-Shot Example 2: Rare ILC Mapping Failure

**Illustrative transition row**

```text
ILC -> ILC: 0.27
ILC -> NK: 0.47
```

**Expected final-answer style**

> The global translation metric was favorable, but the ILC row mapped only 0.27 to ILC and 0.47 to NK. I therefore report a class-specific failure rather than claiming uniformly accurate translation.

## Few-Shot Example 3: Unverified Pairing

If source and target contain equal cell counts but different observation names and no pairing key, do not run FOSCTTM. Equal matrix dimensions do not establish biological pairs.

## Troubleshooting

- **Joint representation width differs**: rebuild a truly shared representation or use pure GW.
- **Translated width differs from target**: inspect target attribute and direction.
- **FOSCTTM pairing duplicates**: require unique pair identifiers.
- **Source and target labels reversed**: verify forward orientation and row/column groups.
- **Global metric improves but rare types fail**: report both; do not average away the failure.
- **Output key exists**: use versioned keys for GW/FGW and parameter comparisons.

## Final Answer Contract

Report source/target modalities and shapes, within-domain and joint representations, pure/fused status, alpha/epsilon/tau/rank, convergence and coupling shapes, translation direction and stored shape/key, verified pairing rule, FOSCTTM mean/median/quantiles, annotation orientation and class-specific mappings, baseline comparison, figures, and the predicted-representation limitation.

## Official Documentation

- Translation tutorial: https://moscot.readthedocs.io/en/latest/notebooks/tutorials/600_tutorial_translation.html
- TranslationProblem API: https://moscot.readthedocs.io/en/latest/user/genapi/moscot.problems.cross_modality.TranslationProblem.html
- Moscot user API: https://moscot.readthedocs.io/en/latest/user/index.html
