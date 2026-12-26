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

The [CellOracle license](https://github.com/morris-lab/CellOracle/blob/master/LICENSE)
restricts use to non-commercial academic purposes. Confirm permission before
using the package or associated resources. Follow the linked documentation
for the installed release. This SpaComposer preflight checks the input
contract before handing data to an authorized installation.

~~~python
def check_oracle_inputs(adata, label, embedding, count_layer, prior_genes):
    from collections import Counter
    import numpy as np

    if count_layer not in adata.layers or adata.layers[count_layer].shape != adata.shape:
        raise ValueError("Expected an observation-aligned counts layer")
    coords = np.asarray(adata.obsm[embedding])
    if coords.ndim != 2 or len(coords) != adata.n_obs or not np.isfinite(coords).all():
        raise ValueError("Check embedding dimensions and missing values")
    groups = adata.obs[label]
    if groups.isna().any() or not adata.var_names.is_unique:
        raise ValueError("Check state labels and gene identifiers")
    covered = set(prior_genes).intersection(adata.var_names)
    if not covered:
        raise ValueError("The prior and expression matrix share no gene identifiers")
    return {"shared_genes": len(covered), "observations_by_state": dict(Counter(groups))}
~~~

Record the prior's source and terms alongside these diagnostics. Coverage
alone does not validate the regulatory model.

## Validation and Interpretation

- Check target and prior coverage, fitted links by state, population sizes, and whether the transition neighborhood connects defensible states. Compare important results across seeds or neighborhood settings.
- Restrict vector-field interpretation to supported regions and test sensitivity to the embedding and pseudotime root. If the reference direction is unresolved, report the modeled displacement alone.
- Describe field alignment as a model-based tendency. Measured lineage frequencies and perturbation phenotypes require independent observations.

## Final Answer Contract

Report input count layer, base-GRN source and build, embedding, state definitions, fitted network and simulation settings, vector-field outputs, support diagnostics, and any reference direction used.

## Official Documentation

- Network construction and input preparation [CellOracle tutorials](https://morris-lab.github.io/CellOracle.documentation/tutorials/index.html)
- Perturbation and vector-field comparison [In silico perturbation tutorial](https://morris-lab.github.io/CellOracle.documentation/tutorials/simulation.html)
