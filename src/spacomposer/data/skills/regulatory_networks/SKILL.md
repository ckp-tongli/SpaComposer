---
name: regulatory_networks
description: Infer bounded candidate transcription-factor target edges with the pySCENIC GRNBoost2 core, stop for external cisTarget motif pruning when canonical regulons are required, and score only motif-validated or independently curated regulon gene sets with AUCell. Use this skill for candidate regulatory-network or per-observation regulon-activity questions. Do not treat co-expression edges, AUCell scores, or inferred hubs as direct binding or causal regulation.
when_to_use: Use when expression contains sufficient biological variation, an explicit species-matched TF list is available, and the task requires candidate TF-target structure or validated-regulon activity.
requires_toolsets: [pyscenic_regulatory]
---

# pySCENIC Candidate Networks and Regulon Activity

## Objective

Maintain a strict evidence boundary between candidate co-expression edges and validated regulons: infer GRNBoost2 adjacencies, require external motif or independent regulatory evidence, then calculate AUCell activity only for validated target sets.

## Evidence Stages

| Stage | Registered tool | Valid interpretation |
|---|---|---|
| Candidate network | `pyscenic_infer_grn` | TF expression helps predict target expression under GRNBoost2 |
| Motif pruning | Not registered | External cisTarget or independent evidence is required to construct canonical regulons |
| Regulon activity | `pyscenic_regulon_activity` | Per-observation recovery AUC for validated or curated target sets |

Never rename unpruned GRNBoost2 edges as regulons and pass them directly to AUCell.

## Input Contract

- Require normalized expression from exactly one of `X`, `raw`, or a named layer.
- Require an explicit species- and identifier-matched TF list; do not infer TF identity from gene names alone.
- Require unique gene identifiers and enough cells or observations with real biological variation.
- Prespecify a bounded high-variance feature set through `max_genes`; the wrapper densifies the selected expression matrix.
- For AUCell, require a non-empty mapping from regulon names to motif-validated or independently curated target lists.
- Document the external motif database, genome build, motif annotation, or curation source used between the two registered stages.
- Treat samples, donors, or sections as the units for condition-level reproducibility.

## Assignment Contract

Both tools mutate AnnData and return bounded reports:

```python
grn_report = pyscenic_infer_grn(adata, tf_names=tf_names)
auc_report = pyscenic_regulon_activity(
    adata,
    regulon_gene_sets=validated_regulons,
)
```

Never replace AnnData with a report:

```python
adata = pyscenic_infer_grn(
    adata,
    tf_names=['STAT1', 'IRF1'],
)  # WRONG: the return value is a report
```

Candidate edges remain in `adata.uns[key_added]['adjacencies']`; AUCell scores remain in `adata.obsm[key_added]`.

## Parameter Decisions

| Parameter | Decision rule |
|---|---|
| `tf_names` | Use a traceable, species-matched TF catalog and audit matched/missing TFs |
| expression source | Use one normalized source consistently; do not combine `use_raw=True` with a layer |
| `max_genes` | Bound memory and target space; preserve TFs and high-variance candidates, then report the selected scale |
| `n_jobs` | Use bounded parallelism; it changes runtime, not evidence strength |
| `random_state` | Fix and report; repeat important analyses across seeds or stratified subsamples |
| adjacency `key_added` | Encode species, feature selection, and run version |
| `auc_threshold` | Fraction of ranked genes used for recovery AUC; ensure it selects at least one expressed feature and compare nearby values for small regulons |
| `normalize` | Keep `False` unless normalized AUC is explicitly required and consistently interpreted |
| AUCell `key_added` | Encode the validated regulon source/version |

## Canonical Candidate-Network Workflow

```python
print({
    'shape': adata.shape,
    'n_requested_tfs': len(tf_names),
    'matched_tfs': sum(tf in adata.var_names for tf in tf_names),
})

grn_report = pyscenic_infer_grn(
    adata,
    tf_names=tf_names,
    layer='lognorm',
    use_raw=False,
    max_genes=3000,
    n_jobs=4,
    random_state=0,
    key_added='pyscenic_adjacencies_v1',
    overwrite=False,
)
print(grn_report)

candidate_edges = adata.uns['pyscenic_adjacencies_v1']['adjacencies']
print(candidate_edges.head())
```

Stop here if no motif-pruned or independently curated regulons are available.

## Canonical AUCell Workflow

```python
print({
    name: len(set(genes).intersection(adata.var_names))
    for name, genes in validated_regulons.items()
})

auc_report = pyscenic_regulon_activity(
    adata,
    regulon_gene_sets=validated_regulons,
    layer='lognorm',
    use_raw=False,
    auc_threshold=0.05,
    normalize=False,
    num_workers=4,
    random_state=0,
    key_added='X_pyscenic_auc_cistarget_v1',
    overwrite=False,
)
print(auc_report)

auc_scores = adata.obsm['X_pyscenic_auc_cistarget_v1']
print(auc_scores.describe())
```

## Interpret the Reports

### GRNBoost2

- `n_tfs` is the number of matched, variable TF predictors.
- `n_target_genes` is the bounded modeled gene space.
- `n_edges` counts non-self candidate prediction edges.
- `missing_tfs` audits identifier coverage.
- `importance` ranks predictive contribution within the fitted ensemble; it is not a signed effect, binding affinity, or causal coefficient.
- `top_edges` is a bounded preview; inspect the full stored adjacency table.
- `next_step` correctly requires external motif pruning before canonical regulon scoring.

### AUCell

- `matched_target_counts` reports how many validated targets contribute per regulon.
- `n_regulons` excludes target sets with fewer than two matched genes.
- `top_regulons_by_mean_auc` ranks average recovery, not condition specificity or causal TF activity.
- AUCell scores depend on within-observation gene rankings and the chosen `auc_threshold`.
- High AUC means validated targets are enriched near the top of an observation's expression ranking; it does not prove the TF is active through direct binding in that observation.

## Validation Checklist

1. Report organism, genome build, gene identifiers, TF-list source, and TF match rate.
2. Confirm selected expression is finite and contains adequate TF/target variance.
3. Report feature/cell scale, seed, parallelism, and adjacency edge count.
4. Check whether top edges are dominated by highly expressed, high-variance, cell-cycle, or cell-type marker genes.
5. Repeat important candidate networks across seeds or stratified samples and quantify edge or rank stability.
6. Stop before AUCell unless motif-pruning or independent curation is documented.
7. Report regulon source, matched targets, and target-set size distribution.
8. Require finite, non-constant AUCell scores and inspect technical, cell-type, and sample confounding.
9. Validate condition differences across independent samples and with orthogonal TF or chromatin evidence.

## Few-Shot Example 1: Candidate STAT Network

**User request**

> Infer candidate STAT1 and IRF1 targets in stimulated cells.

**Agent actions**

```python
report = pyscenic_infer_grn(
    adata,
    tf_names=['STAT1', 'IRF1'],
    layer='lognorm',
    max_genes=3000,
    random_state=0,
    key_added='stimulated_stat_irf_candidates',
)
print(report)
```

**Illustrative output; replace values with actual output**

```text
n_tfs=2
n_target_genes=3000
n_edges=5987
top_edges=[{TF: STAT1, target: IFIT3, importance: 41.2}]
next_step=Motif-prune candidate edges externally, then score validated regulons.
```

**Expected final-answer style**

> GRNBoost2 identified expression-predictive candidate edges for STAT1 and IRF1, including STAT1-IFIT3 among the highest importance values. These are unpruned co-expression candidates, not validated regulons or direct-binding evidence. The full adjacency table is stored under `adata.uns['stimulated_stat_irf_candidates']`.

## Few-Shot Example 2: Attempt to Skip Motif Pruning

**User request**

> Convert every top GRNBoost2 edge into a regulon and run AUCell.

**Expected response**

> Stop. Canonical SCENIC requires cisTarget motif/region pruning, or an independently curated regulatory resource, before AUCell. The current toolset does not perform pruning, so unpruned adjacency edges cannot be relabeled as regulons.

## Few-Shot Example 3: Curated Regulon Activity

**User request**

> Score motif-validated interferon regulons per cell.

**Agent actions**

```python
report = pyscenic_regulon_activity(
    adata,
    regulon_gene_sets=validated_interferon_regulons,
    layer='lognorm',
    auc_threshold=0.05,
    random_state=0,
    key_added='X_auc_interferon_cistarget',
)
print(report)
```

**Expected final-answer style**

> AUCell scored the supplied motif-validated regulons, retaining only target genes present in the expression matrix. The reported mean AUC ranks overall recovery and was supplemented with donor-level score summaries. It does not independently establish direct TF binding or causal regulation.

## Troubleshooting

- **No TFs match**: fix species or identifier mapping; do not use case conversion as a substitute.
- **TF has zero variance**: exclude it from this dataset-level inference or obtain informative observations.
- **Dense matrix exceeds the wrapper bound**: reduce observations or `max_genes` with a documented design.
- **No non-self edges**: inspect variation, cell count, TF list, and target feature selection.
- **No validated regulons**: stop after the candidate network and report the missing motif-pruning stage.
- **Regulons have fewer than two matched targets**: repair identifiers or do not score them.
- **Output key exists**: use a versioned key or explicitly authorize overwrite.

## Final Answer Contract

Report expression source, organism/identifiers, TF catalog and match rate, cells/features/seed/jobs, candidate edge count and stable top edges, exact evidence stage, motif-pruning or curation source, regulon target coverage, AUCell threshold/normalization/seed, score storage and distributions, sample-level validation, and limitations. Use `candidate edge`, `validated regulon`, and `activity score` precisely; never infer direct binding or causality from these outputs alone.

## Official Documentation

- pySCENIC tutorial: https://pyscenic.readthedocs.io/en/latest/tutorial.html
- pySCENIC documentation: https://pyscenic.readthedocs.io/en/latest/
- pySCENIC repository and notebooks: https://github.com/aertslab/pySCENIC
- SCENIC protocol: https://doi.org/10.1038/s41596-020-0336-2
- Original SCENIC paper: https://doi.org/10.1038/nmeth.4463
