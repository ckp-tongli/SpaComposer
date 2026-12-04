---
name: spateo_slice_reconstruction
description: Align ordered spatial transcriptomics slices with Spateo PASTE or Morpho, optionally refine globally, stack aligned slices into 3D coordinates, and derive point-cloud, surface, axis/backbone, morphology, interpolation, and animation products. Use this skill for serial-section 2D-to-3D reconstruction. Do not use it for unordered slices, unknown coordinate units, or absolute anatomy claims from modeled meshes.
when_to_use: Use when multiple ordered slices share genes and spatial coordinates and the task requires 2D alignment, 3D reconstruction, or downstream 3D model products.
requires_toolsets: [spateo_spatiotemporal]
---

# Spateo Slice Alignment and 3D Reconstruction

## Objective

Build an auditable chain: per-pair slice alignment, optional global refinement, z-stacking into one 3D AnnData, then explicit 3D model products. Every stage returns either a reusable state or a bounded report; alignment writes new coordinate keys and never overwrites the originals.

## Input Contract

- Require an ordered list of at least two AnnData slices sharing common genes and finite 2D coordinates in `obsm[spatial_key]`.
- Preserve original coordinates; aligned coordinates go to `key_added` (default `'align_spatial'`).
- Record z positions or spacing provenance; stacking assigns z values, it does not measure them.
- Use an explicit common gene panel, typically HVGs, never the whole transcriptome.
- Stop when slice orientation, common genes, or coordinate units are unknown.

## Method Selection

| Situation | Tool |
|---|---|
| Mostly rigid adjacent slices with broad overlap | `spateo_paste_align_slices` (`alpha` balances expression versus geometry) |
| Smooth non-rigid deformation | `spateo_morpho_align_slices` with `mode='SN-N'` |
| Rigid Morpho alignment | `spateo_morpho_align_slices` with `mode='SN-S'` |
| Incomplete overlap | Morpho with a positive `partial_robust_level` |
| Chain drift after pairwise alignment | `spateo_global_refine_alignment` (joint over all slices) |

## Assignment Contract

Alignment tools mutate each slice (new `obsm` key) and return reports; stacking returns a new AnnData state; point cloud, surface, axis, and backbone tools return PyVista states:

```python
paste_report = spateo_paste_align_slices(slices, genes=hvg_genes)      # report
adata_3d = spateo_stack_aligned_slices(slices, z_positions=z)          # new state
point_cloud = spateo_construct_point_cloud(adata_3d)                   # state
surface = spateo_reconstruct_surface(point_cloud, method='pyvista')    # state
morphology = spateo_summarize_3d_morphology(surface, point_cloud)      # report
model_figure = spateo_plot_3d_model(surface)                           # figure
```

Never overwrite slice states with reports:

```python
slices = spateo_paste_align_slices(slices, genes=hvg_genes)  # WRONG: returns a report dict
adata_3d = spateo_construct_point_cloud(adata_3d)            # WRONG: returns PyVista, not AnnData
```

## Parameter Decisions

| Parameter | Decision rule |
|---|---|
| `alpha` (PASTE / global refine) | Weight of the spatial-geometry term; `0.1` is the documented default, compare a higher value when geometry should dominate |
| Morpho `mode` | `SN-S` stores the rigid result, `SN-N` the non-rigid result |
| `dissimilarity` | `kl` default for expression comparison; `euclidean` or `cos` as declared alternatives |
| `svi_mode` / `batch_size` / `inducing_points` | Keep SVI on for large Stereo-seq slices; bound batches rather than disabling |
| `partial_robust_level` | Raise only when non-overlapping tissue is real; report the value |
| `z_spacing` / `z_positions` | Use measured or explicitly assumed values; never silently treat equal spacing as physical spacing |
| surface `method` | `pyvista` Delaunay is the lightweight default; `marching_cube` follows dense anatomy at higher memory cost |
| surface `alpha` / `smooth_iterations` | Record mesh parameters; area and volume depend on them |
| backbone `rd_method` | Only `PrinCurve` is registered in this environment; ElPiGraph is unavailable |
| interpolate `method` | `vtk` for deterministic local interpolation; `gp` only when Gaussian-process cost is acceptable |

## Canonical Workflow

```python
print([s.shape for s in slices])

paste_report = spateo_paste_align_slices(
    slices, genes=hvg_genes, spatial_key='spatial', expression_layer='X',
    key_added='align_spatial', alpha=0.1, max_iterations=200, device='cpu',
)
print(paste_report)

# Alternative for non-rigid deformation:
morpho_report = spateo_morpho_align_slices(
    slices, genes=hvg_genes, mode='SN-N', dissimilarity='kl',
    partial_robust_level=10.0, key_added='align_spatial_morpho',
)
print(morpho_report)

# Optional joint refinement when pairwise chain drift is visible:
global_report = spateo_global_refine_alignment(
    slices, genes=hvg_genes, method='morpho', mode='SN-S',
    key_added='align_spatial_global',
)
print(global_report)

adata_3d = spateo_stack_aligned_slices(
    slices, coordinate_key='align_spatial', output_key='spatial_3d',
    slice_key='spateo_slice', z_spacing=1.0, z_positions=z_positions,
)

point_cloud = spateo_construct_point_cloud(
    adata_3d, spatial_key='spatial_3d', groupby='annotation', key_added='groups'
)
surface = spateo_reconstruct_surface(
    point_cloud, method='pyvista', alpha=0.0, smooth_iterations=100
)
morphology = spateo_summarize_3d_morphology(surface, point_cloud)
print(morphology)
model_figure = spateo_plot_3d_model(surface)
```

Optional products:

```python
axis = spateo_construct_axis_line(axis_points)          # explicit axis from 3D points
backbone = spateo_construct_backbone(point_cloud, rd_method='PrinCurve', num_nodes=50)
interpolated = spateo_interpolate_3d_expression(
    adata_3d, target_points=grid_points, keys=['geneA', 'geneB'], method='vtk'
)
animation_report = spateo_animate_3d_models(
    [surface_t0, surface_t1], filename='reconstruction.mp4', off_screen=True
)
```

## Interpret the Reports

- Per-pair alignment reports mapping mass, overlap, and displacement diagnostics; read every pair, not only the first.
- `spateo_stack_aligned_slices` concatenates common genes and writes `obsm[output_key]`; it performs no alignment.
- Morphology values (dimensions, area, volume, density) depend on sampling, alpha, and smoothing; they are model geometry, not absolute anatomy.
- Displacement magnitude is a fit diagnostic, not registration accuracy.

## Validation Checklist

1. Verify slice order, orientation, common genes, and coordinate units before aligning.
2. Check mapping mass, overlap, and displacement for every pair.
3. Compare the pairwise chain against global refinement; accumulated drift invalidates naive stacking.
4. Plot aligned coordinates per slice before stacking.
5. Require non-degenerate point clouds and surfaces; report mesh parameters.
6. Compare morphology across at least one alternative alpha or smoothing setting.
7. Report z provenance explicitly.

## Few-Shot Example 1: Rigid Serial Sections

**User request**

> Align eight mostly overlapping sections and build a 3D model.

**Agent actions**

```python
paste_report = spateo_paste_align_slices(slices, genes=hvg_genes, alpha=0.1)
adata_3d = spateo_stack_aligned_slices(slices, z_positions=measured_z)
point_cloud = spateo_construct_point_cloud(adata_3d, groupby='annotation')
surface = spateo_reconstruct_surface(point_cloud, method='pyvista', smooth_iterations=10)
morphology = spateo_summarize_3d_morphology(surface, point_cloud)
print(paste_report, morphology)
```

**Expected final-answer style**

> Eight sections were aligned pairwise with PASTE on a common HVG panel; per-pair mapping mass and overlap are reported. Stacking used the recorded z positions. The reconstructed surface gives model-dependent area and volume estimates under the stated mesh parameters, not absolute anatomy.

## Few-Shot Example 2: Partial Non-Rigid Overlap

**User request**

> Sections have missing tissue and local deformation.

**Expected response**

> Use Morpho with `mode='SN-N'` and a positive `partial_robust_level`, then compare against a global refinement. Retain only landmarks supported by both sections; do not claim that unsupported anatomy was recovered.

## Few-Shot Example 3: Invalid Stacking

**User request**

> Stack the unaligned slices with default z spacing.

**Expected response**

> Stop. Stacking only assigns z coordinates; align the slices first and provide measured or explicitly assumed z positions, with the assumption stated in the final answer.

## Troubleshooting

- **Unknown slice order or orientation**: repair metadata before any alignment.
- **Pair report shows low overlap**: switch to Morpho with partial robustness and report the change.
- **Visible chain drift**: run `spateo_global_refine_alignment` and compare.
- **Degenerate surface**: revisit point-cloud density, alpha, and smoothing before computing morphology.
- **Backbone request beyond PrinCurve**: only PrinCurve is registered; use an explicit axis line or an external environment for ElPiGraph.
- **Animation on headless Windows worker**: keep `off_screen=True`.

## Final Answer Contract

Report slice order and count, common gene panel, alignment method and parameters, per-pair and global diagnostics, coordinate keys, z provenance, point-cloud and mesh settings, morphology values with sensitivity, interpolation or backbone settings when used, animation path when produced, figures, and all model-geometry limitations.

## Official Documentation

- Slice alignment tutorial: https://spateo-release.readthedocs.io/en/latest/tutorials/notebooks/3_alignment.html
- 3D reconstruction tutorial: https://spateo-release.readthedocs.io/en/latest/tutorials/notebooks/4_tdr/3D%20Reconstruction.html
- Axis and backbone tutorial: https://spateo-release.readthedocs.io/en/latest/tutorials/notebooks/4_tdr/Axis%26Backbone.html
- Morphology tutorial: https://spateo-release.readthedocs.io/en/latest/tutorials/notebooks/4_tdr/Morpholoy.html
- Interpolation tutorial: https://spateo-release.readthedocs.io/en/latest/tutorials/notebooks/4_tdr/Interpolations.html
- Spateo repository: https://github.com/aristoteleo/spateo-release
- PASTE method paper (Zeira et al., Nature Methods 2022): https://doi.org/10.1038/s41592-022-01459-6
