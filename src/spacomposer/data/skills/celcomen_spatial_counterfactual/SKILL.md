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

This is a compact adaptation of the official Xenium tutorial. Keep its
version-specific simulator optimization loop with the execution script.

~~~python
import numpy as np
import scanpy as sc
import torch
from scipy.spatial.distance import cdist
from sklearn.neighbors import kneighbors_graph

from celcomen.datareaders.datareader import get_dataset_loaders
from celcomen.models.celcomen import celcomen
from celcomen.models.simcomen import simcomen
from celcomen.training_plan.train import train
from celcomen.utils.helpers import calc_sphex, normalize_g2g

adata = sc.read_h5ad("cell_resolved_counts.h5ad")
spatial_key, sample_key = "spatial", "sample"
hvgs = list(adata.var_names[:1000])  # replace with a declared feature set
k, distance, seed = 6, 15, 0
device = "cuda" if torch.cuda.is_available() else "cpu"
assert spatial_key in adata.obsm and sample_key in adata.obs
assert np.isfinite(adata.obsm[spatial_key]).all()

dataloader = get_dataset_loaders(
    "cell_resolved_counts.h5ad",
    sample_id_name=sample_key,
    n_neighbors=k,
    distance=distance,
    device=device,
    verbose=False,
)
n = len(hvgs)
model = celcomen(input_dim=n, output_dim=n, n_neighbors=k, seed=seed).to(device)
g2g = np.random.default_rng(seed).uniform(size=(n, n)).astype("float32")
g2g = normalize_g2g((g2g + g2g.T) / 2)
model.set_g2g(torch.from_numpy(g2g).to(device))
model.set_g2g_intra(torch.from_numpy(g2g).to(device))
losses = train(200, 0.1, model, dataloader, zmft_scalar=0.1,
               seed=seed, device=device)
~~~

Mark the focal cell and its spatial support explicitly:

~~~python
target_gene = "GENE_A"
target_cells = adata.obs.index[adata.obs["cell_type"].eq("focal")][:1]
target_mask = adata.obs.index.isin(target_cells).to_numpy()
if target_mask.sum() != 1 or target_gene not in adata.var_names:
    raise ValueError("Need one target cell and a measured target gene")
coords = np.asarray(adata.obsm[spatial_key])
distances = cdist(coords[target_mask], coords)[0]
adata.obs["perturbed"] = "unperturbed"
adata.obs.loc[target_mask, "perturbed"] = "perturbed"
adata.obs.loc[(distances > 0) & (distances < 30), "perturbed"] = "neighbors"
~~~

Use a separate simulator with the fitted weights. Keep edited input and
predicted expression in separate layers:

~~~python
expr = torch.as_tensor(adata[:, hvgs].X.toarray(), dtype=torch.float32)
norm = torch.sqrt((expr ** 2).sum(1)).reshape(-1, 1)
base_expr = expr / norm.clamp_min(torch.finfo(expr.dtype).eps)
edges = kneighbors_graph(coords, k, include_self=False).todense()
edge_index = torch.from_numpy(np.array(np.where(edges))).long().to(device)
simulator = simcomen(input_dim=n, output_dim=n, n_neighbors=k, seed=seed)
simulator.set_g2g(model.conv1.lin.weight.detach().clone())
simulator.set_g2g_intra(model.lin.weight.detach().clone())
simulator.set_sphex(
    torch.from_numpy(calc_sphex(base_expr).detach().cpu().numpy().astype("float32"))
)
simulator = simulator.to(device)

# Follow the official notebook's version-matched optimization loop here.
simulator.eval()
predicted_expression = simulator.gex.detach().cpu().numpy()
adata.layers["celcomen_counterfactual"] = predicted_expression
adata.layers["expr_diff"] = predicted_expression - base_expr.cpu().numpy()
~~~

The official notebook shows the target edit as a commented example. An
adapted script must verify that the perturbation was actually encoded before
interpreting expr_diff.

## Validation and Interpretation

- Inspect fit convergence and stable model output across seeds or supported graph scales. Report the no-edit comparison alongside the modeled perturbation.
- Treat responses as conditional on the graph, measured panel, and model. Every experimental or causal claim needs separate evidence. Multi-cell spot measurements support a spot-level interpretation.

## Final Answer Contract

Report data resolution, coordinate and sample keys, raw-count provenance, gene panel, graph settings, model version, focal comparison, simulation diagnostics, and the outputs for focal and neighbor populations.

## Official Documentation

- End-to-end workflow [Xenium tutorial](https://github.com/Teichlab/celcomen/blob/main/Tutorial_Celcomen_on_Xenium.ipynb)
- Package API [Celcomen documentation](https://celcomen.readthedocs.io/en/latest/)
- Study workflows [Author reproduction repository](https://github.com/stathismegas/celcomen_reproducibility)
