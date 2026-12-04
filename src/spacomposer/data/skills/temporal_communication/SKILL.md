---
name: temporal_communication
description: Build a context-by-ligand-receptor-by-sender-by-receiver Tensor-cell2cell object from comparable LIANA-like result tables, evaluate candidate CP ranks, fit a bounded non-negative factorization, and summarize coordinated communication patterns across time points, conditions, or samples. Use this skill only when at least two contexts share compatible score semantics and identities. Do not interpret factors as differential significance, physical contact, or causal signaling.
when_to_use: Use for coordinated cross-context ligand-receptor patterns after comparable one-context communication analyses have been generated with consistent preprocessing, resources, columns, and score direction.
requires_toolsets: [liana_communication, tensor_cell2cell_temporal]
---

# Tensor-cell2cell Cross-Context Communication

## Objective

Convert ordered comparable communication tables into a four-order tensor, diagnose rather than auto-select rank, fit stable non-negative CP factors, and interpret context, ligand-receptor, sender, and receiver loadings together.

## Input Contract

- Require an ordered mapping `{context_name: pandas.DataFrame}` with at least two contexts.
- Require the same organism, ligand-receptor resource, cell-identity semantics, expression preprocessing, filtering, and LIANA method across contexts.
- Require sender, receiver, ligand, receptor, and numeric score columns in every table.
- Declare score direction. For LIANA `magnitude_rank`, use `score_transform='one_minus'` so larger tensor values mean stronger ranking evidence.
- Require rank values in `[0, 1]` for `one_minus`; use `identity` only for non-negative scores where larger already means stronger.
- Treat missing interactions according to an explicit inclusion rule; absence from a table is not automatically a biological zero.
- Require at least two effective elements in every tensor mode for rank evaluation.

## Assignment Contract

Tensor construction returns persistent state; diagnostics and factorization return reports while mutating that state; summary returns a report and plotting returns a Figure:

```python
ccc_tensor = tensor_cell2cell_build(liana_by_context)
rank_report = tensor_cell2cell_evaluate_ranks(ccc_tensor)
factor_report = tensor_cell2cell_factorize(ccc_tensor, rank=3)
ccc_summary = tensor_cell2cell_summarize_factors(ccc_tensor)
ccc_figure = tensor_cell2cell_plot_factors(ccc_tensor)
```

Never replace the tensor with a report:

```python
ccc_tensor = tensor_cell2cell_factorize(
    ccc_tensor,
    rank=3,
)  # WRONG: the return value is a report
```

Keep the context mapping, tensor state, reports, and figure in separate variables.

## Build Decisions

| Parameter | Decision rule |
|---|---|
| score columns | Use identical column definitions across contexts; default LIANA columns are `source`, `target`, `ligand_complex`, `receptor_complex` |
| `score_col` | Use a magnitude-like score for communication strength; do not mix magnitude and specificity semantics |
| `score_transform` | Use `one_minus` for smaller-is-better ranks in `[0,1]`; use `identity` for larger-is-stronger non-negative values |
| `how='inner'` | Retain only elements shared across every context; conservative but can discard context-specific biology |
| `how='outer_lrs'` | Allow LR variation while requiring shared cell identities |
| `how='outer_cells'` | Allow cell-identity variation while applying the declared prevalence threshold |
| `how='outer'` | Broad union; use only with careful missingness interpretation |
| `outer_fraction` | Minimum context prevalence for outer modes; prespecify and report |
| `duplicate_aggregation` | Use `max`, `mean`, or `sum` according to score semantics; do not aggregate duplicates implicitly |

## Rank and Factorization Decisions

- Set `upper_rank` no larger than the smallest tensor dimension.
- Evaluate several independent runs per candidate rank.
- Select the smallest defensible elbow supported by stability, parsimony, and interpretable multi-mode loadings.
- Do not treat an automatic elbow as ground truth; the wrapper deliberately does not select one.
- Use multiple factorization runs and retain a fixed seed.
- Compare adjacent ranks and another seed when conclusions depend on a factor.
- Factor labels and scales are not intrinsically aligned across independent fits.

## Canonical Workflow

```python
print({
    context: {
        'rows': len(frame),
        'columns': list(frame.columns),
    }
    for context, frame in liana_by_context.items()
})

ccc_tensor = tensor_cell2cell_build(
    liana_by_context,
    sender_col='source',
    receiver_col='target',
    ligand_col='ligand_complex',
    receptor_col='receptor_complex',
    score_col='magnitude_rank',
    score_transform='one_minus',
    how='outer_cells',
    outer_fraction=0.5,
    duplicate_aggregation='max',
)

rank_report = tensor_cell2cell_evaluate_ranks(
    ccc_tensor,
    upper_rank=8,
    runs=5,
    init='random',
    n_iter_max=200,
    tolerance=1e-6,
    random_state=0,
)
print(rank_report)

factor_report = tensor_cell2cell_factorize(
    ccc_tensor,
    rank=3,
    runs=10,
    init='random',
    n_iter_max=500,
    tolerance=1e-8,
    random_state=0,
)
print(factor_report)

ccc_summary = tensor_cell2cell_summarize_factors(
    ccc_tensor,
    factors=None,
    top_n=5,
)
print(ccc_summary)

ccc_figure = tensor_cell2cell_plot_factors(
    ccc_tensor,
    factors=None,
    fontsize=10,
)
```

## Interpret the Reports

### Rank diagnostics

- `tensor_shape` must be reported in context, LR, sender, receiver order.
- `errors` is the normalized reconstruction-error curve over candidate ranks.
- `runs_per_rank` controls repeated fits but does not by itself establish factor stability.
- `selection_warning` confirms that no rank was selected automatically.

### Factorization

- `normalized_reconstruction_error` measures global approximation error, not biological validity.
- `optimization_error_trace` and iterations diagnose numerical fitting.
- `factor_shapes` confirms loadings for all four tensor orders.
- `explained_variance_ratio` helps compare factors but should not be the sole rank criterion.

### Factor summary

- Interpret each factor jointly through context, LR, sender, receiver, and sender-receiver loading products.
- Context loadings describe relative pattern usage, not a formal trend or differential-significance test.
- A high LR loading does not prove ligand secretion, receptor binding, physical contact, or downstream response.
- Factor identity is permutation-invariant; align factors across fits by loading similarity, not factor number.

## Validation Checklist

1. Audit every context's columns, score range, row count, resource, and preprocessing.
2. Report context order and confirm it reflects the intended time or condition order.
3. Report tensor inclusion rule, prevalence threshold, score transform, duplicate aggregation, and shape.
4. Quantify missingness and identify contexts or identities lost under the chosen inclusion rule.
5. Inspect the full rank-error curve and compare adjacent ranks.
6. Compare factor loadings across seeds or repeated fits using similarity or matching, not raw factor labels.
7. Require factors to have coherent loadings across all four modes.
8. Validate leading interactions in the underlying context tables and independent biological samples.
9. Describe temporal patterns as coordinated associations unless a separate formal trend test is performed.

## Few-Shot Example 1: Three Developmental Time Points

**User request**

> Find communication programs shared or changing across day 1, day 3, and day 7.

**Agent actions**

```python
tensor = tensor_cell2cell_build(
    liana_by_day,
    score_col='magnitude_rank',
    score_transform='one_minus',
    how='outer_cells',
    outer_fraction=2 / 3,
)
rank_diagnostics = tensor_cell2cell_evaluate_ranks(
    tensor, upper_rank=6, runs=5, random_state=0
)
fit = tensor_cell2cell_factorize(
    tensor, rank=3, runs=10, random_state=0
)
summary = tensor_cell2cell_summarize_factors(tensor, top_n=5)
print(rank_diagnostics, fit, summary)
```

**Illustrative output; replace values with actual output**

```text
tensor_shape=[3, 420, 7, 7]
errors=[{rank: 1, normalized_error: 0.42},
        {rank: 2, normalized_error: 0.29},
        {rank: 3, normalized_error: 0.22},
        {rank: 4, normalized_error: 0.20}]
selected_rank=3
normalized_reconstruction_error=0.22
```

**Expected final-answer style**

> A rank-3 decomposition was selected from the reconstruction curve, adjacent-rank comparison, and repeat-fit stability. One factor loaded most strongly at day 7 with a coherent LR and sender-receiver pattern. This indicates relative context usage of a coordinated communication program, not a formal time-trend p-value or causal signal.

## Few-Shot Example 2: Rank Direction Error

**User request**

> Use LIANA magnitude ranks directly with `score_transform='identity'`.

**Expected response**

> Do not use identity for smaller-is-better ranks. Use `score_transform='one_minus'` after confirming values are in `[0,1]`; otherwise weakly ranked interactions would receive larger tensor values.

## Few-Shot Example 3: Incomparable Contexts

**User request**

> Combine human consensus LIANA results with mouse results and different cell-label resolutions.

**Expected response**

> Stop. Tensor-cell2cell requires comparable LR resources, gene semantics, identity definitions, preprocessing, and score direction. Harmonize these upstream or analyze the contexts separately.

## Troubleshooting

- **Missing required columns**: standardize context tables explicitly before tensor construction.
- **`one_minus` rejects score range**: inspect score semantics; never clip values merely to pass validation.
- **One tensor dimension has fewer than two elements**: the data cannot support multi-rank decomposition.
- **Rank curve has no elbow**: use stability, parsimony, and interpretability, or report that rank is unresolved.
- **Factors change across seeds**: report instability and avoid naming a definitive program.
- **Rank exceeds 12 for plotting**: summarize factors or refit a bounded rank; the registered plot rejects larger ranks.
- **Missing interactions dominate**: reconsider `how` and `outer_fraction` and report the sensitivity.

## Final Answer Contract

Report contexts and order, sample structure, common LIANA settings, table columns and score direction, inclusion/missingness/duplicate rules, tensor shape, candidate ranks/runs/errors, selected rank and rationale, factorization parameters/error/stability, each factor's leading context/LR/sender/receiver/cell-pair loadings, figure, validation against source tables, and limitations. Never equate a factor with differential significance, direct contact, or causal signaling.

## Official Documentation

- Tensor-cell2cell spatial tutorial: https://cell2cell.readthedocs.io/en/latest/tutorials/Tensor-cell2cell-Spatial/
- Tensor-cell2cell with LIANA tutorial: https://cell2cell.readthedocs.io/en/latest/tutorials/Version2/Tensor-cell2cell-CTCA-LIANA/
- cell2cell documentation: https://cell2cell.readthedocs.io/en/latest/
- Tensor-cell2cell paper: https://doi.org/10.1038/s41467-022-31369-2
