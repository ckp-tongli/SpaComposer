<h1 align="center">SpaComposer</h1>

<p align="center">
  <strong>A scientific planning agent for spatial and temporal omics</strong><br>
  44 Unit cards &nbsp;·&nbsp; 45 scientific Skills &nbsp;·&nbsp; Optional execution and review
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#planning-modes">Planning modes</a> ·
  <a href="#execution-and-review">Execution and review</a> ·
  <a href="#development">Development</a>
</p>

[![SpaComposer assesses the question and data profile, selects Analysis Units for spatial, temporal or virtual experiment plans, and combines complementary proposals. Execution and review are optional.](assets/spacomposer-framework.svg)](assets/spacomposer-framework.svg)

> **During tissue repair, are individual fibroblasts more stressed, or are there more fibroblasts in a high-stress state?**

SpaComposer builds a research plan around competing explanations. Given a description of annotated tissue sections from several donors and sampling stages, it can propose complementary analyses and a virtual experiment. Each proposal cites the methods behind it.

| Composer | Proposed analysis | What it helps distinguish |
| --- | --- | --- |
| **Build** | Check which sections, stages and donors can be compared. | Independent biological samples vs. repeated observations within a donor |
| **Space** | Compare fibroblast stress inside and outside macrophage-rich neighborhoods within each section. | A local association vs. a difference between whole sections |
| **Time** | Compare cell-state proportions and stress scores within each state across sampled stages. | A shift in cell composition vs. a change within a state |
| **Virtual Experiment** | Specify a model-based comparison with a matched control and a separate validation measurement. | A model prediction vs. an observed response |

**Planning uses your description of the data.** It does not open the dataset or execute scientific code.

## Quick start

Use Python 3.11 or newer in an active environment. From the repository root, install the base package and check the CLI. These commands need no model credentials.

```bash
python -m pip install .
spacomposer --help
```

<details>
<summary>Environment setup and installation options</summary>

Use Python 3.12 for the full workflow. The optional OpenHands packages require Python 3.12 or newer.

**macOS or Linux**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Conda**

```bash
conda create --name spacomposer python=3.12 pip
conda activate spacomposer
```

Choose one install command in the active environment.

| Use | Command |
| --- | --- |
| Planning, ReFine, report export and review | `python -m pip install .` |
| Include OpenHands execution | `python -m pip install ".[act]"` |
| Editable install with tests and build tools | `python -m pip install -e ".[dev]"` |
| Development with execution | `python -m pip install -e ".[act,dev]"` |

Run `python -m pip check` to check dependencies. Reinstall after changing entry points or extras. The separate Python interpreter used for scientific analysis needs its own scientific libraries.

</details>

### Connect a model

Set `OPENAI_API_KEY` privately through your environment or a secret manager. For an OpenAI-compatible service, also set `OPENAI_BASE_URL` to its API base URL. Replace `your-model-id` with the bare model ID.

```bash
export WORKER_MODEL="your-model-id"
```

<details>
<summary>PowerShell and per-stage model settings</summary>

```powershell
$env:WORKER_MODEL = "your-model-id"
```

For planning, `--model` takes precedence over `THINKER_MODEL`, then `WORKER_MODEL`. Standalone ReFine and Review prefer `WORKER_MODEL` over `THINKER_MODEL`. Act needs native tool calling and prefers `LLM_API_KEY` and `LLM_BASE_URL` over the corresponding OpenAI variables. Avoid conflicting credentials.

</details>

### Generate your first plan

Try a synthetic question without a dataset. The first command requests a plan. The second exports the saved report locally.

```bash
spacomposer --composer analysis \
  --request "We have spatial tissue sections from several donors per repair stage.
Do changes in fibroblast stress reflect cell composition or within-state changes?" \
  --output outputs/plan.json --quiet
spacomposer-report --input outputs/plan.json --output outputs/plan.md
```

<details>
<summary>Run the same example in PowerShell</summary>

```powershell
$question = "We have spatial tissue sections from several donors per repair stage. Do changes in fibroblast stress reflect cell composition or within-state changes?"
spacomposer --composer analysis --request $question --output outputs/plan.json --quiet
spacomposer-report --input outputs/plan.json --output outputs/plan.md
```

</details>

Open **`outputs/plan.md`** to read the proposed comparisons, validation steps, limitations and Unit references. Inspect **`outputs/plan.json`** to see the candidate pool, selection rationale and stage history. Keep the JSON private because it can contain prompts, model responses and file paths.

## How it works

**1. Assess the available data.** The adaptive router selects components for the question. Build records available materials, what can be derived, missing inputs and the level of biological replication. For instance, samples collected at different stages can support a stage comparison without establishing that individual cells were tracked.

**2. Select methods, then compose analyses.** Each active Space, Time or Virtual Experiment component first identifies evidence gaps and selects relevant Units. A second model call reads the full selected Unit cards and writes candidate analyses in natural language. Virtual Experiment can use earlier spatial and temporal proposals as context. They remain hypotheses until tested.

**3. Select complementary proposals.** Each active analysis or experiment component aims for **6–10 candidates**. Synthesis chooses **8–10 in total** across the pool. The report maps each selected candidate ID to its Unit references so you can trace a proposal back to its methods.

| Resource | What it contributes |
| --- | --- |
| [**44 Unit cards**](src/spacomposer/data/analysis_units.jsonl) | 13 preparation and 31 analysis cards describe purpose, inputs, outputs, preconditions and limits. |
| [**45 scientific Skills**](src/spacomposer/data/skills/) | Method-specific guidance, implementation examples and output checks. The worker loads selected documents in full. |
| [**ScientificPlan**](src/spacomposer/contracts.py) | A structured handoff with inputs, dependencies, expected outputs, checks and scientific constraints for each work order. |

## Planning modes

Choose a mode with `--composer`. Use `adaptive` when you want the agent to decide which directions the question supports.

| Mode | Scope | Typical model calls |
| --- | --- | ---: |
| `adaptive` | Route the question to relevant components | Up to 10 |
| `build` | Assess data readiness and prerequisites | 2 |
| `space` | Spatial domains, neighborhoods and local associations | 5 |
| `time` | Measured stages, temporal trends or supported trajectories | 5 |
| `experiment` | Virtual interventions, controls and validation | 5 |
| `analysis` | Space and Time as separate analysis directions | 7 |
| `all` | Build, Space, Time and Virtual Experiment | 9 |

Space and Time can inform one proposal. The planner does not fit a joint spatiotemporal model. Call counts exclude retries, execution, review and optional graphical abstracts.

### Refine an early idea

**ReFine** is an independent entry point. It turns a research idea into one testable analysis chain with alternatives, validation and uncertainty. It needs no previous plan and does not start execution.

```bash
spacomposer-refine --seed "Does a spatial niche help maintain a distinct cell state?" \
  --data-notes "Spatial profiles with donor and condition labels." \
  --focus mechanism --output outputs/refined.json
```

### Plan with your own data description

Write the question and background in a UTF-8 `request.txt`. Optionally describe the dataset in `profile.json`, a JSON object. The example below also compiles the selected analyses into a `ScientificPlan` for inspection. Remove `--compile-output` if you only need the proposal.

```bash
spacomposer --composer adaptive --request-file request.txt \
  --data-profile profile.json --artifact tissue.h5ad \
  --output outputs/composer_result.json \
  --compile-output outputs/scientific_plan.json
```

The planner treats `--artifact` as a reference. Relative paths start in the directory where you invoke the planner. Each saved plan records its own relative references. Preserve that layout when moving files. Logical URIs work for planning. Act requires existing local files.

<details>
<summary>Inspect candidate counts, stage traces and context limits</summary>

- `metadata.unit_selections` records the methods chosen in stage one. Each accepted analysis cites at least one selected Analysis Unit. No fixed Unit sequence is required.
- `metadata.analysis_candidates` contains the proposed chains. `metadata.judge_result` records the final selection. Build supplies prerequisites and does not count toward the analysis target.
- `metadata.candidate_counts`, `metadata.axis_status` and `metadata.discarded_candidates` explain shortfalls. The planner keeps up to 10 candidates per component and up to 10 overall after synthesis. Unsupported directions may stop early. A Build-only plan can succeed on its own. An analysis plan with no usable selection fails.
- Check `success` and `termination_detail` before using results. Use fresh filenames to avoid reusing earlier output after a failed run.
- `metadata.model_calls` and `metadata.stage_trace` record request history. Each trace includes `original_chars`, `input_chars` and `compressed`. The default limit is 600,000 input characters per modular planning call. The model provider's token limit applies separately.
- To change the limit in Python, pass an explicit `AgentBudget` as `thinking_budget` to `ComposerAgent`. On overflow, the planner shortens long text fields while retaining the question, selected Unit cards and IDs. It stops with a size diagnostic if the input still exceeds the budget.

</details>

<details>
<summary>Export a graphical abstract</summary>

```bash
spacomposer-report --input outputs/plan.json --output outputs/plan.md --graphical-abstract
```

This sends report text to the model for one additional call and generates `outputs/plan.abstract.svg` alongside the Markdown report.

</details>

## Execution and review

Planning can end with the Markdown report. To run analyses, inspect the compiled work orders and use the optional `act` installation. The [execution interface](src/spacomposer/execution.py) also supports other backends.

> [!WARNING]
> **`spacomposer-act` and `spacomposer --run-dir` run model-generated Python with your account's permissions.** Read the safety guidance below before using either command. Reviewing a plan cannot guarantee what code the model will generate.

### Execution safety and data privacy

- Use trusted requests, plans, bindings, saved results and Skills. Run the entire Work process as an unprivileged user in an isolated container or VM. Mount input copies read-only, provide an empty writable output directory, restrict network access and set resource limits. Keep unrelated files, credentials and service sockets outside that environment.
- Conda environments, separate working directories, subprocess timeouts, partial environment filtering and output checks do not sandbox code. Generated scripts can read or change accessible files, use the network and start processes.
- Use de-identified inputs and a provider approved for the data. Planning sends the question, profile, artifact references and planning context. ReFine sends the seed and supplied context. Work can send paths, Skill text, work orders and log excerpts. Model-assisted Review can send worker notes, errors and previews of up to 31 data rows per CSV or TSV.
- Keep run directories and traces private, preferably outside the checkout. Check staged files and archives before sharing. Git ignore rules do not filter arbitrary archives.

<details>
<summary>Run a compiled plan with OpenHands</summary>

Replace `PATH_TO_PYTHON` with a scientific Python executable that has the required libraries. Check versions and usage rights first. Act needs a model with native tool calling.

```bash
spacomposer-act --plan outputs/scientific_plan.json \
  --analysis-python PATH_TO_PYTHON --output-dir act_run
```

Work loads registered candidate Skills first, then Unit mappings, then axis defaults if needed. OpenHands generates and runs an `analysis.py` for each work order. Each attempt has its own script and logs. The adapter checks exit status, declared outputs and any requested CSV column or JSON value checks. These checks cannot establish scientific validity.

Inspect `act_run/handoff.json` for the bound plan and `act_run/act_result.json` for worker reports. Add `--review` to generate a biological report after execution.

</details>

<details>
<summary>Review saved results or plan a follow-up</summary>

For a local evidence summary without model calls, use the standalone reviewer with trusted saved results.

```bash
spacomposer-review --plan act_run/handoff.json --execution act_run/act_result.json \
  --output-dir review --deterministic-only
```

For model-assisted interpretation, use a new output directory and omit `--deterministic-only`. Inspect `result_report.md` and `review.json` for findings, supporting result IDs and limitations. Check the referenced outputs before interpreting any claim.

```bash
spacomposer-review --plan act_run/handoff.json --execution act_run/act_result.json \
  --output-dir follow_up --decision continue --feedback "Check the pattern within cell types."

spacomposer --cycle-context follow_up/next_cycle_context.json \
  --output next/composer_result.json --compile-output next/scientific_plan.json
```

Decisions include `pending`, `stop`, `continue` and `repair`. Standalone interactive review can generate a follow-up plan under `next_plan`. It requires a separate Act invocation to execute that plan.

</details>

<details>
<summary>Start an interactive investigation with immediate execution</summary>

Use a new run directory. This command begins planning and execution in the first cycle.

```bash
spacomposer --request-file request.txt --artifact tissue.h5ad \
  --data-profile profile.json --analysis-python PATH_TO_PYTHON --run-dir investigation
```

Each cycle stores `plan.md`, `composer_result.json`, `scientific_plan.json` and an `act` directory. Inspect `findings.md` in successful attempts and `act/review/result_report.md` for the review. A failed model review preserves worker notes and records the fallback in `review.json`.

Choose `S` to stop, a listed number to pursue a question, `C` to write a question or `R` to describe a repair. **Continuing starts another planning and execution cycle.** The agent records the follow-up in `next_cycle_request.md` and `next_cycle_context.json`. End of input leaves the decision pending.

</details>

<details>
<summary>Use historical Thinker plans and bindings</summary>

The `legacy` planning mode preserves the earlier candidate flow. For a saved legacy result, choose a candidate selected by its judge.

```bash
spacomposer-act --plan plan.json --candidate base-01 --bindings bindings.json \
  --analysis-python PATH_TO_PYTHON --output-dir act_run
```

Provide `objective`, `input_artifacts`, `skill_ids` and `expected_outputs` in `bindings.json`. Add `fixed_parameters`, `boundaries`, `acceptance_checks` and `budget` as needed. Artifact paths can be relative to the bindings file. Review any nonempty legacy `allowed_tools` before migration. For a serialized `ScientificPlan`, omit `--candidate` and `--bindings`.

For older review records, `--request-file` and `--data-profile` can supply missing context.

</details>

## Development

Install the development extra from the repository root. The offline tests use fixtures and stub models.

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
python -m build
```

[pyproject.toml](pyproject.toml) declares dependencies. [requirements.txt](requirements.txt) installs the development extra. Build from a clean checkout and inspect the source and wheel archives before publishing. The wheel includes Unit cards, Skill documents, the license and notices.

## License

Original project material is available under [Apache 2.0](LICENSE). Scientific packages, data, weights and services retain their own terms. Check the [third-party notices](THIRD_PARTY_NOTICES.md) before using or redistributing examples. CellOracle restricts use to non-commercial academic purposes.
