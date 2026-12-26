---
name: scatac_peak_differential
description: Call and merge scATAC peaks, construct peak matrices, screen marker regions, and test differential accessibility with explicit groups, thresholds, and evidence boundaries.
when_to_use: Use when the scientific question asks which genomic regions differ in accessibility between scATAC cell groups, states, samples, or conditions.
requires_toolsets: [snapatac2_scatac]
---

# scATAC peak and differential-accessibility analysis

## Objective

Define a reproducible accessible-region set and compare accessibility between explicit groups. Keep peak discovery, marker screening, and formal differential testing as separate stages and artifacts. This Skill does not infer enhancer function or causal regulation.

## Input contract

- Require fragments or a valid fragment-derived matrix and a matching genome build.
- Require explicit cell groups, state labels, or sample-level contrasts.
- Preserve donor and sample identifiers even when the primary comparison is cell-level.
- Declare peak-calling parameters, feature filters, minimum effect size, detection threshold, direction, and multiple-testing correction.
- State whether the result is exploratory cell-group screening or a replicate-aware sample-level claim.

## Tool boundary

The registered tools map to:

- `snapatac2_macs3` → `snap.tl.macs3`
- `snapatac2_merge_peaks` → `snap.tl.merge_peaks`
- `snapatac2_make_peak_matrix` → `snap.pp.make_peak_matrix`
- `snapatac2_marker_regions` → `snap.tl.marker_regions`
- `snapatac2_diff_test` → `snap.tl.diff_test`

## Canonical workflow

```text
define groups and genome build
→ call peaks per declared group or replicate
→ merge peaks with provenance
→ build cell-by-peak matrix
→ screen marker regions
→ run explicit differential-accessibility test
→ adjust for multiple testing and report effect sizes
```

Use `marker_regions` as a candidate screen. Use `diff_test` only after the two groups, direction, feature filters, and effect threshold have been fixed. Retain the full result table, not only significant peaks.

## Statistical boundary

The current SnapATAC2 `diff_test` workflow compares explicit cell groups with feature filtering and a logistic-regression likelihood-ratio test. Its current wrapper does not implement covariates. Therefore:

- do not call it donor-aware or sample-level inference;
- do not treat cells as independent biological replicates;
- do not claim that a significant region is a validated enhancer;
- use an external replicate-aware method when donor or sample-level inference is required;
- report the sample structure and the fact that the cell-level result is exploratory.

## Parameter decisions

| Item | Decision rule |
|---|---|
| Peak calling | Keep group, replicate, genome, MACS3 parameters, and merged-peak provenance. |
| Detection filter | Predefine minimum detection fraction and minimum log fold change. |
| Direction | Use positive, negative, or both explicitly. |
| Multiple testing | Use BH-adjusted values and report the tested feature universe. |
| Replication | Separate exploratory cell-group contrasts from confirmatory sample-level designs. |

## Stop conditions

Stop or downgrade the claim when:

- group labels are derived from the same peaks being tested without a separation or stability check;
- genome builds do not match;
- covariates are required but unavailable in the registered implementation;
- one condition is represented by one donor and the result is presented as a population effect;
- peak results are being interpreted as TF binding or enhancer function without additional evidence.

## Required report

Report fragment and peak sources, genome build, peak-calling groups and parameters, merged-peak rule, matrix dimensions, group sizes, sample and donor composition, feature filters, effect threshold, testing method, FDR procedure, complete result path, and the exploratory or confirmatory status of the conclusion.

## References

- Zhang et al., *Nature Methods* (2024), DOI: `10.1038/s41592-023-02139-9`.
- Granja et al., *Nature Genetics* (2021), DOI: `10.1038/s41588-021-00790-6`.
- Stuart et al., *Nature Methods* (2021), DOI: `10.1038/s41592-021-01282-5`.
- [SnapATAC2 tutorials](https://snapatac2.scverse.org/tutorials/index.html)
