---
name: scatac_regulatory_interpretation
description: Interpret scATAC regions with gene-activity proxies, promoter coverage, motif enrichment, and candidate region-gene-TF networks while preserving the distinction between association and causal regulation.
when_to_use: Use after a documented scATAC peak or differential-region result when the question asks which genes or transcription factors may explain an accessibility pattern.
requires_toolsets: [snapatac2_scatac]
---

# scATAC regulatory interpretation

## Objective

Turn accessible-region results into bounded regulatory hypotheses. Combine gene-activity proxies, coverage, sequence motif enrichment, and region-gene-TF network evidence only when their inputs and genome build are explicit. Do not report inferred edges as direct binding or causal regulation.

## Input contract

- Require a peak matrix or documented foreground and background region sets.
- Require genome annotation, genome FASTA, and motif resources with the same build as the peaks.
- Declare the peak-to-gene distance window, motif collection, motif threshold, background universe, and multiple-testing procedure.
- If a matched RNA matrix is used for correlation or regression, verify identical observation IDs and order.
- Keep gene activity separate from measured RNA expression and label imputed or predicted values.

## Tool boundary

The registered tools map to:

- `snapatac2_make_gene_matrix` → `snap.pp.make_gene_matrix`
- `snapatac2_coverage` → `snap.pl.coverage`
- `snapatac2_motif_enrichment` → `snap.tl.motif_enrichment`
- `snapatac2_init_region_gene_network` → `snap.tl.init_network_from_annotation`
- `snapatac2_add_tf_binding` → `snap.tl.add_tf_binding`
- `snapatac2_link_tf_to_gene` → `snap.tl.link_tf_to_gene`
- `snapatac2_add_cor_scores` and `snapatac2_add_regr_scores` → network edge scoring
- `snapatac2_prune_network` and `snapatac2_pagerank` → bounded graph filtering and regulator ranking

## Canonical workflow

```text
select and document foreground/background regions
→ compute gene-activity matrix when required
→ inspect promoter or region coverage
→ test motif enrichment with an explicit background
→ build region-gene candidate edges
→ add motif-supported TF-region edges
→ score and prune candidate network
→ compare with independent RNA or functional evidence when available
```

`make_gene_matrix` produces an accessibility-derived proxy using gene regulatory domains. It is useful for annotation and cross-modal comparison but is not a measured transcriptome. `motif_enrichment` tests sequence-level motif occurrence; it does not test protein binding.

## Evidence hierarchy

Keep the following claims separate:

```text
gene activity proxy            ≠ measured RNA expression
motif occurrence               ≠ TF binding
region-gene proximity          ≠ functional regulation
correlation or regression      ≠ causal regulation
graph centrality               ≠ biological driver
```

Use terms such as `candidate regulator`, `motif-supported region`, and `hypothesis-generating network`. Stronger claims require independent RNA, perturbation, ChIP/CUT&Tag, reporter, or other orthogonal evidence.

## Parameter decisions

| Item | Decision rule |
|---|---|
| Gene activity | Record annotation source, upstream/downstream windows, gene-body setting, and feature coverage. |
| Motif background | Use a declared genomic background matched for region properties where possible. |
| Region-gene links | Record genome build, distance windows, and whether links are proximity-only or additionally scored. |
| Network scoring | Report correlation or regression method, matched observations, regularization, and any graph pruning rule. |
| Multiple testing | Apply correction within each declared motif or region family and report the tested universe. |

## Stop conditions

Stop or downgrade the claim when:

- genome build or motif coordinates are incompatible;
- a background region set is missing or inappropriate;
- gene activity is presented as RNA measurement;
- motif enrichment is presented as TF binding;
- the network lacks observation alignment for correlation or regression;
- the result is called causal without orthogonal or perturbation evidence.

## Required report

Report peak and region sources, genome build, annotation and FASTA paths, motif database and thresholds, foreground/background definitions, gene-activity parameters, coverage regions, network construction and scoring methods, pruning rules, top candidate regulators, external validation, figures, and limitations.

## References

- Zhang et al., *Nature Methods* (2024), DOI: `10.1038/s41592-023-02139-9`.
- Granja et al., *Nature Genetics* (2021), DOI: `10.1038/s41588-021-00790-6`.
- Stuart et al., *Nature Methods* (2021), DOI: `10.1038/s41592-021-01282-5`.
- [SnapATAC2 tutorials](https://snapatac2.scverse.org/tutorials/index.html)
