---
name: scatac_embedding_clustering
description: Build spectral single-cell ATAC-seq representations, neighbor graphs, UMAP visualizations, Leiden clusters, and optional multi-sample batch-corrected embeddings with diagnostics.
when_to_use: Use after scATAC QC and feature construction when the question concerns accessibility-defined cell groups, state structure, or reproducible multi-sample representations.
requires_toolsets: [snapatac2_scatac]
---

# scATAC representation and clustering

## Objective

Construct a reusable low-dimensional representation and cell graph from a prepared scATAC feature matrix. Produce clusters and visualizations while keeping uncorrected and corrected representations separate. This Skill identifies accessibility-defined groups; annotation and regulatory interpretation are downstream tasks.

## Input contract

- Require a prepared tile or peak matrix with stable observation identifiers.
- Require the selected-feature mask and its feature semantics.
- Preserve donor, sample, condition, tissue, and batch labels.
- If integrating samples, require a cross-tabulation showing that technical batch is not perfectly confounded with the biological variable of interest.
- Record the representation, number of components, graph parameters, clustering resolution, and random seed.

## Tool boundary

The registered tools map to:

- `snapatac2_spectral` → `snap.tl.spectral`
- `snapatac2_knn` → `snap.pp.knn`
- `snapatac2_umap` → `snap.tl.umap`
- `snapatac2_leiden` → `snap.tl.leiden`
- `snapatac2_mnc_correct` → `snap.pp.mnc_correct`
- `snapatac2_harmony` → `snap.pp.harmony`

Optional k-means, DBSCAN, and HDBSCAN adapters may be added later, but they must not silently replace the default graph workflow.

## Canonical workflow

```text
validate matrix and selected features
→ spectral embedding
→ optional batch correction with preserved raw embedding
→ nearest-neighbor graph
→ UMAP for visualization
→ Leiden or explicitly selected clustering
→ resolution and seed stability checks
```

For multi-sample data, compare the uncorrected embedding with MNC or Harmony output. If correction is stratified by tissue or another known biological group, record that grouping and do not describe the result as globally batch corrected.

## Parameter decisions

| Item | Decision rule |
|---|---|
| Feature set | Use the selected feature mask from preprocessing; do not select features after inspecting cluster labels. |
| Spectral components | Fix and report the number of components; compare a nearby value if cluster structure is sensitive. |
| Graph | Record neighbor count, metric, and representation used. |
| Clustering | Compare nearby Leiden resolutions and seeds; retain labels only when major groups are stable. |
| Batch correction | Apply only after checking batch versus condition, donor, tissue, and cell labels. |

## Validation

Report:

- eigenvalue or embedding diagnostics;
- neighbor-graph connectivity;
- cluster sizes and stability across seeds or resolutions;
- sample and batch composition of each cluster;
- batch mixing and biological-signal checks for corrected embeddings;
- whether labels are exploratory or supported by independent annotation.

## Stop conditions

Stop or return a conditional result when:

- the selected feature matrix and observation metadata are misaligned;
- the matrix is too sparse to support a stable representation;
- batch is fully confounded with the target condition;
- correction creates clusters that are only batch labels;
- an embedding is being used as evidence for physical lineage or TF activity.

## Interpretation boundary

Spectral coordinates, UMAP, and clusters are representations. They do not prove cell identity, accessibility causality, TF binding, or developmental direction. Use `cell_identity_state`, reference transfer, or the regulatory Skill when those questions are asked.

SnapATAC2 RNA–ATAC `multi_spectral` co-embedding is not part of this standalone Skill; route it through the multimodal integration Unit so it remains distinct from MultiVI and other cross-modal models.

## Required report

Report input matrix type, selected features, representation parameters, graph and clustering parameters, random seeds, cluster stability, batch correction method and confounding checks, uncorrected versus corrected keys, figures, package versions, and limitations.

## References

- Zhang et al., *Nature Methods* (2024), DOI: `10.1038/s41592-023-02139-9`.
- Granja et al., *Nature Genetics* (2021), DOI: `10.1038/s41588-021-00790-6`.
- [SnapATAC2 tutorials](https://snapatac2.scverse.org/tutorials/index.html)
