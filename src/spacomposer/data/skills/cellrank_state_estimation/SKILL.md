---
name: cellrank_state_estimation
description: Fit CellRank 2 GPCCA macrostates from a computed kernel and identify biologically supported initial and terminal states. Use this skill after a transition matrix has been built and validated. Do not use it on an unvalidated kernel, or to select endpoints that contradict independent time and marker evidence.
when_to_use: Use when a computed CellRank kernel must be coarse-grained into stable macrostates and initial or terminal states must be selected with explicit evidence.
requires_toolsets: [cellrank_dynamics, scanpy_basic]
---

# GPCCA State Estimation

## Objective

Create a GPCCA estimator from a validated kernel, fit a declared number of macrostates through Schur decomposition, select initial and terminal states by an explicit method, and validate stability across nearby state counts. Memberships are probabilistic model assignments, not hard lineage labels.

## Input Contract

- Require a computed CellRank kernel (Velocity, Pseudotime, CytoTRACE, or RealTime) with a row-stochastic transition matrix.
- Do not fit GPCCA when the kernel diagnostics showed non-finite values or rows far from one.
- Require an existing embedding such as `X_umap` for state plots.
- Use a categorical `cluster_key` only to name and color macrostates; it never drives the decomposition.
- Have independent time, marker, or annotation evidence ready before accepting any endpoint.

## Assignment Contract

```python
estimator = cellrank_create_gpcca(kernel)                 # state: capture
fit_report = cellrank_fit_gpcca(estimator, n_states=6)    # report: capture separately
state_report = cellrank_identify_states(estimator)        # report: capture separately
state_figure = cellrank_plot_states(estimator, which='terminal', basis='umap')  # figure
```

Never replace the estimator or kernel with a report:

```python
estimator = cellrank_fit_gpcca(estimator)   # WRONG: estimator state replaced by a report
kernel = cellrank_identify_states(estimator)  # WRONG: kernel replaced by a report
```

The fit and identify tools mutate the estimator in place and return bounded reports; the same estimator object must be reused downstream.

## Parameter Decisions

| Parameter | Decision rule |
|---|---|
| `n_states` | Start from expected biology (often 4-8); always compare at least one neighboring count |
| `n_cells` | Core cells reported per macrostate; keep `30` unless states are very small |
| `cluster_key` | Use an existing categorical annotation for interpretable names |
| `terminal_method` | Use `top_n` with an explicit count as the transparent default; `stability`, `eigengap`, or `eigengap_coarse` are automatic hypotheses requiring review |
| `terminal_states` / `initial_states` | Pass explicit macrostate names when external evidence identifies endpoints; explicit names take precedence over automatic selection |
| `stability_threshold` | Coarse self-transition cutoff for the stability method; keep `0.96` unless justified |
| `allow_overlap` | Keep `False`; one macrostate serving as both initial and terminal needs explicit justification |
| `overwrite` | Keep `False`; refitting over existing macrostates must be deliberate |

## Canonical Workflow

```python
estimator = cellrank_create_gpcca(kernel)

fit_report = cellrank_fit_gpcca(
    estimator,
    n_states=6,
    n_cells=30,
    cluster_key='cell_type',
    overwrite=False,
)
print(fit_report)

state_report = cellrank_identify_states(
    estimator,
    terminal_method='top_n',
    n_terminal_states=2,
    n_initial_states=1,
    terminal_states=None,
    initial_states=None,
    n_cells=30,
    stability_threshold=0.96,
    allow_overlap=False,
)
print(state_report)

macrostate_figure = cellrank_plot_states(estimator, which='all', basis='umap')
terminal_figure = cellrank_plot_states(estimator, which='terminal', basis='umap')
```

Repeat the fit with a neighboring `n_states` (for example 5 and 7) using a fresh estimator from the same kernel, and compare which macrostates persist.

## Interpret the Reports

- Report the tested and selected `n_states`, macrostate names, and sizes.
- For automatic selection, report the method and the selected macrostate names; treat them as hypotheses.
- Coarse self-transition values indicate state stability; low values indicate fragmentation or leakage.
- Membership plots show probability clouds, not hard assignments.

## Validation Checklist

1. Report the kernel type and its construction settings.
2. Compare macrostates across at least two neighboring `n_states` values.
3. Confirm terminal states localize late and initial states early by experimental time or stage labels when available.
4. Check known markers for each endpoint candidate.
5. Investigate unexplained fragmentation or one-observation states.
6. Use explicit state names only with a documented evidence table covering time, markers, and stability.

## Few-Shot Example 1: Stable Endpoints

**User request**

> Fit GPCCA and identify two terminal and one initial state.

**Agent actions**

```python
estimator = cellrank_create_gpcca(kernel)
fit_report = cellrank_fit_gpcca(estimator, n_states=6, cluster_key='cell_type')
state_report = cellrank_identify_states(estimator, n_terminal_states=2, n_initial_states=1)
terminal_figure = cellrank_plot_states(estimator, which='terminal', basis='umap')
print(fit_report, state_report)
```

**Illustrative result; replace values with actual output**

```text
n_states=6
macrostates=['Progenitor', 'Alpha', 'Beta', 'Delta', 'Epsilon_1', 'Epsilon_2']
terminal=['Alpha', 'Beta']
initial=['Progenitor']
```

**Expected final-answer style**

> Six macrostates were fitted from the validated kernel. Alpha and Beta were selected as terminal states and Progenitor as the initial state; all three persisted across neighboring state counts and agreed with stage markers. Memberships are probabilistic and inherit every kernel assumption.

## Few-Shot Example 2: Unstable Count

**User request**

> A terminal state disappears when `n_states` changes from 6 to 7.

**Expected response**

> Treat that endpoint as unstable. Do not use it for fate probabilities or driver claims until the state count is resolved or the endpoint is supported by explicit external evidence.

## Few-Shot Example 3: Forced Narrative

**User request**

> Pick the state called neuron as terminal regardless of its time distribution.

**Expected response**

> Use an explicit `terminal_states=['neuron']` selection only with a documented evidence table covering time localization, markers, and stability. Otherwise report the conflict instead of forcing the label.

## Troubleshooting

- **Refit refused because macrostates exist**: set `overwrite=True` only when deliberately refitting.
- **`n_states` out of range**: keep it at least 2 and below `n_obs`.
- **Embedding missing for plots**: compute or select an existing `obsm` key.
- **Automatic selection contradicts biology**: switch to explicit names with evidence, or report the unresolved conflict.

## Final Answer Contract

Report kernel provenance, tested and selected state counts, naming annotation, endpoint selection method or explicit evidence, stability across neighboring counts, time and marker concordance, membership plots, and limitations. State that memberships are model-based probabilities and endpoint labels require independent support.

## Official Documentation

- Computing initial and terminal states tutorial: https://cellrank.readthedocs.io/en/stable/notebooks/tutorials/estimators/600_initial_terminal.html
- GPCCA estimator API: https://cellrank.readthedocs.io/en/stable/api/_autosummary/cellrank.estimators.GPCCA.html
- pyGPCCA reference (Reuter et al., Journal of Computational Physics 2018): https://doi.org/10.1016/j.jcp.2018.06.026
- CellRank 2 paper (Weiler et al., Nature Methods 2024): https://doi.org/10.1038/s41592-024-02303-9
