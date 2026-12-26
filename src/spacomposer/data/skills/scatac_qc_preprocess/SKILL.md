---
name: scatac_qc_preprocess
description: Prepare fragment-based single-cell ATAC-seq data with ATAC-specific quality control, tile or peak matrices, feature selection, doublet scoring, and auditable backed storage.
when_to_use: Use when raw or near-raw scATAC fragments must be converted into a validated feature matrix before embedding, clustering, peak testing, or regulatory interpretation.
requires_toolsets: [snapatac2_scatac]
---

# scATAC QC and preprocessing

## Objective

Convert one or more fragment files into a prepared SnapATAC2-compatible object. Keep raw fragment provenance, sample identifiers, genome build, QC metrics, filtering decisions, selected features, and doublet results as separate auditable artifacts. This Skill prepares data; it does not assign cell identities, cluster cells, call biological contrasts, or infer regulation.

## Input contract

- Require valid fragment files or a documented imported fragment store.
- Require chromosome sizes and an explicit genome build. Fragment coordinates, peak coordinates, gene annotation, and motif resources must use the same build.
- Require unique or explicitly namespaced barcodes when multiple samples are combined.
- Preserve donor, sample, condition, tissue, and batch metadata before filtering.
- Use raw fragment-derived counts for tile or peak matrices. Do not replace them with normalized expression values.

## Tool boundary

The registered `snapatac2_scatac` tools map to the SnapATAC2 APIs:

- `snapatac2_import_fragments` → `snap.pp.import_fragments`
- `snapatac2_fragment_size_metrics` → fragment-size summaries and `snap.pl.frag_size_distr`
- `snapatac2_tss_enrichment` → `snap.metrics.tsse`
- `snapatac2_filter_cells` → `snap.pp.filter_cells`
- `snapatac2_add_tile_matrix` → `snap.pp.add_tile_matrix`
- `snapatac2_make_peak_matrix` → `snap.pp.make_peak_matrix`
- `snapatac2_select_features` → `snap.pp.select_features`
- `snapatac2_scrublet` and `snapatac2_filter_doublets` → `snap.pp.scrublet` and `snap.pp.filter_doublets`
- `snapatac2_create_backed_dataset` → backed `AnnData` or `AnnDataSet` storage

## Canonical workflow

```text
validate fragment and genome metadata
→ import fragments
→ calculate fragment-size and TSS-enrichment metrics
→ define and record cell filters
→ build tile matrix or use a documented peak set
→ select features
→ score and filter doublets
→ save prepared object and QC report
```

Use `snap.pp.add_tile_matrix` before feature selection when no stable peak set is available. Use `snap.pp.make_peak_matrix` only after a peak BED or registered peak set is documented. For many samples, retain per-sample objects and use backed `AnnDataSet` storage rather than silently concatenating incompatible matrices.

## Parameter decisions

| Item | Decision rule |
|---|---|
| TSS and fragment thresholds | Choose thresholds from per-sample distributions and report retained fractions; do not copy PBMC thresholds blindly. |
| Feature count | Record `n_features`, bin size, excluded chromosomes, and any blacklist or whitelist. |
| Doublets | Report both score and probability; define the filtering rule before inspecting biological labels. |
| Sample combination | Namespace barcodes and retain sample or donor IDs. |
| Storage | Use backed mode for large data and record the source and output paths. |

## Stop conditions

Stop before downstream analysis when:

- fragment coordinates and genome build are incompatible;
- barcodes are duplicated across samples without a declared namespace;
- TSS or fragment metrics cannot be computed because the required genome resources are absent;
- no feature matrix can be constructed from the imported object;
- doublet or QC fields are overwritten without preserving the prior report.

## Interpretation boundary

Passing QC does not establish a valid biological replicate, cell identity, or regulatory state. QC filtering can change cell composition, so report pre- and post-filter counts by sample and condition. Do not use this Skill to claim differential accessibility or TF activity.

## Required report

Report fragment sources and checksums, genome build, per-sample cell and fragment counts, TSS and fragment-size summaries, filtering thresholds, selected-feature settings, doublet method and threshold, retained counts, matrix type, backed-object paths, package versions, random seeds, and unresolved QC limitations.

## References

- Zhang et al., *Nature Methods* (2024), DOI: `10.1038/s41592-023-02139-9`.
- Fang et al., *Nature Communications* (2021), DOI: `10.1038/s41467-021-21583-9`.
- [SnapATAC2 tutorials](https://snapatac2.scverse.org/tutorials/index.html)
