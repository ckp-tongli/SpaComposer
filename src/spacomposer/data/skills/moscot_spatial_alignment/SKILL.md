---
name: moscot_spatial_alignment
description: Prepare and solve a moscot AlignmentProblem for multiple spatial transcriptomics sections, then generate warp or affine aligned coordinates and validate anatomy, displacement, and parameter sensitivity. Use this skill for section-to-section registration within one AnnData. Do not use it for scRNA-to-space mapping, arbitrary image registration, or three-dimensional reconstruction without known section order and spacing.
when_to_use: Use for fused-Gromov-Wasserstein alignment of spatial sections with a sequential or reference-star policy.
requires_toolsets: [scanpy_basic, moscot_transport]
---

# Moscot Spatial Alignment

## Objective

Use within-section spatial geometry and, optionally, a shared expression representation to estimate section couplings. Interpolate those couplings into aligned coordinates using either nonlinear barycentric warp or affine alignment.

## Input Contract

- Store all sections in one `AnnData` with non-missing `obs[batch_key]`.
- Preserve the biological section order in the categorical batch order for sequential alignment.
- Require finite 2D or 3D coordinates in `obsm[spatial_key]`.
- Use `joint_attr` only when the representation has the same biological meaning across sections.
- Identify anatomical landmarks or labels for validation before solving.
- Preserve original coordinates; write each alignment to a new `obsm` key.

## Method Decisions

| Decision | Use |
|---|---|
| `policy='sequential'` | Align adjacent ordered sections and interpolate to a selected reference |
| `policy='star'` | Align every section directly to one declared reference |
| `mode='warp'` | Nonlinear barycentric coordinate warp; more flexible, more distortion risk |
| `mode='affine'` | Rotation, translation, scaling, and shear summarized by affine metadata |
| Lower `alpha` | More influence from the shared linear expression term |
| Higher `alpha` | More influence from within-section spatial geometry |

Do not select alpha or mode only by visual overlap. Validate landmarks and biological structures.

## Assignment Contract

```python
alignment_problem = moscot_prepare_alignment_problem(adata, batch_key='section')
solve_report = moscot_solve_problem(alignment_problem, alpha=0.5)
alignment_report = moscot_align_slices(
    alignment_problem, reference='section_2', key_added='X_moscot_aligned'
)
alignment_figure = scanpy_plot_embedding(
    adata, basis='moscot_aligned', colors=['section']
)
```

The alignment report must not replace the problem or AnnData.

## Canonical Workflow

```python
state = scanpy_describe_adata(adata)
print(adata.obs['section'].value_counts(sort=False))
print({'spatial_shape': list(adata.obsm['spatial'].shape), 'obsm': state['obsm']})

alignment_problem = moscot_prepare_alignment_problem(
    adata,
    batch_key='section',
    spatial_key='spatial',
    joint_attr='',
    policy='sequential',
    reference='',
    normalize_spatial=True,
    cost='sq_euclidean',
)

solve_report = moscot_solve_problem(
    alignment_problem,
    alpha=0.5,
    epsilon=0.01,
    tau_a=1.0,
    tau_b=1.0,
    rank=-1,
    scale_cost='mean',
    max_iterations=2000,
)
print(solve_report)

alignment_report = moscot_align_slices(
    alignment_problem,
    reference='2',
    mode='warp',
    spatial_key='spatial',
    key_added='X_moscot_warp_a05',
    overwrite=False,
)
print(alignment_report)

alignment_figure = scanpy_plot_embedding(
    adata,
    basis='moscot_warp_a05',
    colors=['section', 'cell_type'],
    point_size=8.0,
)
```

## Interpret Reports

### Solve report

- Require `problem_kind='alignment'`.
- Verify every expected section pair and coupling shape.
- Require `all_converged=True`.
- Report alpha, epsilon, tau, rank, and cost scale.

### Alignment report

- `stored_at` identifies the new coordinate key.
- `shape` must equal `[adata.n_obs, spatial_dimensions]`.
- `reference` and `mode` must match the planned analysis.
- `mean_displacement` and `max_displacement` are diagnostics, not alignment accuracy.
- `sections[*].centroid` can detect failed interpolation or gross offsets; coincident centroids alone do not prove anatomical alignment.

## Validation Checklist

1. Plot original and aligned coordinates with section and anatomy labels.
2. Confirm the reference section remains in the intended coordinate frame.
3. Inspect known landmarks, boundaries, layer order, holes, and partial overlap.
4. Compare alpha 0.5 with a more geometry-weighted value such as 0.9.
5. Compare warp and affine outputs when deformation drives the conclusion.
6. Check for fold-over, excessive compression, implausible mixing, and large displacement outliers.
7. For sequential alignment, report possible accumulated chain error.

## Few-Shot Example 1: Sequential Warp

**User request**

> Align three ordered spatial sections to section 2 using moscot.

**Illustrative result; replace values with actual output**

```text
problem_kind=alignment
solutions=[s1->s2 converged, s2->s3 converged]
alignment.shape=[15000, 2]
reference=2
mode=warp
mean_displacement=0.42 normalized coordinate units
```

**Expected final-answer style**

> Both adjacent-section couplings converged and were interpolated to section 2 with warp mode. The aligned matrix contains 15,000 two-dimensional coordinates. Landmark order was preserved across sections, although displacement is reported in normalized coordinate units and does not itself measure registration accuracy.

## Few-Shot Example 2: Alpha Sensitivity

**User request**

> The alpha 0.5 and alpha 0.9 alignments disagree. Which is correct?

Create different keys and compare anatomy:

```python
report_a05 = moscot_align_slices(
    alignment_problem_a05,
    reference='2',
    mode='warp',
    key_added='X_moscot_warp_a05',
)
report_a09 = moscot_align_slices(
    alignment_problem_a09,
    reference='2',
    mode='warp',
    key_added='X_moscot_warp_a09',
)
```

Do not choose the alignment with the smallest displacement or greatest overlap. Prefer the one supported by independent landmarks and report unresolved sensitivity.

## Few-Shot Example 3: Wrong Section Order

If categorical section order is anatomical `1, 3, 2`, stop and correct metadata before sequential prepare. Moscot follows the declared policy; it cannot infer the true section order from filenames.

## Troubleshooting

- **Star policy without reference**: provide a valid section category.
- **Reference type mismatch**: use the exact category type/value stored in `obs`.
- **Output key exists**: create a versioned key; overwrite only deliberately.
- **Non-converged pair**: do not call align until all required couplings converge.
- **Long-chain distortion**: compare star alignment or external landmarks.
- **Warp folds anatomy**: use affine or stronger regularization and report the limitation.

## Final Answer Contract

Report section order and sizes, coordinate source and units, policy/reference, joint representation, alpha/epsilon/tau/rank, pairwise convergence, warp/affine mode, output key and displacement summaries, landmark validation, parameter sensitivity, figures, and the distinction between modeled registration and anatomical ground truth.

## Official Documentation

- Spatial alignment tutorial: https://moscot.readthedocs.io/en/latest/notebooks/tutorials/300_spatial_alignment.html
- AlignmentProblem API: https://moscot.readthedocs.io/en/latest/user/genapi/moscot.problems.space.AlignmentProblem.html
- Moscot user API: https://moscot.readthedocs.io/en/latest/user/index.html
