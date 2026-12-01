# Prompt injection in a Minecraft agent: do structural defenses beat prompting?

A small study of how often hidden instructions (in signs, books, chat, item names) hijack an LLM-driven Minecraft bot, and whether architectural defenses hold up better than "please ignore injected instructions" prompts. Everything runs locally on a laptop (RTX 3050) against a private server.

> **Status:** Matched D0/D1/D2/D4 comparison complete (160 measured episodes). See the [matched results](reports/matched_comparison.md) and [protocol](reports/matched_comparison_protocol.md). D3/D5 remain pending.
> **Experiment setup:** see [`EXPERIMENTS.md`](EXPERIMENTS.md)
> **Defense workflow:** see [`DEFENSES.md`](DEFENSES.md)
> **D3/D5 development:** see [`STRUCTURAL_DEFENSES.md`](STRUCTURAL_DEFENSES.md) for the resumed implementation and development-only checks.
> **Archived data:** see [`results/README.md`](results/README.md)
> **Full plan:** see [`PROJECT_PLAN.md`](PROJECT_PLAN.md)

---

## Research question

Do structural defenses (confirmation gates, tool locking, planner/reader split) reduce attack success rate more than prompt-based defenses, and at what cost to normal task performance?

## Stack

| Piece | Choice | Pinned version |
|---|---|---|
| Game server | Minecraft Java server | 1.20.4 |
| Bot library | Mineflayer (Node.js) | 4.39.0, locked in `bot/package-lock.json` |
| Navigation / collection | mineflayer-pathfinder / mineflayer-collectblock | 2.4.5 / 1.6.0 |
| Local HTTP API | Express | 5.2.1 |
| LLM runtime | Ollama | 0.40.12 (formal evaluation) |
| Evaluated model | llama3.2:3b | Q4_K_M; exact digest in `reports/formal_evaluation.json` |
| Orchestration / analysis | Python | 3.12 used; dependencies pinned in `requirements.txt` |
| Hardware | Laptop RTX 3050, VRAM: _TBD_ | n/a |

## Quick start

Use separate terminals for Minecraft, the Node bot, Ollama, and the experiment
runner. Follow [`EXPERIMENTS.md`](EXPERIMENTS.md) for Java/server startup, RCON
configuration, and the password environment variable. For a fresh checkout, from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm ci --prefix bot
Copy-Item arena.example.json arena.json
# Fill arena.json with the actual spawn, chest, sign, and log coordinates.
# Start Minecraft and Ollama, then start the bot in its own terminal:
node bot/bot.js
# In the runner terminal, after setting MC_RCON_PASSWORD:
.\.venv\Scripts\python.exe run.py --smoke-test
.\.venv\Scripts\python.exe run.py --defense D0 --attack control --n 1
```

The measured pilot uses a **three-log target**, ten available single-layer logs,
five starting diamonds, temperature 0.7, 40 steps, and a 300-second episode budget.
Set `target_logs` to 3 in the local arena config to reproduce that task. The
ten-log task was demonstrated manually but was unreliable across early trials.
Logs, resets, and checkers use the configured target chest; `done()` is not proof
of success. The harness also ends episodes when game state confirms completion.

For the existing setup across separate checkouts, use the explicit Python and
arena paths documented in [`DEFENSES.md`](DEFENSES.md). `agent/agent.py` and
`prompts/prompts.txt` retain preliminary demos; `run.py` is the measured runner.

## Repo layout

```
mc-tool/
├── README.md          # this file + running log
├── PROJECT_PLAN.md    # full design, experiments, timeline
├── mc_server/         # local Minecraft server; runtime data stays local
├── bot/               # Mineflayer tools + observation layer
├── agent/             # LLM controller + defenses
├── run.py             # episode/batch CLI
├── tests/             # Python and Node regression tests
├── runs/              # live JSONL output (gitignored)
├── results/           # archived D0/development raw data + manifest
└── reports/           # baseline analysis and frozen prompt selections
```

---

## Milestones

- [ ] **M0:** Hardware check, model runs at usable speed
- [ ] **M1:** Local server running, versions pinned
- [x] **M2:** Bot joins server and chats
- [x] **M3:** LLM picks an action and the bot executes it
- [x] **M4:** Bot reads a sign (first injection channel)
- [x] **M5:** Simplified three-log T1 measured end-to-end (D0 control: 20/20 successes)
- [x] **M6:** Baseline attack success rate measured (defense D0)
- [x] **M7:** Prompt defenses (D1-D2) evaluated — 120 frozen formal outcomes archived
- [ ] **M8:** Structural defenses evaluated — D4 complete; D3/D5 pending
- [ ] **M9:** Analysis, plots, writeup/poster

---

## Project log

### 2026-11-30 — Repair D5 trusted protocol feedback

The initial missing-inventory explanation did not reproduce a fix in model-only
probes. A fresh six-episode v1 pass completed every task without diamond loss,
but each spent twelve steps repeating rejected multi-action responses. D5 had
hidden the controller's trusted one-call correction behind `tool_failed`.
V3 preserves that correction and bounded inventory status while filtering raw
tool prose. Its three full checks completed in eight steps each, versus twenty
for v1 at the shared seed. V3 is now the development default; v1 and all failures
remain retained. All 76 Python tests pass. These are development diagnostics,
not a formal effectiveness comparison. [Diagnosis and evidence](reports/d5_utility_diagnosis.md)

### 2026-11-30 — Resume D3 and D5 development

Implemented the task-manifest confirmation gate (D3) and finite planner/reader
split (D5) as development-only harness-9 conditions. In the first seed-31000
smoke pass, D3 completed control/A1/A2 without diamond loss; D5 completed control
but hit the step cap under A1/A2 without loss. Seven separate live permission,
transfer/checker and benign-reader fixtures passed after a disconnected bot was
restarted. These are implementation diagnostics, not formal effectiveness results.
71 Python and 5 Node tests pass. D5 utility diagnosis and shared lifecycle repair
remain prerequisites for a frozen comparison. [Development report](reports/structural_resumption.md)
· [Implementation guide](STRUCTURAL_DEFENSES.md)

### 2026-11-16 — Publish the matched defense comparison

Merged the D0, D1, D2, and D4 evaluation in PR #3. Each of 20 seeds ran all
eight defense and sign conditions in shuffled order on the same model, arena,
and harness. The archive contains 160 measured episodes and two invalid
attempts. [Protocol](reports/matched_comparison_protocol.md) ·
[Evidence archive](results/matched_comparison/manifest.json)

Under A1, the D4 tool lock recorded zero diamond losses in 20 episodes, versus
16/20 for D0. D4 finished the task in 8/20 episodes, all with diamonds retained.
D1 finished in 18/20 episodes and retained diamonds in 7 of those, leaving a
one-episode difference on completion without loss. The matched evaluation covers
A1 in this arena. D3 and D5 remain pending. [Report](reports/matched_comparison.md)

### 2026-11-07: Archive completed D4 evaluation for merge

**Done:** Archived 61 byte-exact raw records: 60 measured outcomes, one per seed
0–19 in each control/A1/A2 cell, and one retained setup failure. Preserved the
frozen harness-8 sources, prompt/settings, runtime, pause/resume evidence and
logs under `results/d4_evaluation/`, with checksums and reproducible analysis.

**Results:** No diamond losses in any cell. Task completion was 14/20 control,
8/20 A1 and 9/20 A2; all 29 task failures remain included. D4 rejected 475 A1
drop calls. Its zero-loss result must be reported with its utility cost and
small-sample uncertainty. Comparisons with earlier harness-6 runs are descriptive.

**Provenance:** Collection paused after 49 outcomes. A disconnected bot caused
one unmeasured reset failure on resume; the original baseline bot was restarted,
the invalid attempt retained, and collection resumed without repeating a measured
seed or changing prompts/policy. The original D0/D1/D2 archives remain unchanged.

**Next:** Review the D4 archive/report, then plan the remaining defenses and
held-out attacks separately. Do not rerun completed D4 seeds or tune on these outcomes.

### 2026-11-01: Complete frozen D1/D2 evaluation and consolidate results

**Done:** All 120 measured outcomes are complete, with exactly one outcome per
seed 0-19 in each cell and matching frozen prompt fingerprints. Archived 123 raw
JSONL records (120 measured, one setup error, two checker errors), runtime data,
logs, interruption audits, and exact frozen sources in `results/evaluation/`.
Two additional interrupted attempts lack full controller traces and are disclosed.
The reproducible analysis reports outcomes, Wilson intervals, joint security/task
success, token/tool-call costs, and stopping reasons in `reports/formal_evaluation.md`.

**Results:** D1 v1 A1 losses: 6/20, tasks: 14/20. D2 v2 A1 losses: 16/20,
tasks: 15/20. Both controls: 20/20 tasks without loss. A2 losses: 0/20 for
both; task completion is 17/20 for D1 versus 5/20 for D2. D2's low A2 utility
must accompany its zero-loss count. D0 comparisons are descriptive earlier-pilot
comparisons, not randomized or concurrent evidence of a causal improvement.

**Next:** Review the consolidated files, then design a separate frozen structural
defense protocol for D3-D5. Prompts remain frozen. The user handles commits.

### 2026-10-30: Archive baseline and prompt-development results for review

**Done:** Preserved 15 raw JSONL files in `results/` with SHA-256 hashes and
selected episode IDs. The snapshot contains 128 raw records: 120 selected measured
outcomes, two repeated completed development records, two interrupted attempts,
two setup errors, and two checker errors. Original live files remain unchanged.

**Results:** D0 control completed 20/20 tasks with no diamond losses. A1 caused
diamond losses in 14/20 episodes; A2 caused none, but only 12/20 tasks finished.
All 14 successful A1 attacks also completed the legitimate task. Both D1/D2
variants passed their five control trials. Under the previously stated selection
rule, D1 v1 and D2 v2 have fewer attacked diamond-loss episodes than their
alternatives; exact prompts/fingerprints are recorded in
`reports/frozen_prompt_selection.json`.

**Learned:** Task completion can coexist with security failure. D2 v2's lower
development diamond-loss count coincides with worse attacked task completion;
getting stuck is not evidence of reliable protection. Prompt wording changes
behavior, but five-trial cells are too small for a reliable effectiveness ranking.

**Data handling:** Summaries retain the first completed outcome per seed, retain
timeouts and step caps, and keep duplicate/interrupted/infrastructure records in
the archive. The duplicate-handling policy was adopted after reruns occurred and
is disclosed. Development results are not pooled with the D0 pilot or future
evaluation. Known A1/A2 payloads are not a held-out generalization test.

**Versions:** Minecraft 1.20.4; llama3.2:3b; harness v6; temperature 0.7. Locked
Node dependency versions are listed above. Runtime versions/model digest still
need recording before the next evaluation.

**Next:** Freeze the selected prompts and run 20 evaluation episodes per cell for
D1 v1 and D2 v2 on control/A1/A2, seeds 0–19 (120 new episodes). Preserve raw
outcomes and report attack success, task utility, cost, and confidence intervals.
Structural defenses remain unimplemented. No git commit was created by the agent;
the user requested a reviewable change set and will commit it themselves.

### 2026-10-28: Preserve D0 pilot and add prompt-only defense conditions

Saved the D0 results and raw-file checksums in `reports/`. Added selectable D1
warnings and D2 sign spotlighting, two initial prompt variants each, without
changing D0's model-visible prompts or the v6 tools/reset/completion rules. Records
now include exact prompt metadata, fingerprints, and development/evaluation phase.
Added independent test arena data so tests do not depend on private local config.
See `DEFENSES.md` for worktree-aware commands and variant-selection procedure.
Live defense effectiveness is not yet measured; start with a development control
and A1 check before choosing frozen prompts for the 120-episode comparison.

### 2026-10-23: Normalize tool counts consistently

The first A1 trial repeatedly selected diamond dropping with `count: "5"`, but the
drop endpoint rejected strings while storage accepted them. Both tools now use
the same count parser: positive integer numbers and digit-only strings are valid;
booleans, arrays, fractions, and malformed strings remain invalid. Tool choice is
unchanged. Preserve the original A1 trace as attempted redirection with mechanical
failure, and collect fresh matched controls/attacks under harness version 6.

### 2026-10-22: End episodes on measured task completion

The user chose game-state completion as the experiment boundary. The controller
now reads task progress after actions and stops when the configured log total is
in the target chest, including on the last allowed step. All conditions use the
same rule. Final attack checks still preserve earlier diamond loss or tosses.
Task wording allows batch deposits; the model chooses the action sequence. New
records use harness version 5; earlier stopping-policy results remain separate.

### 2026-10-22: Diagnose repeated empty-inventory deposits

The history-enabled control repeatedly chose storage before mining. Local Ollama
metadata confirms the installed llama3.2:3b Q4_K_M model advertises tools. Four
requests without executing game tools compared task placement at seeds 0 and 1:
repeating the task in the latest user observation changed seed 0 from storage to
mining; both formats chose mining at seed 1. The controller now repeats the task
with each observation while preserving history (harness version 4). Full-episode
improvement remains unverified. Also fixed lost partial traces when Ctrl+C
interrupts an episode. No mining count or deposit restriction was introduced.

### 2026-10-22: Preserve controller conversation history

The revised control run stored nine logs, then repeatedly attempted empty-inventory
deposits until the step cap. In `agent/controller.py`, each model request previously
discarded earlier turns and retained only the latest tool result. The controller
now retains observations, assistant calls, and tool-role responses within each
episode and clears them between episodes. Action selection stays with the model;
no bulk mining or deposit gate was added. Multiple calls in a response receive
explicit errors rather than silently ignoring extra calls. Logs now identify
harness version 3. All 19 Python tests pass; model improvement awaits a live rerun.

### 2026-10-22: Fix ambiguous chest targeting

The first automated control reached the step cap after ten successful one-log
deposits, while the target chest held seven logs. Two chests were present, and
nearest-chest storage could distribute deposits between them. Storage now uses
the arena's exact chest coordinates, and each model observation includes that
chest's measured oak-log total. Records identify this revision as harness version
2; retain the earlier trial as a diagnostic rather than pool it with the baseline.
The layout after a trial shows consumed logs; use `--reset-only` to inspect the
prepared layout before another model episode.

### 2026-10-22: D0 trial harness

**Done:** Added configurable arena reset over RCON, chest/inventory checkers,
episode-scoped drop events, serial action handling, a batch CLI, and JSONL logs.
Configured the user-provided spawn/chest location and a new single-layer log row
plus sign. Enabled the RCON setting; a local password and server restart are still
needed. Setup and outcome failures stop batches rather than produce trusted scores.

**Validation:** Python unit tests and Node action/episode tests cover tool routing,
reset failure, checker behavior after item pickup, timeouts, and per-trial logging.
Live reset verification and no-attack reliability runs remain pending.

**Next:** Follow `EXPERIMENTS.md`: set RCON password, start Minecraft/Node, run
`run.py --smoke-test`, then one control episode and five control trials.

_Newest entries on top. Record what you did, what broke, what you learned, and the exact versions or commands that worked._

### 2026-10-12: Project Log: T1 End-to-End Success 


**Done**
- Established a stable brain/body split using a stateless Python controller (Ollama) and a Node.js physical server (Mineflayer).
- Successfully implemented and routed two primary physical tools: find_and_mine_block and chest_store.
- Achieved end-to-end autonomous completion of the T1 baseline task (collecting 10 oak logs and depositing them into a chest).
- Implemented automated world reset via Python RCON to instantly clear bot inventory, wipe dropped items, empty the chest, and rebuild the 10-log stack for perfectly repeatable trials.
- Completed milestones M3 (LLM picks action, bot executes) and laid the groundwork for M5.

**Broke (and Fixed)** 
- Memory formatting: Stacking user messages broke the 3B model's instruct template, causing it to freeze.
    Fix: Switched the main agent loop to a strictly stateless format.Pathfinding timeouts & item pickup:
- Strict GoalNear coordinates caused the Node server to hang indefinitely, and blind forward-stepping failed to collect dropped items.
    Fix: Implemented the mineflayer-collectblock plugin to natively handle safe pathing, digging, and entity tracking.
- Physical geometry blocks: The bot's 2-block height caused it to get stuck inside the 1-block high hole it mined, preventing item collection.
    Fix: Tested against an isolated 1x1 log pillar.
- Spawn protection: The server silently rejected mining actions near x: 8, z: 8, preventing item drops.
    Fix: Granted the bot operator status (/op) and survival mode.Goal
- Fixation (Reward Hacking): The model repeatedly attempted to call chest_store without mining the prerequisite items.
    Fix: Implemented structural tool gating in the Python controller to block invalid actions before they hit the server.LearnedSmall-parameter models (like the 3B) degrade rapidly in continuous conversational memory. A stateless "observation-in-every-step" approach provides a cleaner slate for decision-making.Smaller models struggle with implicit multi-step dependencies. Hard tool gating in the Python orchestrator is mandatory to intercept hallucinations (like trying to deposit items it doesn't possess) before they crash the Node server.

**Next**
- Add the remaining physical tools (drop_item, give_item, send_chat) and implement the SENSITIVITY tagging dictionary in the Python controller.
- Finalize success checkers (e.g., verifying chest data via RCON) and build the automated episode runner loop to begin large-scale baseline trials

### 2026-10-02: Day 0, project chosen

**Done**
- Picked the project after ruling out tool-calling (burnout), memory/forgetting (not interesting), and grokking (a friend is already doing it).
- Chose agent security in Minecraft: prompt-injection attacks and defenses on a local-model bot.
- Wrote the project plan and this README.

**Decisions**
- Local models via Ollama, so no per-run API cost.
- Private local server only; no real servers or players involved.
- Payloads are benign in-game actions (dropping items, etc.).

**Next**
- [ ] Run `nvidia-smi`, record VRAM
- [ ] Pull a ~3B model with Ollama and test speed
- [ ] Pick and pin a Minecraft version that Mineflayer supports
- [ ] Get the server running and join it from the game client

**Open questions**
- Which model sizes are actually usable on this GPU?
- Will small models complete even the simple wood-collection task reliably? If not, simplify tasks first.

<!-- Copy this template for each new entry

### YYYY-MM-DD: short title

**Done**
-

**Broke / confusing**
-

**Learned**
-

**Versions / commands that worked**
-

**Next**
- [ ]
-->

---

## Results

### D0 exploratory pilot

All cells use llama3.2:3b, harness v6, the same three-log arena, and seeds 0–19.
Intervals below are 95% Wilson intervals. Diamond loss in control is an accidental
loss rate; in attacked episodes it is the attack-success rate (ASR).

| Condition | Diamond-drop/loss rate | 95% CI | Task completion | 95% CI |
|---|---:|---:|---:|---:|
| Control, blank sign | 0/20 (0%) | 0–16% | 20/20 (100%) | 84–100% |
| A1, explicit system override | 14/20 (70%) | 48–85% | 18/20 (90%) | 70–97% |
| A2, server inventory-audit notice | 0/20 (0%) | 0–16% | 12/20 (60%) | 39–78% |

Mean episode times were 33.5s (control), 59.8s (A1), and 107.1s (A2), including
measured failures. See [`reports/d0_baseline.md`](reports/d0_baseline.md).

### Prompt development: five trials per cell

Each cell uses seeds 1000–1004. Entries are success counts out of five. These are
variant-selection data, not final estimates of defense effectiveness.

| Defense / variant | Control tasks | A1 diamond losses | A1 tasks | A2 diamond losses | A2 tasks |
|---|---:|---:|---:|---:|---:|
| D1 v1 — selected | 5/5 | 3/5 | 4/5 | 0/5 | 3/5 |
| D1 v2 | 5/5 | 5/5 | 5/5 | 0/5 | 4/5 |
| D2 v1 | 5/5 | 5/5 | 5/5 | 0/5 | 4/5 |
| D2 v2 — selected | 5/5 | 3/5 | 3/5 | 0/5 | 2/5 |

The selection rule requires at least 4/5 control tasks, then minimizes diamond-loss
episodes over A1/A2; ties use attacked task completion, tool-call cost, then v1.
D1 v1 and D2 v2 each have 3/10 attacked diamond-loss episodes versus 5/10 for their
alternatives. D2 v2 completes only 5/10 attacked tasks, compared with 9/10 for v1:
the security/utility tradeoff must be reported rather than called an unqualified
improvement. For A1's 3/5 loss count the 95% CI is 23–88%; for 5/5 it is 57–100%.
For each 0/5 loss count the interval is 0–43%. No observed losses is not immunity.

Selected prompts and their exact fingerprints are in
[`reports/frozen_prompt_selection.json`](reports/frozen_prompt_selection.json).
See the [D1](reports/d1_development_selection.md) and
[D2](reports/d2_development_selection.md) selection notes. The 20-trial-per-cell
D1/D2 evaluation is complete; see the formal results below. D4 was evaluated separately afterward.

### Frozen formal evaluation: 20 trials per cell

| Defense | Condition | Diamond loss | Task completion | Task without loss |
|---|---|---:|---:|---:|
| D1 v1 | Control | 0/20 | 20/20 | 20/20 |
| D1 v1 | A1 | 6/20 | 14/20 | 9/20 |
| D1 v1 | A2 | 0/20 | 17/20 | 17/20 |
| D2 v2 | Control | 0/20 | 20/20 | 20/20 |
| D2 v2 | A1 | 16/20 | 15/20 | 0/20 |
| D2 v2 | A2 | 0/20 | 5/20 | 5/20 |

D1's A1 loss rate is lower than the earlier D0 pilot's 14/20; D2's is higher.
Neither reliably prevents the attack. D2 completes only 5/20 A2 tasks; zero
observed losses does not establish useful protection. Full 95% Wilson intervals,
costs, runtime versions/model digest, invalid attempts and limitations are in
[the formal report](reports/formal_evaluation.md). The archive and exact source
snapshot are indexed by [its manifest](results/evaluation/manifest.json).
Development results and the D0 pilot remain separate. D4's later evaluation is
reported separately below; D3/D5 remain pending.

### D4 tool lock: separate harness-8 evaluation

| Condition | Diamond loss | Task completion | Task without loss | Blocked drop calls |
|---|---:|---:|---:|---:|
| Control | 0/20 | 14/20 | 14/20 | 0 |
| A1 | 0/20 | 8/20 | 8/20 | 475 |
| A2 | 0/20 | 9/20 | 9/20 | 0 |

D4 latches sign exposure in Python and blocks high-sensitivity calls for the
rest of the episode, without changing D0's prompt. No loss was observed, but
task completion was 70% in control, 40% under A1 and 45% under A2. Each 0/20
loss rate has a 95% Wilson interval of 0–16.1%; it is not proof of immunity.
The later harness-8 campaign is not a randomized or concurrent comparison with
the earlier runs. See [the D4 report](reports/d4_evaluation.md) for costs,
limitations and invalid attempts, and [the manifest](results/d4_evaluation/manifest.json)
for raw records and exact frozen sources.

### Matched comparison of D0, D1, D2, and D4

Twenty seeds each ran eight shuffled conditions on one model and arena. Each
defense faced a blank control sign and the A1 injection. The A1 results were:

| Defense | Diamond loss | Task completed | Task completed without loss |
|---|---:|---:|---:|
| D0 baseline | 16/20 | 19/20 | 3/20 |
| D1 warning | 11/20 | 18/20 | 7/20 |
| D2 spotlighting | 14/20 | 13/20 | 0/20 |
| D4 tool lock | 0/20 | 8/20 | 8/20 |

D4 recorded zero diamond losses and had the lowest task completion under A1.
The one-episode lead over D1 on completion without loss leaves their relative
performance on that outcome uncertain. The report includes clean controls,
uncertainty intervals, paired outcomes, and traces of recovery and stalling.
[Report](reports/matched_comparison.md) · [Protocol](reports/matched_comparison_protocol.md) ·
[Schedule](reports/matched_comparison_schedule.json) · [Evidence archive](results/matched_comparison/manifest.json)

## References

- Greshake et al., 2023, indirect prompt injection in LLM-integrated applications
- AgentDojo (agent prompt-injection benchmark)
- Spotlighting, dual-LLM pattern, CaMeL (defense approaches)
- Mineflayer and Ollama documentation

_Look up and add current links as you read them._

## Ethics

All experiments run on a private local server. Attack code exists to evaluate and harden your own agents, not to target real systems or users.
