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

The following templates follow the official scCube API. Confirm the installed
version and returned table schemas before connecting outputs to another Unit.

### Prepare a reference and generate expression

~~~python
import pandas as pd
from scCube import scCube

# The documented CSV layout has genes as rows and cells as columns.
# Metadata contains Cell and Cell_type columns.
sc_data = pd.read_csv("reference_expression.csv", index_col=0)
sc_meta = pd.read_csv("reference_metadata.csv")
assert sc_meta["Cell"].is_unique
assert set(sc_meta["Cell"]) == set(sc_data.columns)

model = scCube()
sc_adata = model.pre_process(
    sc_data=sc_data,
    sc_meta=sc_meta,
    is_normalized=False,
)

generated_meta, generated_data = model.train_vae_and_generate_cell(
    sc_adata=sc_adata,
    celltype_key="Cell_type",
    cell_key="Cell",
    target_num={"A": 1000, "B": 1000},
    batch_size=512,
    epoch_num=10000,
    lr=0.0001,
    hidden_size=128,
    save_model=True,
    save_path="models",
    project_name="reference_v1",
    used_device="cuda:0",
)
~~~

To use a saved VAE, replace the training call with the official loading
interface:

~~~python
generated_meta, generated_data = model.load_vae_and_generate_cell(
    sc_adata=sc_adata,
    celltype_key="Cell_type",
    cell_key="Cell",
    target_num={"A": 1000, "B": 1000},
    hidden_size=128,
    load_path="models/reference_v1",
    used_device="cuda:0",
)
~~~

### Generate a controlled spatial scenario

~~~python
generated_data, generated_meta = model.generate_pattern_random(
    generate_sc_data=generated_data,
    generate_sc_meta=generated_meta,
    celltype_key="Cell_type",
    set_seed=True,
    seed=2026,
    spatial_cell_type=["A", "B"],
    spatial_dim=2,
    spatial_size=30,
    delta=25,
    lamda=0.75,
)
assert len(generated_data) == len(generated_meta)
assert generated_meta["Cell"].is_unique
~~~

For a named geometry, use the matching official custom-pattern function and
preserve all design parameters:

~~~python
generated_data, generated_meta = model.generate_pattern_custom_cluster(
    sc_adata=sc_adata,
    generate_cell_num=2000,
    celltype_key="Cell_type",
    cell_key="Cell",
    set_seed=True,
    seed=2026,
    spatial_size=30,
    select_celltype=["A", "B"],
    shape_list=["Circle"],
    cluster_celltype_list=[["A"]],
    cluster_purity_list=[[0.9]],
    infiltration_celltype_list=[["B"]],
    infiltration_prop_list=[[0.1]],
    background_celltype=["B"],
    center_x_list=[15],
    center_y_list=[15],
    a_list=[8],
    b_list=[8],
    theta_list=[0.0],
    scale_value_list=[4.8],
    twist_value_list=[0.5],
    hidden_size=128,
    load_path="models/reference_v1",
    used_device="cuda:0",
)
~~~

Check realized labels, counts, coordinates, and marker distributions before
claiming a layout-only contrast. Save the scenario settings with the outputs.

~~~python
generated_meta.to_csv("scenario_01_metadata.csv", index=False)
generated_data.to_csv("scenario_01_expression.csv")
~~~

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
