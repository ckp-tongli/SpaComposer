---
name: sccube_spatial_simulation
description: Use scCube to prepare synthetic spatial transcriptomes with controlled cell-type layouts, composition, and measurement resolution for downstream benchmarking.
when_to_use: Use when a labeled expression reference and an explicit synthetic tissue design are available for virtual_tissue_construction.
requires_toolsets: []
---

# scCube Synthetic Spatial Tissue Construction

## Objective

Generate synthetic expression, spatial coordinates, and scenario labels for use by downstream spatial analyses. In a layout comparison, vary the intended spatial pattern and verify that cell-type composition, expression scale, and sampling resolution remain comparable across scenarios.

## Input Contract

- Use expression and cell-type or domain labels with a one-to-one match between observations and metadata. For the documented CSV workflow, expression columns are cells and rows are genes. Metadata use `Cell` and `Cell_type` by default.
- State the input expression scale explicitly in `pre_process(is_normalized=...)`. Retain the original data and document the scale of generated expression.
- Specify the cell budget, target composition, layout, dimensionality, resolution, and replicate seeds. Reference-based layout generation also requires compatible annotated spatial coordinates.

## Canonical Workflow

1. Instantiate `scCube` with `from scCube import scCube`. Prepare the reference using the documented `pre_process` workflow or the corresponding AnnData tutorial. Check observation alignment and label coverage.
2. For the two-stage simulation, use `train_vae_and_generate_cell` or the compatible checkpoint workflow `load_vae_and_generate_cell`. Both return metadata followed by expression. Use `target_num` to request counts by cell type when needed.
3. For a reference-free random layout, pass generated expression and metadata to `generate_pattern_random`. The spatial pattern methods documented here return expression followed by metadata. Set `spatial_dim` and the layout seed explicitly.
4. For a defined geometry, follow the customized-pattern notebook. Use the matching entry point, such as `generate_pattern_custom_mixing`, `generate_pattern_custom_cluster`, or `generate_pattern_custom_ring`. These workflows can generate expression as part of their operation. Compare realized composition and expression across layouts before claiming a layout-only contrast.
5. If the target observation is a multi-cell spot, follow `generate_spot_data_random` and retain the returned spot index alongside the spot expression and metadata. At single-cell resolution, preserve cell-level coordinates and labels.

## Reference Code

The scCube implementation has separate GPL-3.0 terms. Use the linked API
documentation for release-specific calls. This SpaComposer adapter checks
the two return orders above and aligns metadata with expression by ID.
It accepts the documented genes-by-cells CSV convention.

~~~python
def unpack_scenario(pair, *, metadata_first, id_key="Cell", label_key="Cell_type"):
    metadata, expression = pair if metadata_first else pair[::-1]
    labels = metadata.set_index(id_key, verify_integrity=True)
    cells = expression.columns
    if cells.has_duplicates or cells.hasnans or labels.index.hasnans:
        raise ValueError("Cell IDs must be present and unique")
    if not len(cells) or set(cells) != set(labels.index):
        raise ValueError("Check expression orientation and metadata coverage")
    aligned = labels.loc[cells]
    if aligned[label_key].isna().any():
        raise ValueError("Missing scenario labels")
    return expression, aligned, aligned[label_key].value_counts().to_dict()
~~~

Pass metadata_first=True for the documented generation pair and False for
the documented spatial pattern pair. Verify this convention against the
installed release. Preserve IDs when exporting the aligned table.

## Validation and Interpretation

- Match expression, coordinate, and label records by unique cell or spot ID. Check finite coordinates, realized type counts, spatial density, marker-expression distributions, and the intended layout.
- Compare scenarios across simulation replicates with independent seeds. If a pair reuses the same simulated profiles, record the design and preserve the pairing in downstream evaluation.
- Treat the specified layout and simulated cell or spot membership as ground truth for the simulation. Keep biological anatomy and real perturbation responses outside those claims.

## Final Answer Contract

Report the reference, package version or commit, generation mode, seed, scenario settings, realized composition, fidelity checks, and output locations. An AnnData export can carry aligned coordinates in `obsm["spatial"]` and explicit simulation labels in `obs`. Preserve the scenario configuration separately.

## Official Documentation

- API reference and input formats [scCube API](https://github.com/ZJUFanLab/scCube/blob/main/tutorial/API.md)
- Defined layouts [Customized basis-pattern notebook](https://github.com/ZJUFanLab/scCube/blob/main/tutorial/customized_basis_patterns.ipynb)
- Spot-level simulation [Spot-based tutorial](https://github.com/ZJUFanLab/scCube/blob/main/tutorial/demo_spot.ipynb)
