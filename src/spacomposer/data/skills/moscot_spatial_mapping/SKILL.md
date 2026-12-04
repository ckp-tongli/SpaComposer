---
name: moscot_spatial_mapping
description: Map a single-cell reference to spatial transcriptomics locations with moscot MappingProblem, impute a bounded gene set, validate held-out measured genes, compute molecular-spatial correspondence, and aggregate region-to-cell-type mappings. Use this skill for scRNA-to-space mapping. Do not use it for spatial-section alignment, deconvolution fractions without qualification, or unrestricted all-gene dense imputation.
when_to_use: Use for optimal-transport mapping between a single-cell molecular geometry and spatial coordinates, followed by bounded imputation and validation.
requires_toolsets: [scanpy_basic, moscot_transport]
---

# Moscot Spatial Mapping

## Objective

Estimate a coupling from spatial observations to a single-cell reference by comparing spatial and molecular geometry. Use it to:

- impute explicitly requested reference genes into space;
- validate imputation against held-out measured spatial genes;
- evaluate molecular-spatial distance correspondence;
- summarize spatial-region to reference-cell-type mapping.

## Domain Orientation

`MappingProblem(adata_sc, adata_sp)` stores the spatial data as the coupling source and the single-cell reference as the target. Therefore:

- `source_group_key` belongs to `adata_sp.obs`;
- `target_group_key` belongs to `adata_sc.obs`;
- imputation pulls single-cell gene expression into spatial observations.

Report this orientation explicitly.

## Input Contract

- `adata_sc` contains a finite molecular representation such as `obsm['X_pca']`.
- `adata_sp` contains finite 2D/3D `obsm['spatial']` coordinates.
- Shared gene identifiers are harmonized before using a fused linear term or validation.
- Use normalized expression for geometry and validation; preserve raw counts separately.
- Define held-out validation genes before fitting when possible.
- Bound imputation to 1-500 explicit genes per call.

## Assignment Contract

```python
mapping_problem = moscot_prepare_mapping_problem(adata_sc, adata_sp) # state
solve_report = moscot_solve_problem(mapping_problem)                 # report
imputed_adata = moscot_impute_spatial_expression(mapping_problem, genes) # new state
correlation_report = moscot_mapping_feature_correlation(mapping_problem, genes) # report
correspondence_report = moscot_spatial_correspondence(mapping_problem) # report
```

Never replace `mapping_problem` with a report or replace measured `adata_sp.X` with imputed expression.

## Canonical Workflow

```python
sc_state = scanpy_describe_adata(adata_sc)
sp_state = scanpy_describe_adata(adata_sp)
common_genes = adata_sc.var_names.intersection(adata_sp.var_names)
print({
    'sc_shape': [sc_state['n_obs'], sc_state['n_vars']],
    'spatial_shape': [sp_state['n_obs'], sp_state['n_vars']],
    'n_common_genes': len(common_genes),
    'spatial_coordinates': list(adata_sp.obsm['spatial'].shape),
})

mapping_problem = moscot_prepare_mapping_problem(
    adata_sc,
    adata_sp,
    sc_attr='X_pca',
    spatial_key='spatial',
    batch_key='',
    joint_attr='',
    var_names=None,
    normalize_spatial=True,
    local_pca=True,
    cost='sq_euclidean',
)

solve_report = moscot_solve_problem(
    mapping_problem,
    alpha=0.5,
    epsilon=0.01,
    tau_a=1.0,
    tau_b=1.0,
    rank=-1,
    max_iterations=2000,
)
print(solve_report)
```

Impute only requested genes:

```python
genes_to_impute = ['cic', 'jigr1', 'nuse', 'scb', 'chrb']
imputed_adata = moscot_impute_spatial_expression(
    mapping_problem,
    var_names=genes_to_impute,
    batch_size=0,
)
print({
    'imputed_shape': list(imputed_adata.shape),
    'imputed_genes': list(imputed_adata.var_names),
    'spatial_keys': list(imputed_adata.obsm.keys()),
})
```

Validate genes measured in both domains:

```python
correlation_report = moscot_mapping_feature_correlation(
    mapping_problem,
    var_names=['cic', 'jigr1', 'nuse'],
    corr_method='spearman',
    groupby='',
    key_added='heldout_gene_correlation',
    top_n=10,
)
print(correlation_report)

correspondence_report = moscot_spatial_correspondence(
    mapping_problem,
    interval=20,
    max_dist=400,
    feature_attr='X',
    feature_key='',
    key_added='expression_spatial_correspondence',
)
print(correspondence_report)
```

Aggregate regions to reference cell types when both annotations are categorical:

```python
mapping_transition = moscot_cross_domain_transition(
    mapping_problem,
    source_group_key='region',
    target_group_key='cell_type',
    source='src',
    target='tgt',
    forward=True,
    normalize=True,
    key_added='region_to_cell_type',
)
print(mapping_transition)
```

## Interpret Reports

### Solve

- Require `problem_kind='mapping'`, one solution per spatial batch/reference pair, and all converged.
- Coupling shape is `[n_spatial_observations, n_reference_cells]` for an unbatched mapping.
- Report alpha and whether a linear shared-gene term was active.

### Imputation

- Verify output rows equal spatial observations and columns equal requested genes.
- Confirm spatial coordinates were preserved.
- Treat values as barycentric transport predictions, not measured expression.

### Correlation

- `top_positive` and `top_negative` contain gene-level validation correlations.
- Report method, groupby, number of genes, and negative or non-finite results.
- Training genes are not independent validation; prefer held-out measured genes.

### Spatial correspondence

- Report stored columns and numeric summaries without reversing column meanings.
- Inspect the full stored table to interpret trends across intervals.

## Few-Shot Example 1: Impute Five Genes

**User request**

> Map the scRNA reference to the spatial data and impute five unmeasured genes.

**Illustrative result; replace values with actual output**

```text
solution.shape=[41786, 5000]
all_converged=true
imputed_shape=[41786, 5]
imputed_genes=[cic, jigr1, nuse, scb, chrb]
```

**Expected final-answer style**

> The spatial-to-reference coupling converged and produced a 41,786-by-5 imputed AnnData for the requested genes. The original measured spatial object was not overwritten. These values are OT barycentric predictions and require held-out measured-gene or external validation before biological interpretation.

## Few-Shot Example 2: Held-Out Validation Is Weak

**Illustrative result**

```text
top_positive gene correlation=0.31
median held-out correlation=0.08
two genes have negative correlation
```

**Expected response**

> Held-out spatial-gene validation was weak, with a median correlation of 0.08 and two negative correlations. I therefore do not interpret the unmeasured-gene maps as reliable biological predictions, even though the OT solver converged.

## Few-Shot Example 3: All-Gene Request

If the user requests 20,000 imputed genes, require a bounded, scientifically selected gene panel or an external batched artifact plan. Do not bypass the 500-gene tool limit or densify the entire reference expression matrix into the conversation.

## Troubleshooting

- **Missing `X_pca` or spatial coordinates**: repair the respective domain before prepare.
- **No shared validation genes**: mapping may still run as pure GW, but imputation cannot be independently validated from the current spatial assay.
- **Non-converged coupling**: do not impute or aggregate annotations.
- **Correlation densification risk**: limit genes and use `batch_size`.
- **Region and cell-type keys are reversed**: remember spatial is source, scRNA reference is target.
- **Multiple spatial sections**: provide `batch_key` and validate every solution separately.

## Final Answer Contract

Report scRNA/spatial shapes, representations, common and held-out genes, spatial batches, active GW/FGW terms, alpha/epsilon/tau/rank, convergence and coupling shapes, requested imputed genes and output shape, validation correlations, correspondence trends, annotation orientation and top mappings, stored keys, artifacts, and the predicted-versus-measured distinction.

## Official Documentation

- Spatial mapping tutorial: https://moscot.readthedocs.io/en/latest/notebooks/tutorials/400_spatial_mapping.html
- MappingProblem API: https://moscot.readthedocs.io/en/latest/user/genapi/moscot.problems.space.MappingProblem.html
- Moscot user API: https://moscot.readthedocs.io/en/latest/user/index.html
