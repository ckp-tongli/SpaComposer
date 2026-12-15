---
name: celloracle_tf_state_perturbation
description: Use CellOracle to simulate transcription-factor perturbation, estimate cell-state shifts, and compare them with a supported differentiation direction.
when_to_use: Use for cell_fate_perturbation when unperturbed single-cell expression covers the relevant states and a compatible base GRN is available.
requires_toolsets: []
---

# CellOracle Transcription-Factor Perturbation

## Objective

Fit regulatory models for relevant cell states and estimate how a specified transcription-factor perturbation shifts cells in the fitted state space. Use a defensible reference trajectory when interpreting alignment with differentiation.

## Input Contract

- Retain raw counts, state or cluster labels, and a documented low-dimensional embedding in AnnData. The official network tutorial copies its raw count layer to `X` before calling `Oracle.import_anndata_as_raw_count`.
- Use a species-, genome-build-, and identifier-compatible base gene regulatory network (GRN) from a documented resource or matching chromatin accessibility and motif data. Check that the target TF and its candidate targets are represented.
- Require supported root states and pseudotime or a directional field for claims about baseline differentiation. Select the relevant lineage when distinct branches would otherwise be collapsed.

## Canonical Workflow

1. Create a `celloracle.Oracle` object. Import AnnData with the state and embedding names, then supply the base network with `import_TF_data(TF_info_matrix=...)`.
2. Follow the network tutorial for `perform_PCA`, `knn_imputation`, and `get_links`. Choose an imputation neighborhood and GRN grouping that match the sampled state transitions. Document any filtering of the fitted links.
3. Transfer the filtered links with `get_cluster_specific_TFdict_from_Links` as in the perturbation tutorial, then call `fit_GRN_for_simulation` with the corresponding TF dictionary mode.
4. Call `simulate_shift` for the specified TF, followed by `estimate_transition_prob` and `calculate_embedding_shift`. Use the tutorial's random-field comparison and assess arrow stability in sufficiently sampled regions.
5. For alignment analysis, use `celloracle.applications.Gradient_calculator` and `Oracle_development_module` to compare the simulated vector field with the pseudotime-derived reference direction. Use matching grid and density settings and report the selected lineage.

## Reference Code

This scaffold follows the official CellOracle network and perturbation
tutorials. Replace the base GRN, state columns, and embedding with
species-matched inputs.

~~~python
import celloracle as co
import scanpy as sc

adata = sc.read_h5ad("prepared_scRNA.h5ad")
adata.X = adata.layers["raw_count"].copy()
base_grn = co.data.load_mouse_scATAC_atlas_base_GRN()
oracle = co.Oracle()
oracle.import_anndata_as_raw_count(
    adata=adata,
    cluster_column_name="cell_type",
    embedding_name="X_umap",
)
oracle.import_TF_data(TF_info_matrix=base_grn)
oracle.perform_PCA()
oracle.knn_imputation(n_pca_dims=50, k=20, balanced=True, b_sight=160)
links = oracle.get_links(
    cluster_name_for_GRN_unit="cell_type",
    alpha=10,
)
links.filter_links(p=0.001, weight="coef_abs", threshold_number=200)
links.get_network_score()
links.to_hdf5(file_path="celloracle_links.h5")
~~~

Fit state-specific models and simulate a TF perturbation:

~~~python
oracle.get_cluster_specific_TFdict_from_Links(links_object=links)
oracle.fit_GRN_for_simulation(alpha=10)
target_tf = "GATA1"
oracle.simulate_shift(perturb_condition={target_tf: 0.0})
oracle.estimate_transition_prob(n_neighbors=200)
oracle.calculate_embedding_shift(sigma_corr=0.05)
oracle.to_hdf5("celloracle_perturbation.h5")
~~~

For a pseudotime-derived comparison, use the documented development module:

~~~python
from celloracle.applications import Gradient_calculator, Oracle_development_module
gradient = Gradient_calculator(
    oracle_object=oracle,
    pseudotime_key="dpt_pseudotime",
)
gradient.calculate_p_mass(smooth=0.8, n_grid=40, n_neighbors=200)
gradient.calculate_mass_filter(min_mass=0.01)
gradient.transfer_data_into_grid(
    args={"method": "polynomial", "n_poly": 3},
)
gradient.calculate_gradient()
development = Oracle_development_module()
development.load_differentiation_reference_data(gradient_object=gradient)
~~~

Report support counts and sensitivity to embedding, root, neighborhood, and
GRN filtering choices alongside any quiver or development-module figure.

## Validation and Interpretation

- Check target and prior coverage, fitted links by state, population sizes, and whether the transition neighborhood connects defensible states. Compare important results across seeds or neighborhood settings.
- Restrict vector-field interpretation to supported regions and test sensitivity to the embedding and pseudotime root. If the reference direction is unresolved, report the modeled displacement alone.
- Describe field alignment as a model-based tendency. Measured lineage frequencies and perturbation phenotypes require independent observations.

## Final Answer Contract

Report input count layer, base-GRN source and build, embedding, state definitions, fitted network and simulation settings, vector-field outputs, support diagnostics, and any reference direction used.

## Official Documentation

- Network construction and input preparation [CellOracle tutorials](https://morris-lab.github.io/CellOracle.documentation/tutorials/index.html)
- Perturbation and vector-field comparison [In silico perturbation tutorial](https://morris-lab.github.io/CellOracle.documentation/tutorials/simulation.html)
