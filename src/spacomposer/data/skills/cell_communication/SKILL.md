---
name: cell_communication
description: Infer and rank expression-supported ligand-receptor and sender-receiver candidates within one context using LIANA multi-method consensus, preserve the complete result table, and create a bounded dotplot. Use this skill when normalized expression and trusted biological cell identities are available. Do not use it to prove physical contact, signaling direction, downstream response, causality, or cross-context temporal factors.
when_to_use: Use for one-context ligand-receptor candidate prioritization from normalized single-cell or spatial expression with a species-compatible LIANA resource.
requires_toolsets: [scanpy_basic, liana_communication]
---

# LIANA Ligand-Receptor Consensus

## Objective

Run a reproducible LIANA rank aggregate over trusted biological identities, retain the full interaction table, distinguish magnitude from specificity ranks, and report candidate communication with explicit evidence limits.

## Input Contract

- Require normalized/log1p expression from exactly one of `X`, `raw`, or a named layer.
- Require a non-missing biological identity column with at least two groups and at least `min_cells` observations in every group.
- Declare organism and select a compatible resource. `consensus` expects human gene symbols; use `mouseconsensus` for mouse symbols.
- Audit gene identifier matching and heteromeric-complex subunits before interpreting an empty or sparse result.
- Treat independent donors or samples as the replication unit. Pooling cells does not create biological replication.
- Run separate contexts with identical preprocessing and parameters before any cross-context comparison.

## Assignment Contract

The compute tool mutates `adata.uns` and returns a bounded report; the plot tool returns a Figure:

```python
liana_report = liana_rank_aggregate(adata, groupby='cell_type')
liana_figure = liana_plot_dotplot(adata, result_key='liana_res')
```

Never assign a report or figure to `adata`:

```python
adata = liana_rank_aggregate(
    adata,
    groupby='cell_type',
)  # WRONG: the return value is a report
```

The full table remains in `adata.uns[key_added]`.

## Parameter Decisions

| Parameter | Decision rule |
|---|---|
| `resource_name` | Use `consensus` for human symbols, `mouseconsensus` for mouse, or stop if no compatible registered resource exists |
| `expr_prop` | Prespecify the minimum expressing-cell proportion; `0.1` is the documented starting point, not a universal biological cutoff |
| `min_cells` | Require enough observations in every identity; never lower it only to retain a rare group |
| `aggregate_method` | Use robust rank aggregation (`rra`) by default; report any mean-rank sensitivity analysis |
| expression source | Use `use_raw=True` only when `adata.raw` contains the intended normalized values; do not combine it with `layer` |
| `de_method` | Keep the method fixed across contexts; document deviations from `t-test` |
| `n_perms` | Use enough permutations for constituent methods; report the resolution implied by this number |
| `seed` | Fix and report |
| `key_added` | Use a context-specific key, especially for multiple samples or conditions |
| dotplot filters | Bound `top_n` and explicitly list source or target groups for readable output |

## Canonical Workflow

```python
print(adata.obs['cell_type'].value_counts())

liana_report = liana_rank_aggregate(
    adata,
    groupby='cell_type',
    resource_name='consensus',
    expr_prop=0.1,
    min_cells=10,
    aggregate_method='rra',
    key_added='liana_tumor_context',
    use_raw=False,
    layer='lognorm',
    de_method='t-test',
    n_perms=1000,
    seed=1337,
    n_jobs=1,
    overwrite=False,
)
print(liana_report)

liana_figure = liana_plot_dotplot(
    adata,
    result_key='liana_tumor_context',
    source_groups=['Tumor', 'Macrophage'],
    target_groups=['T_cell'],
    top_n=20,
    figure_width=10.0,
    figure_height=7.0,
)

full_liana = adata.uns['liana_tumor_context']
print(full_liana.head())
```

## Interpret the Report

- `resource_name` must match the declared species and identifiers.
- `n_groups` and `group_counts` establish the identity support used by the model.
- `n_interactions` counts retained ligand-receptor/source-target candidates after expression filtering.
- `magnitude_rank` aggregates interaction-strength-related scores; smaller ranks are stronger.
- `specificity_rank` aggregates evidence that an interaction is specific to a sender-receiver pair; smaller ranks are more specific.
- `top_interactions` is a bounded preview sorted by magnitude rank. Inspect the full stored table for all methods and specificity evidence.
- `ligand_complex` and `receptor_complex` may represent heteromeric entities; expression support must cover required subunits.
- A high consensus ranking is candidate prioritization, not an effect size, receptor occupancy measurement, or causal signaling event.

## Validation Checklist

1. Report species, gene identifier namespace, resource, and expression source.
2. Report group counts and flag rare or ambiguous identities.
3. Verify `expr_prop`, `min_cells`, DE method, permutations, seed, and aggregation method.
4. Inspect both magnitude and specificity ranks; do not report one without clarifying its meaning.
5. Check ligand and receptor expression proportions and complex subunits for leading candidates.
6. Compare candidates across independent biological samples using identical parameters.
7. For spatial data, use independent proximity or co-localization evidence before suggesting contact.
8. Validate downstream response with target-gene, perturbation, protein, or orthogonal evidence when available.
9. Report an empty result rather than weakening thresholds until candidates appear.

## Few-Shot Example 1: Tumor-to-T-Cell Candidates

**User request**

> Rank candidate interactions from tumor cells to T cells.

**Agent actions**

```python
report = liana_rank_aggregate(
    adata,
    groupby='cell_type',
    resource_name='consensus',
    expr_prop=0.1,
    min_cells=10,
    key_added='liana_tumor_to_t',
)
figure = liana_plot_dotplot(
    adata,
    result_key='liana_tumor_to_t',
    source_groups=['Tumor'],
    target_groups=['T_cell'],
    top_n=15,
)
print(report)
```

**Illustrative output; replace values with actual output**

```text
n_groups=6
n_interactions=1840
top_interactions=[{source: Tumor, target: T_cell,
                   ligand_complex: CXCL9, receptor_complex: CXCR3,
                   magnitude_rank: 0.004, specificity_rank: 0.012}]
```

**Expected final-answer style**

> LIANA prioritized `CXCL9-CXCR3` among tumor-to-T-cell candidates with low magnitude and specificity ranks. The result was based on human consensus resources and normalized expression with a 10% expression-proportion threshold. It supports an expression-compatible hypothesis, not direct signaling or physical contact.

## Few-Shot Example 2: Mouse Data with Human Resource

**User request**

> Use the default consensus resource on mouse gene symbols.

**Expected response**

> Use `resource_name='mouseconsensus'` or an explicitly translated resource. The default `consensus` resource uses human symbols; case conversion is not a valid species translation.

## Few-Shot Example 3: Cross-Condition Claim

**User request**

> Pool all treated cells and all control cells and say which communication increased.

**Expected response**

> Run matched LIANA analyses per biological context with identical parameters and summarize at the sample level. A difference between pooled rankings is not a replicated differential-communication test. Use `temporal_communication` only after constructing comparable context tables.

## Troubleshooting

- **Identity below `min_cells`**: filter, merge with biological justification, or report insufficient support.
- **No interactions**: inspect species resource, gene IDs, normalization, complex subunits, and `expr_prop` before changing thresholds.
- **`use_raw` and `layer` conflict**: select exactly one expression source.
- **Result key exists**: reuse it or select a context-specific key; overwrite only intentionally.
- **Ranks are misread as effects**: report lower-is-better rank direction and retain the underlying method columns.
- **Dotplot is unreadable**: reduce `top_n` or specify source/target groups without recomputing the result.

## Final Answer Contract

Report context and biological samples, group identities and counts, species/resource, expression source, `expr_prop`, `min_cells`, aggregation/DE/permutation/seed settings, candidate LR complexes and sender-receiver pairs, magnitude and specificity ranks with direction, full result key, plot filters, sample and spatial validation, and evidence limitations. Never claim direct contact, signal transmission, downstream response, or causality from expression consensus alone.

## Official Documentation

- LIANA steady-state tutorial: https://liana-py.readthedocs.io/en/latest/tutorials/notebooks/basic_usage.html
- LIANA API index: https://liana-py.readthedocs.io/en/latest/api.html
- LIANA repository: https://github.com/saezlab/liana-py
- LIANA paper: https://doi.org/10.1038/s41467-022-30755-0
