---
name: spateo_morphogenesis
description: Map adjacent-time 3D Spateo models, reconstruct SparseVFC or Gaussian-process morphofields, compute differential morphometric features, integrate morphopath trajectories, and visualize 3D vector fields. Use this skill for time-resolved 3D morphogenesis modeling. Do not use it for lineage tracing, cell migration speed claims, or unwarranted causal mechanics.
when_to_use: Use when at least two time-resolved 3D AnnData models with aligned coordinates exist and the task asks for displacement, vector fields, trajectories, or morphometric features.
requires_toolsets: [spateo_spatiotemporal]
---

# Spateo 3D Temporal Morphogenesis

## Objective

Chain four auditable stages: optimal-transport mapping between adjacent-time 3D models, continuous vector-field reconstruction from the mapped displacements, differential morphometric features of the fitted field, and numerical trajectory integration through it. Every stage depends on the previous one; do not skip ahead.

## Input Contract

- Require adjacent-time 3D models with comparable genes, coordinate units, and orientation, normally produced by `spateo_slice_reconstruction`.
- Require aligned coordinates (default `spatial_key='align_spatial'`) in both models.
- Validate model correspondence independently; vector-field outputs describe smooth geometric change, not cell ancestry or experimental velocity.
- Require an explicit common gene panel for mapping.

## Assignment Contract

Mapping, field fitting, features, and paths return bounded reports while mutating `adata` (new `obsm`/`obs`/`uns` keys); plotting returns a Figure:

```python
mapping_report = spateo_map_cell_directions(source=t0, target=t1, genes=hvg_genes)  # report
field_report = spateo_reconstruct_morphofield(t0, vector_key='V_mapping')           # report
feature_report = spateo_compute_morphometric_features(t0, features=['divergence'])  # report
path_report = spateo_predict_morphopath(t0, direction='forward')                    # report
field_figure = spateo_plot_morphofield(t0, vector_key='V_mapping')                  # figure
```

Never replace a model state with a report:

```python
t0 = spateo_map_cell_directions(t0, t1, genes=hvg_genes)      # WRONG
t0 = spateo_reconstruct_morphofield(t0, vector_key='V_mapping')  # WRONG
```

Mapping writes `X_{key_added}` target positions and `V_{key_added}` displacements into `source.obsm`; the fitted field is stored under `uns[result_key]` (default `'VecFld_morpho'`).

## Parameter Decisions

| Parameter | Decision rule |
|---|---|
| mapping `alpha` | Spatial-geometry weight in the OT map; the small default `0.001` emphasizes expression, compare a higher value as sensitivity |
| `grid_points_per_dimension` | Prediction-grid resolution; `20` balances detail and cost |
| `basis_functions` | Sparse kernel control points; `100` is the documented default |
| `regularization` | SparseVFC smoothness penalty; raise when the field is noisy, report the value |
| `min_velocity_correlation` | Restart acceptance threshold between fitted and input vectors; `0.8` default |
| `restarts` | Number of SparseVFC restarts; keep `5` and report failures |
| GP refinement | Run only after a fitted field exists at `vector_field_key`; it changes predictions, not observed displacements |
| `features` | One to seven of velocity, acceleration, curvature, curl, torsion, divergence, jacobian |
| `derivative_method` | `analytical` default; `numerical` as a documented comparison |
| `nonrigid_only` | Exclude rigid components only when the rigid part is a declared nuisance |
| morphopath `direction` / `time_end` | Forward, backward, or both; an explicit horizon avoids uncontrolled extrapolation |

## Canonical Workflow

```python
mapping_report = spateo_map_cell_directions(
    source=t0, target=t1, genes=hvg_genes,
    spatial_key='align_spatial', expression_layer='X', key_added='mapping',
    alpha=0.001, device='cpu',
)
print(mapping_report)

observed_figure = spateo_plot_morphofield(
    t0, spatial_key='align_spatial', vector_key='V_mapping', max_arrows=2000
)

field_report = spateo_reconstruct_morphofield(
    t0, spatial_key='align_spatial', vector_key='V_mapping',
    result_key='VecFld_morpho', grid_points_per_dimension=20,
    basis_functions=100, regularization=0.02,
    min_velocity_correlation=0.8, restarts=5,
)
print(field_report)

# Optional Gaussian-process refinement of the fitted field:
gp_report = spateo_reconstruct_gp_morphofield(
    t0, spatial_key='align_spatial', vector_field_key='VecFld_morpho',
    grid_points_per_dimension=20,
)
print(gp_report)

feature_report = spateo_compute_morphometric_features(
    t0, features=['velocity', 'divergence', 'curl', 'curvature'],
    vector_field_key='VecFld_morpho', key_prefix='morpho_',
    derivative_method='analytical', nonrigid_only=False,
)
print(feature_report)

path_report = spateo_predict_morphopath(
    t0, vector_field_key='VecFld_morpho', result_key='fate_morpho',
    direction='forward', interpolation_points=100, time_end=0.0, cores=1,
)
print(path_report)
```

## Interpret the Reports

- Velocity is the fitted displacement field in coordinate units; acceleration, divergence, curl, curvature, torsion, and Jacobian are local derivatives of that field.
- Vector outputs are written to `obsm`, scalar magnitudes to `obs`, and tensors to `uns`; report the exact keys.
- SparseVFC reports velocity-correlation diagnostics per restart; below-threshold fits make the field unstable.
- Morphopath curves are numerical integrations through the fitted field and may extrapolate outside observed tissue.

## Validation Checklist

1. Verify the two models' comparability (genes, units, orientation, alignment key) before mapping.
2. Inspect displacement magnitudes and mapping diagnostics; stop when the map is dominated by outliers.
3. Report restart correlations; do not interpret a field below the correlation threshold.
4. Require finite feature arrays and distinguish scalar, vector, and tensor outputs.
5. Compare regularization, grid resolution, and restarts when conclusions are sensitive.
6. Report trajectory direction and horizon; mark extrapolated regions explicitly.
7. Do not describe the field as lineage tracing, migration speed, or causal mechanics without independent evidence.

## Few-Shot Example 1: Adjacent 3D Models

**User request**

> Quantify heart morphogenesis from day 1 to day 2.

**Agent actions**

```python
mapping_report = spateo_map_cell_directions(t0, t1, genes=hvg_genes)
field_report = spateo_reconstruct_morphofield(t0, vector_key='V_mapping')
feature_report = spateo_compute_morphometric_features(t0, features=['divergence', 'curvature'])
path_report = spateo_predict_morphopath(t0, direction='forward', interpolation_points=100)
print(mapping_report, field_report, feature_report, path_report)
```

**Expected final-answer style**

> Adjacent day-1/day-2 models were mapped with OT at the stated alpha, a SparseVFC field passed the restart correlation threshold, and divergence/curvature features plus forward morphopaths were computed in coordinate units. All results describe the fitted geometric field; extrapolated trajectory regions are marked and no lineage or causal-mechanics claim is made.

## Few-Shot Example 2: Unstable Field

**User request**

> SparseVFC correlation is below threshold and arrows flip at the boundary.

**Expected response**

> Stop interpretation. Adjust alignment quality, regularization, or restarts, and rerun with documented settings; if instability persists, report the field as unresolved instead of computing biological conclusions from it.

## Few-Shot Example 3: GP Misuse

**User request**

> Run Gaussian-process morphogenesis without a fitted vector field.

**Expected response**

> Reject. The GP refinement predicts from an existing `VecFld_morpho` field and raises `KeyError` without it; fit the SparseVFC morphofield first.

## Troubleshooting

- **Models not comparable**: return to alignment; do not map across unrelated coordinate frames.
- **Mapping dominated by outliers**: inspect correspondence quality and gene panel before field fitting.
- **`KeyError` for `VecFld_morpho`**: fit the morphofield first with the same `result_key`.
- **Non-finite features**: inspect the field fit and grid resolution; do not interpret.
- **Morphopath overshoots tissue**: set an explicit `time_end` and report the extrapolation region.
- **Result key exists**: use versioned keys; overwrite only deliberately.

## Final Answer Contract

Report time points, model comparability checks, mapping settings and diagnostics, field method with restart correlations, GP refinement status, feature names, units and output keys, trajectory direction and horizon, plots, sensitivity checks, and all model-based limitations. State that outputs are fitted geometric quantities, not lineage, measured speed, or causal mechanics.

## Official Documentation

- Morphogenesis overview: https://spateo-release.readthedocs.io/en/latest/tutorials/notebooks/7_morphogenesis.html
- 3D model alignment: https://spateo-release.readthedocs.io/en/latest/tutorials/notebooks/7_morphogenesis/1_models_alignment.html
- Vector fields and trajectories: https://spateo-release.readthedocs.io/en/latest/tutorials/notebooks/7_morphogenesis/2_morphogenesis.html
- Mouse-heart GP morphogenesis: https://spateo-release.readthedocs.io/en/latest/tutorials/notebooks/7_morphogenesis/2_morphogenesis_mouse_heart.html
- Morphometric features: https://spateo-release.readthedocs.io/en/latest/tutorials/notebooks/7_morphogenesis/3_morphogenesis_feature.html
- Spateo repository: https://github.com/aristoteleo/spateo-release
- Dynamo vector-field paper (Qiu et al., Cell 2022): https://doi.org/10.1016/j.cell.2021.12.012
