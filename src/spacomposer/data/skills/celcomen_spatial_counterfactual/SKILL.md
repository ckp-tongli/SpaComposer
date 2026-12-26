---
name: celcomen_spatial_counterfactual
description: Use Celcomen to fit intra- and intercellular regulation in spatial transcriptomics and compare modeled focal and neighbor responses to a local perturbation.
when_to_use: Use for spatial_perturbation_prediction when raw cell-resolved spatial counts, coordinates, and a defined local scenario are available.
requires_toolsets: []
---

# Celcomen Spatial Counterfactuals

## Objective

Fit spatial regulation from observed sections and simulate a specified local expression change. Quantify predicted responses for focal and surrounding cells on explicit spatial supports.

## Input Contract

- Provide a counts-based AnnData object with finite observation-aligned `obsm["spatial"]` coordinates and a section or sample key. Keep raw input counts and follow the tutorial's model-specific transformations within its fitting and simulation workflow.
- Fix the feature set and gene order across observed and counterfactual analyses. Verify that the nominated target is covered and that observations have nonzero signal on the selected panel.
- State coordinate units, graph scale, focal cells, comparison contexts, and how proximal and distal cells are defined. Evaluate independent sections as separate sampling units.

## Canonical Workflow

1. Follow the official Xenium notebook to prepare the count object and construct the graph loader with `celcomen.datareaders.datareader.get_dataset_loaders`. Record the sample key, `n_neighbors`, distance setting, and model device. Check for graph edges crossing independent sections.
2. Instantiate `celcomen.models.celcomen.celcomen` with matching gene dimensions and neighborhood parameters. Fit the baseline with `celcomen.training_plan.train.train`. Retain the fit diagnostics and fitted intra- and intercellular weights.
3. Use a separate counterfactual object. The notebook imports `simcomen` from `celcomen.models.simcomen` and transfers the fitted weights into that simulator. Its `set_g2g` and `set_g2g_intra` methods hold the fitted weights fixed during prediction. Follow the version-matched notebook and reproduction code for expression initialization and optimization.
4. Check that the selected counterfactual is actually encoded in the simulation input and record whether the edited value is only initialized or constrained. In the Xenium notebook the proposed expression edit is commented out, and the `obs["perturbed"]` field marks cells for stratification.
5. Use matched unedited and counterfactual runs to quantify expression differences under identical fit and graph settings. Preserve the tutorial-style within-run `expr_diff` separately if used. Report focal, proximal, and distal summaries on the modeled expression scale.

## Reference Code

The Celcomen package and its tutorial have separate GPL-3.0 terms. See the
linked notebook for version-specific training and simulation code. The
following SpaComposer check compares labelled outputs after both runs.
Use tables with observation IDs as rows and feature IDs as columns.

~~~python
def compare_predictions(reference, scenario, sample_ids):
    import numpy as np

    if not reference.index.is_unique or not reference.columns.is_unique:
        raise ValueError("Duplicate observation or feature IDs")
    if not scenario.index.equals(reference.index) or not scenario.columns.equals(reference.columns):
        raise ValueError("Align observations and feature order before computing differences")
    sections = sample_ids.reindex(reference.index)
    if sections.isna().any():
        raise ValueError("Missing sample assignments")
    delta = scenario - reference
    if not np.isfinite(delta.to_numpy()).all():
        raise ValueError("Non-finite model output")
    return delta, delta.groupby(sections, observed=True).mean()
~~~

Keep the full per-observation result for the planned spatial contrasts.
A sample-level mean alone cannot establish a local response.

## Validation and Interpretation

- Inspect fit convergence and stable model output across seeds or supported graph scales. Report the no-edit comparison alongside the modeled perturbation.
- Treat responses as conditional on the graph, measured panel, and model. Every experimental or causal claim needs separate evidence. Multi-cell spot measurements support a spot-level interpretation.

## Final Answer Contract

Report data resolution, coordinate and sample keys, raw-count provenance, gene panel, graph settings, model version, focal comparison, simulation diagnostics, and the outputs for focal and neighbor populations.

## Official Documentation

- End-to-end workflow [Xenium tutorial](https://github.com/Teichlab/celcomen/blob/main/Tutorial_Celcomen_on_Xenium.ipynb)
- Package API [Celcomen documentation](https://celcomen.readthedocs.io/en/latest/)
- Study workflows [Author reproduction repository](https://github.com/stathismegas/celcomen_reproducibility)
