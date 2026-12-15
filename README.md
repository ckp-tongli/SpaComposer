# SpaComposer

SpaComposer is a text-first scientific planning agent for spatial and temporal
omics. It decomposes a research question, composes base/spatial/temporal/
virtual-experiment
analysis chains, judges complementary candidates, and writes a traceable
planning report. It also provides an independent ReFine mode that turns a
free-form research seed into one testable analysis chain without requiring a
previous plan or executing scientific tools.

The repository is intentionally plan-centric. It does not bundle a Jupyter
execution kernel or heavy scientific packages. A Worker or other execution
backend can consume the JSON-serializable `ScientificPlan` through the optional
`ExecutionAdapter` protocol in `spacomposer.execution`.

## Install

```bash
python -m venv .venv
python -m pip install -e .
```

Set credentials outside the repository:

```bash
export OPENAI_API_KEY="..."
export OPENAI_BASE_URL="https://api.openai.com/v1"  # optional for OpenAI
export THINKER_MODEL="your-model"
```

## Run a plan

The request can be ordinary prose containing the research background, data
description, and scientific question:

```bash
spacomposer --request-file request.txt --data-profile profile.json \
  --output outputs/plan.json
```

or:

```bash
python -m spacomposer.cli --request \
  "Background: ... Data: ... Question: ..."
```

Refine a natural-language research seed independently:

```bash
spacomposer-refine --seed \
  "Test whether a spatial immune niche maintains a macrophage ECM state." \
  --data-notes "Spatial transcriptomics with donor and condition labels." \
  --focus mechanism
```

The output contains the staged trace and the final plan/report. No input data
file is opened by the planner; an artifact URI is treated as a logical input
reference. This keeps text-only benchmark runs reproducible and separates plan
quality from execution-environment failures.

## Execute a selected plan with OpenHands

Install the Act extra in a Python 3.12 environment with `python -m pip install -e ".[act]"`.
Set `WORKER_MODEL` and `OPENAI_API_KEY`, plus `OPENAI_BASE_URL` for a
compatible provider. The Act entry point also accepts `LLM_API_KEY` and
`LLM_BASE_URL`.

```text
spacomposer-act --plan plan.json --candidate base-01 --bindings bindings.json --analysis-python PATH_TO_PYTHON --output-dir act_run
```

Use a saved Thinker result, choose a Judge-selected candidate, and describe its
concrete scope in `bindings.json`. Set `objective`, `input_artifacts`,
`skill_ids`, and `expected_outputs`. Add `fixed_parameters`,
`boundaries`, `acceptance_checks`, and `budget` as needed. Artifact paths may
be relative to the bindings file. For a serialized `ScientificPlan`, supply
that file to `--plan` and omit `--candidate` and `--bindings`.
Historical WorkOrders and bindings load with their Skill IDs. Review any
nonempty legacy `allowed_tools` field before migrating those tasks.

Specify a Python interpreter that already has the analysis dependencies.
OpenHands generates and runs `analysis.py` locally for each work order.
Each attempt stores its script and logs in its own directory. The script reads
the work order from its first argument and writes outputs to its working
directory. The adapter checks subprocess exit status and validates declared
files, CSV columns, and JSON values. `handoff.json` records the bound plan and
`act_result.json` contains the worker reports. Local scripts run with the
current user's filesystem permissions.

## Design boundaries

The default flow is:

```text
request → decomposition → unit selection → base/space/time/experiment composition
         → judge → report → ScientificPlan
```

The independent ReFine flow is:

```text
free-form research seed → infer objective and gaps → retrieve relevant
Units/Skills → primary analysis chain → alternatives/validation/statistics
→ refined plan with uncertainty
```

Unit cards and Skill documents are read-only package data. Work loads selected
Skills and executes generated scripts through the specified scientific Python
environment.

## Tests

```bash
python -m pytest -q
```

## Reproducibility and privacy

The repository contains no API keys, datasets, memory-store sessions, local
absolute paths, notebooks, generated reports, or machine-specific settings.
Use environment variables and caller-provided paths at runtime.
