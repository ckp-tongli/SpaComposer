---
name: cpa_perturbation_response
description: Use the Compositional Perturbation Autoencoder to predict single-cell expression under specified perturbations, combinations, doses, and supported cell contexts.
when_to_use: Use for transcriptional_perturbation_prediction when labeled perturbation experiments with controls or a compatible trained CPA model support the requested prediction.
requires_toolsets: []
---

# CPA Perturbation Response Prediction

## Objective

Predict expression in a declared perturbation condition and evaluate the prediction against measured held-out conditions and a simple baseline. State whether the intended generalization is across doses, combinations, or cell contexts.

## Input Contract

- Provide AnnData with expression, a matched control group, perturbation labels, and relevant dose and cell-context covariates. Preserve sample or well identifiers for split construction and evaluation.
- Specify the expression layer and likelihood together. For a count-based model, preserve raw counts and indicate this explicitly in `CPA.setup_anndata`.
- Follow the selected tutorial's perturbation and dose encoding. Align component names and doses in combinations, and keep dose units and transforms consistent.
- For a pretrained model, confirm the gene panel and order, perturbation vocabulary, covariates, and compatible expression scale. A request based solely on untreated observations remains conditional until supported perturbation data or a compatible model are available.

## Canonical Workflow

1. Create an explicit split before training. Withhold whole perturbation, dose, or context combinations as requested. Keep held-out labels and outcomes outside model tuning and outcome-dependent feature selection.
2. Import `cpa` from the `cpa-tools` package and call `cpa.CPA.setup_anndata` with the documented `perturbation_key`, `control_group`, expression layer, and relevant metadata. Use `dosage_key`, `categorical_covariate_keys`, and `max_comb_len` when appropriate.
3. Instantiate `cpa.CPA` with the intended `split_key` and label names. Fit with `model.train` and retain the model, split assignments, and training diagnostics.
4. For a counterfactual, follow `CPA.predict` and the matching tutorial to supply compatible control expression with the requested treatment metadata. Ensure the registered expression source is the control input and preserve observed outcomes separately for evaluation. The documented `model.predict(...)` writes predictions to `adata.obsm["CPA_pred"]`.
5. Compare predicted and measured condition-level expression and change from matched controls. Use a control-mean baseline and, where the design supports it, an additive single-treatment baseline. Report performance for each held-out scenario and retain split and sample definitions.

## Reference Code

This follows the official combinatorial-perturbation tutorial. Replace the
metadata keys and hyperparameters with those in the supplied AnnData.

~~~python
import cpa
import scanpy as sc

adata = sc.read_h5ad("perturbation_screen.h5ad")
assert "counts" in adata.layers
assert {"condition_ID", "cell_type", "split_1ct_MEC"} <= set(adata.obs.columns)
cpa.CPA.setup_anndata(
    adata,
    perturbation_key="condition_ID",
    dosage_key="log_dose",
    control_group="CONTROL",
    batch_key=None,
    layer="counts",
    is_count_data=True,
    categorical_covariate_keys=["cell_type"],
    deg_uns_key="rank_genes_groups_cov",
    deg_uns_cat_key="cov_drug_dose",
    max_comb_len=2,
)
model = cpa.CPA(
    adata=adata,
    split_key="split_1ct_MEC",
    train_split="train",
    valid_split="valid",
    test_split="ood",
    **ae_hyperparameters,
)
model.train(max_epochs=300, batch_size=128, use_gpu=True,
            early_stopping=True)
~~~

For a counterfactual prediction, keep the expression input separate from the
measured held-out outcome. The documented method writes predictions to
adata.obsm["CPA_pred"]:

~~~python
adata.obsm["X_true"] = adata.X.copy()
# Construct target rows with control expression and target metadata.
# Do not copy treated expression into the counterfactual input.
model.predict(adata, batch_size=1024, n_samples=20, return_mean=True)
predicted = adata.obsm["CPA_pred"]
~~~

Evaluate held-out rows against measured counts and a control-mean baseline:

~~~python
import numpy as np
truth = held_out.layers["counts"].toarray()
prediction = predicted[held_out_mask]
control_mean = controls.layers["counts"].toarray().mean(axis=0)
baseline = np.broadcast_to(control_mean, truth.shape)
rmse_model = np.sqrt(np.mean((prediction - truth) ** 2))
rmse_baseline = np.sqrt(np.mean((baseline - truth) ** 2))
print({"rmse_model": rmse_model, "rmse_control_mean": rmse_baseline})
~~~

Before using a trained model, verify its gene panel, perturbation vocabulary,
dose encoding, and categorical covariates.

## Validation and Interpretation

- Predicting from treated expression tests reconstruction. Check counterfactual inputs before assigning a prediction result to a held-out perturbation.
- Align identifiers and report matched controls, training coverage, and measured held-out conditions. Without suitable measured conditions, propose validation and report the extrapolation as model-based.
- Report expression responses on the model's stated scale. Distinguish prediction accuracy from evidence about causal pathways, lineage, or spatial propagation.

## Final Answer Contract

Report the model and version, expression source, treatment and dose encoding, covariates, matched controls, split logic, prediction arrays, measured comparators, and baseline results.

## Official Documentation

- Model setup and prediction [CPA API](https://cpa-tools.readthedocs.io/en/latest/api/index.html)
- Training and evaluation for held-out combinations [Combination perturbation tutorial](https://cpa-tools.readthedocs.io/en/latest/tutorials/combosciplex.html)
- Counterfactual inputs and output location [CPA.predict](https://cpa-tools.readthedocs.io/en/latest/api/reference/cpa.CPA.predict.html)
