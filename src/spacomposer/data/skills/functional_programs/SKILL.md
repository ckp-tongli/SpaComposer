---
name: functional_programs
description: Infer per-cell, per-spot, or per-sample pathway activity with decoupler's univariate linear model using either the official PROGENy weighted network or an explicit caller-supplied source-target-weight network. Use this skill for signed regulator or pathway activity from normalized expression or gene-level statistics. Do not use raw counts, untraceable gene sets, or activity scores as causal proof.
when_to_use: Use when normalized expression or gene-level statistics should be summarized into pathway activities through a documented signed prior network.
requires_toolsets: [decoupler_activity]
---

# Pathway Activity with decoupler ULM

## Objective

Match expression features to a traceable weighted network, estimate a signed univariate-linear-model activity score for every observation and pathway, store scores and adjusted p-values, and report coverage, score quality, and biological limitations.

## Input Contract

- Use normalized/log1p expression or a gene-level statistic from exactly one of `X`, `raw`, or a named layer.
- Do not use raw integer counts directly as ULM response values.
- For default PROGENy, declare `organism`, confirm gene identifiers use compatible symbols, and document the OmniPath license category.
- For a custom network, provide a pandas DataFrame with `source` and `target`; provide signed numeric `weight` when direction matters. Missing weights become `1.0` in the wrapper.
- Require traceable pathway/regulator definitions and compatible organism and identifier namespace.
- Require at least `min_targets` matched targets per retained pathway.
- Treat per-cell or per-spot adjusted p-values as model scores, not independent condition-level evidence.

## Assignment Contract

The tool mutates `adata.obsm` and `adata.uns`, then returns a bounded report:

```python
pathway_report = decoupler_pathway_activity(
    adata,
    organism='human',
    key_added='progeny_ulm',
)
```

Never replace `adata` with the report:

```python
adata = decoupler_pathway_activity(
    adata,
    organism='human',
)  # WRONG: the returned object is a report, not AnnData
```

Scores are stored in `adata.obsm[key_added]`; adjusted p-values are stored in `adata.obsm[f'{key_added}_padj']`.

## Parameter Decisions

| Parameter | Decision rule |
|---|---|
| `network` | Use `None` for official PROGENy or supply a documented long-format network |
| `organism` | Select `human`, `mouse`, or `rat` only for PROGENy retrieval; verify identifiers before calling |
| `network_top` | Number of significant PROGENy targets retained per pathway; compare a nearby value when coverage is sparse |
| `min_targets` | Require enough matched targets for a stable score; do not lower below biological plausibility merely to retain pathways |
| `layer` | Use a named normalized layer; keep empty to use `X` |
| `use_raw` | Use only when `adata.raw` contains the intended normalized expression and `layer` is empty |
| `key_added` | Encode network and method, such as `progeny_ulm_human` |
| `license` | Use the permitted OmniPath license category and report it |
| `overwrite` | Keep `False`; use versioned keys for sensitivity analyses |

## Canonical Workflow: PROGENy

```python
print({
    'shape': adata.shape,
    'expression_source': 'X',
    'organism': 'human',
    'gene_examples': list(map(str, adata.var_names[:10])),
})

pathway_report = decoupler_pathway_activity(
    adata,
    network=None,
    organism='human',
    network_top=500,
    min_targets=5,
    layer='',
    use_raw=False,
    key_added='progeny_ulm_human',
    license='academic',
    overwrite=False,
)
print(pathway_report)

scores = adata.obsm['progeny_ulm_human']
padj = adata.obsm['progeny_ulm_human_padj']
print(scores.describe())
print(adata.uns['progeny_ulm_human_params'])
```

## Canonical Workflow: Custom Network

```python
print(pathway_net[['source', 'target', 'weight']].head())
print(pathway_net.groupby('source', observed=True)['target'].nunique())

custom_report = decoupler_pathway_activity(
    adata,
    network=pathway_net,
    min_targets=5,
    layer='lognorm',
    key_added='custom_ulm_v1',
)
print(custom_report)
```

## Interpret the Returned Report

- `network_source` distinguishes official PROGENy from caller-supplied priors.
- `n_pathways` is the number retained after target matching and `min_targets` filtering.
- `n_observations` must equal `adata.n_obs`.
- `top_pathways_by_mean_abs_score` ranks pathways by average score magnitude, not by activation direction or statistical significance.
- `finite_score_fraction` should be `1.0`; investigate any non-finite values.
- Positive scores indicate relative consistency with positive weighted targets and opposition to negative weighted targets; negative scores indicate the reverse pattern.
- Adjusted p-values quantify each observation-pathway model fit under ULM. They do not account for biological sample replication in a condition comparison.
- The parameter record reports network source, matched-network settings, and expression source needed for reproducibility.

## Validation Checklist

1. Confirm expression values are normalized/log1p or valid gene-level statistics, not raw counts.
2. Report organism, identifier namespace, network source/version, and license.
3. Audit target overlap and the number of targets contributing to each pathway.
4. Require finite and non-constant scores; inspect score distributions rather than only maxima.
5. Check associations with total counts, detected genes, batch, cell type, and spatial edge effects.
6. For condition comparisons, summarize scores within independent biological samples before drawing condition-level conclusions.
7. Repeat with a nearby `network_top` or `min_targets` when conclusions depend on sparse target coverage.
8. For a custom network, verify weight signs and duplicate source-target edges before analysis.
9. Describe ULM output as inferred activity under a prior network, not direct biochemical activity or causal signaling.

## Few-Shot Example 1: PROGENy in Spatial Spots

**User request**

> Estimate pathway activity in human tumor spots using normalized expression.

**Agent actions**

```python
report = decoupler_pathway_activity(
    adata,
    organism='human',
    network_top=500,
    min_targets=5,
    layer='lognorm',
    key_added='progeny_ulm_human',
)
print(report)
```

**Illustrative output; replace values with actual output**

```text
network_source=PROGENy
n_pathways=14
n_observations=2850
finite_score_fraction=1.0
top_pathways_by_mean_abs_score={Hypoxia: 1.42, TNFa: 1.11}
additional_pathways=12
```

**Expected final-answer style**

> ULM produced finite scores for 14 PROGENy pathways across 2,850 spots. Hypoxia had the largest mean absolute score, which indicates strong spatial variation or magnitude, not uniformly positive activation. Scores and adjusted p-values are stored under `progeny_ulm_human` and `progeny_ulm_human_padj`. Spatial depth and tissue-region confounding must be checked before biological interpretation.

## Few-Shot Example 2: Signed Custom Network

**User request**

> Use my cytokine network, which has only source and target columns.

**Expected response**

> The wrapper will assign every missing weight as `+1.0`, so repression and inhibitory targets will be lost. Add validated signed weights before interpreting positive and negative activity direction, or explicitly state that the network is unsigned.

## Few-Shot Example 3: Raw Counts

**User request**

> Run ULM directly on the UMI count layer.

**Expected response**

> Do not run ULM on raw UMI counts. Select a documented normalized/log1p layer or an appropriate gene-level statistic first; otherwise library size will dominate the linear-model scores.

## Troubleshooting

- **No pathways retained**: verify organism and identifier mapping, inspect target overlap, and only then reconsider `min_targets`.
- **PROGENy retrieval fails**: report the network-access failure; do not silently substitute an unversioned network.
- **Scores are non-finite or constant**: inspect the expression source, target variance, and network overlap before interpretation.
- **Scores track library size**: use the intended normalized source and report unresolved technical confounding.
- **Custom network has duplicate edges**: resolve duplicates and weights explicitly before calling the tool.
- **Output key exists**: use a new key for parameter sensitivity or explicitly authorize overwrite.

## Final Answer Contract

Report the expression source and preprocessing semantics, organism and identifiers, network source/version/license, `network_top`, `min_targets`, retained pathway count, target coverage, score and adjusted-p-value storage keys, score distributions and direction, sample-level summaries, technical and biological confounder checks, sensitivity analyses, and limitations. State that ULM estimates prior-informed relative activity and does not prove pathway causality.

## Official Documentation

- decoupler ULM API: https://decoupler.readthedocs.io/en/latest/api/generated/decoupler.mt.ulm.html
- decoupler PROGENy API: https://decoupler.readthedocs.io/en/latest/api/generated/decoupler.op.progeny.html
- decoupler API index: https://decoupler.readthedocs.io/en/latest/api/index.html
- scverse decoupler repository: https://github.com/scverse/decoupler
