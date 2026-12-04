# SpaComposer

SpaComposer is a text-first scientific planning agent for spatial and temporal
omics. It decomposes a research question, composes base/spatial/temporal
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

## Design boundaries

The default flow is:

```text
request → decomposition → unit selection → base/space/time composition
         → judge → report → ScientificPlan
```

The independent ReFine flow is:

```text
free-form research seed → infer objective and gaps → retrieve relevant
Units/Skills → primary analysis chain → alternatives/validation/statistics
→ refined plan with uncertainty
```

Unit cards and Skill documents are read-only package data. The toolset catalog
contains capability names and descriptions only; importing or running a heavy
scientific tool is outside this package.

## Tests

```bash
python -m pytest -q
```

## Reproducibility and privacy

The repository contains no API keys, datasets, memory-store sessions, local
absolute paths, notebooks, generated reports, or machine-specific settings.
Use environment variables and caller-provided paths at runtime.
