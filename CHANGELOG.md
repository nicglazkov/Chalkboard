# Changelog

All notable changes to Chalkboard. Newest first; the format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow
[Semantic Versioning](https://semver.org/). `VERSION` is the single source of
truth: every change merged to main bumps it and adds an entry here
(`python scripts/bump_version.py patch "what changed"`). A running server
reports its version at `/version`.

## [0.9.4] - 2026-12-04

- The server refuses requests forged by other websites: a cross-site form post can no longer start a job, and DNS rebinding is blocked by a Host check. Extra host names go in CHALKBOARD_ALLOWED_HOSTS

## [0.9.3] - 2026-12-04

- opentelemetry-api is held below 1.46. 1.46.0 came out today and makes fastapi 0.165 raise on every request, so a fresh install of the web UI would fail

## [0.9.2] - 2026-12-04

- Security policy with private reporting, and the contact address is out of the SDK metadata

## [0.9.1] - 2026-10-23

- README: frames from three new example videos (e^x derivative, CMOS inverter, Dijkstra) with length, narrator and Claude cost

## [0.9.0] - 2026-10-23

- Docker in one command: `docker compose up --build -d` runs the web UI, the pipeline and Manim in one container (root `Dockerfile` and `compose.yaml`), rendering inside it. Videos land in `./output`; the library index, checkpoints and the Kokoro model cache live in the `chalkboard-data` volume. Tested end to end on an M1 Max: build, `/version`, a run from `docker compose exec`, the video in the library.
- Fixes found by that test, in both images: the Manim 0.21.0 base image has no `perl` or `curl`, so `tlmgr` installed nothing while exiting 0, and every LaTeX render failed (`mathtools.sty` not found). The images now install both, run `tlmgr update --self`, and check the packages with `kpsewhich`. The app image runs on its own Python 3.12, since the base image's 3.14 is too new for Kokoro.
- `LIBRARY_DB` sets where the library index lives (default `library.db`). In the image, `/version` reports the commit passed at build time (`GIT_COMMIT`).
- README: copy-pasteable quick starts for Docker, macOS (Apple Silicon, tested) and Linux. Python is 3.10 to 3.12 (Kokoro does not install on 3.13+), BasicTeX needs `dvisvgm` and `tlmgr update --self`, CMU Serif comes from `font-computer-modern`.
- `.env.example` no longer selects OpenAI by default; with no narrator set, Kokoro is used, as the README says.

## [0.8.0] - 2026-10-20

- Circuit schematics: a new design-system module, `chalkboard_circuits`, with real schematic symbols: `Wire` (square corners, junction dots), `Junction` (node dot or open terminal), `CurrentArrow`, `Resistor` (zigzag), `Capacitor`, `VSource`, `Switch` (open / closed, animatable), `Ground`, `Supply`, `NMOS` / `PMOS` (gate bubble, optional body terminal, g/d/s labels, any orientation), and the standard arrangements `CmosInverter` (optional load capacitor, highlightable pull-up / pull-down paths), `ResistorLoadInverter`, `PassTransistor` (with its load capacitor), `InverterGate` and `InverterChain` (buffer chain with stage sizes), plus `CircuitGroup` for highlighting a current path. Every symbol uses theme tokens, places its label beside the body (off the wires) and exposes named terminals that follow moves and scaling, so schematics are wired terminal to terminal.
- Scenes draw circuits as schematics: the scene prompt imports and documents the symbols and requires every circuit the narration names to be drawn with them, with the same elements, values and topology, never as labelled boxes. A new AST guard rejects a circuit element drawn as a box (`ChalkBox("R_1")`, `ChalkBox("NMOS")`, `NetworkNode("M_1")`), the code review checks that each schematic matches the script, and visual QA reports circuits drawn as boxes or not matching the narration.
- Layout check: schematics are measured part by part (wires are connectors, labels are checked as text), so a schematic's mostly empty bounding box does not produce false overlaps.

## [0.7.1] - 2026-10-10

- Fix: runs that start together on a fresh checkpoint DB no longer fail with "database is locked". SQLite skips its busy timeout when several new connections race to switch the DB to WAL, so the one-time checkpoint setup now retries with backoff (up to the 30 s lock wait). Fixes the intermittent failure of `test_concurrent_runs_share_the_checkpoint_db` on main.

## [0.7.0] - 2026-10-09

- Cost: a lecture-length video now costs about $3 of Claude spend end to end, including the script, fact check, scene code, review, layout fixes, render-time visual QA and its fixes (measured on the inputs of the two lectures that cost $15.69 and $11.21 in 0.5/0.6: $3.10 for a 5:54 video and $2.76 for a 4:15 one, both passing visual QA, with fewer layout violations and exact cue sync), in a third to a half of the wall time. A 1:20 topic costs $0.40 (0.6.0: $0.99). The defaults are the cheap path; every lever has a setting that restores 0.6.0 (README, Models and effort).
- Thinking was the spend: the scene agent at effort high wrote ~96k output tokens for one 8-segment lecture, ~76k of them thinking. Scene parts are now written at effort `low` from a `medium`-effort visual plan; revisions run at `high`. New sub-roles `manim_plan` and `manim_fix` with their own `CLAUDE_EFFORT_` / `CLAUDE_MODEL_` settings fall back to the `MANIM` ones.
- Revisions of a scene written in parts answer with search/replace edits to the part (a few hundred to a few thousand output tokens instead of the whole method); edits that do not apply get one re-ask for the whole method. A visual-QA fix is shown the frames QA judged for its segments and every issue it reported.
- Prompt caching: the 13k-token scene system prompt, the timed script and the visual plan are cached and shared by every part call, revision and QA fix (cache reads at $0.20 instead of $4 per million tokens); the parts start staggered so they read the prefix instead of each writing it. The script's context files are cached for fact-check rewrites (a rewrite went from $0.40 to $0.12-0.19). `PROMPT_CACHE`, `PROMPT_CACHE_TTL`.
- Costs stay known with caching: `pricing.py` prices cache reads and 5-minute / 1-hour cache writes, `run_stats.json` adds `cache_read_tokens` / `cache_write_tokens` (total and per agent) and `calls`, every Claude call in order with its label, role, model, effort, tokens and cost.
- The scene calls no longer see the context files (`MANIM_CONTEXT=off`; the 44k-token lecture PDF made each plan call 65k tokens); the fact-checked script carries the source.
- Visual QA runs on Claude Sonnet 5.5 (it found the same errors as Opus on the same frames, at about half the price) with frames scaled to 1280 px (`QA_FRAME_WIDTH`; a 10-frame call went from 35k to 22k input tokens with the same findings). After a fix of a scene in parts, QA re-checks only the rewritten segments, on the frames a full pass samples.
- Claude's code review runs once per run (`CODE_REVIEW_ROUNDS`, default 1); 0.6.0 ran up to three reviews and two part rewrites. Sonnet was measured as a reviewer and rejected (it rejected a sound scene with self-contradicting notes).
- `scene_plan.json` is written next to `scene.py`, so a visual-QA fix keeps following the plan (and reads the cached prefix).

## [0.6.0] - 2026-10-09

- Big topics no longer fail for lack of output room. `max_tokens` caps Claude's thinking plus its answer, and the scene call's fixed 48000 ran out on wide lecture recaps, sometimes before writing any code (`no text block ... ['thinking']`), then repeated the identical call twice more. Measured: one 8-segment scene needs about 81k output tokens (58k thinking, 22.5k code). A call that runs out of room is now retried with the model's whole output cap (128000 on Opus 5.5, read from the Models API) and then with one effort level less thinking, never repeated unchanged; each step is logged and recorded in `run_stats.json` (`budget_retries`). Budgets above 16000 always stream, and per-call timeouts grow with the budget.
- Wide scripts (7+ segments or 5000+ characters) are written in parts: a short visual plan (title, roles per concept, layout, what is on screen at the end of each segment), then one method per group of about three segments, written concurrently and assembled into one normal `ChalkboardScene`, so the AST guards, code review and layout dry-run see one scene. A scene too long for one response falls back to parts too (`SCENE_CHUNKING` = `auto`, `always`, `off`). Validator feedback goes back only to the part whose lines or segments it names. Visual QA revisions do the same: the parts are read back from `scene.py`, so a QA fix rewrites the named parts with their current code instead of the whole scene.
- The script agent gets 32000 tokens (a high-effort rewrite with a research brief ran out at 16000 twice) and, if still too long, a tighter length instruction instead of failing. Fact check and code review get 16000, research 32000.
- Non-interactive runs (`--yes`, the server) no longer dead-end when the fact check still has notes after three script attempts: the run continues with the latest script and keeps the notes in `run_stats.json` (`warnings`). Interactive runs still escalate.
- `run_stats.json` adds `by_agent` (calls, tokens, cost and out-of-room calls per agent), `scene_parts` and `warnings`, and is now written for runs that fail before producing a scene. `usage` events carry `max_tokens`, `effort` and `stop_reason`.

## [0.5.1] - 2026-10-09

- Axis tick labels follow the step. `ChalkAxes` hard-coded 0 decimals, so a 0 to 2.5 V axis in 0.5 V steps read "0, 1, 2, 2, 2" (runs 3253240e and 9043e20b). Tick labels now show the decimals the step needs (0.5 -> "0.5, 1.0, ... 2.5", 0.25 -> two places, integer steps including `1.0` -> none) in `ChalkAxes`, `ChalkAxis` and, through a house-style patch on `NumberLine`, raw `Axes` / `NumberLine` / `NumberPlane` calls too; a scene that passes too few decimals is corrected, more are kept.
- New layout check `label_on_curve`: a plotted curve that runs through a text label (tested on the curve's sampled path, not its bounding box) is flagged in the dry-run, so the scene is revised before rendering. On Nic's library it found two real crossings (one QA had missed) and no false ones.
- `ChalkAxes.hline(y, label=)` / `vline(x, label=)`: reference lines whose value label sits outside the plot. The scene prompt says to keep labels off curves and not to pass `decimal_number_config`.
- `main.py` exits promptly once the run's files are written, even if a worker thread is stuck in a timed-out API call; a closed output pipe (an ssh or `wsl.exe` session that went away) no longer aborts the run (244514b9 lost its QA pass and was recorded as failed); the checkpoint DB waits up to 30 s for another run's lock instead of failing.
- Remote use: the skill explains how to run main.py detached and follow its log, so a stalled ssh session cannot leave a client waiting after the video is done.

## [0.5.0] - 2026-10-07

- Chapters follow what is on screen. Before, a video had exactly one chapter per narration segment (3 to 8 per video, 3 to 4 at low effort) titled with the segment's first 60 characters, so a list of ten items packed into four segments showed chapters only at items 1, 3, 6 and 9. The script agent now marks every step, item or idea the visuals present with a silent `[[ch: Short title]]` marker tied to the cue where that item appears, so ten steps give ten chapters with short, meaningful titles (`3. Region test`).
- Chapter times come from the cue they are tied to on the final, paced timeline (the moment the step is spoken and its visual lands). Chapters closer than 4 seconds are merged, except numbered steps; the first chapter starts at 0:00. Titles in `chapters.txt` are escaped for FFMETADATA.
- `chapters.txt`, the chapters embedded in `final.mp4` and the printed YouTube list come from one place (`pipeline/chapters.py`). The timeline API returns `chapters` (start, end, title, segment, cue, numbered, source) next to `segments`.
- Video page: a Chapters row on the timeline with a clickable tick per chapter, the title where it fits, else the step number, else just the tick (title in the tooltip; readable at phone width); the old row is now named Scenes. The Chapters tab highlights the current chapter.
- Videos made before this version keep their existing one-chapter-per-scene list; nothing finer is invented for them. Captions are unchanged.

## [0.4.0] - 2026-10-06

- Pacing: videos are paced like a person presenting. After each scene's last word the finished picture holds still and silent for at least 2 seconds (also at the end of the video) before the next scene's transition, which now runs after the hold. Real pauses are inserted at sentence ends, after questions, at a colon before a result, and at `[[beat]]` / `[[pause]]` markers the script agent places sparingly; cue times, captions, chapters and the timeline move with every pause, so word-level sync stays exact.
- Slower, clearer default delivery: the `relaxed` pace speaks at 0.94x through each voice's native speed control (ElevenLabs `voice_settings.speed`, Kokoro, OpenAI); `--speed` multiplies it.
- Presets `relaxed` (default), `normal`, `brisk` via `--pace`, the `pace` API and SDK field, the Pace chips in the web UI and `PACE` in `.env`; `SCENE_HOLD_S` and `PACE_SPEECH_SPEED` override single values. The manifest and `run_stats.json` record the pace.
- Script and scene prompts: one idea per short sentence, questions before answers, signposts and a recap; one main reveal per cue and a still hold. The layout check flags animations that run into the hold (`hold_busy`).

## [0.3.1] - 2026-10-06

- Versioning: `VERSION` file, `GET /version` and `GET /api/version` (version, git commit, server uptime, runtime, config, latest changelog entry, useful endpoints), `version` in `/api/meta` and `/api/status`, `python main.py --version`, and `chalkboard_version` + `git_commit` in every run's `manifest.json` and `run_stats.json`.
- Web UI: the sidebar footer shows the running version and commit, linking to `/version`.
- CI: pull requests must bump `VERSION` and add a CHANGELOG entry; each new version on main is tagged `v<VERSION>` automatically. `scripts/bump_version.py` does the bump.
- Library: free-text notes per video, editable on the video page (#57).
- Uploads: one shared file-type list for the UI and server, folder drops, auto-growing topic box (#55).

## [0.3.0] - 2026-10-03

- Self-hosted revival: local Manim rendering (Docker optional), Claude Opus 5.5 by default with per-agent overrides, a design system with six scene templates, word-level narration sync, Aria and Milo on ElevenLabs plus Kokoro and OpenAI, working layout checks, a new web UI built only on live data, `run_stats.json` run records, and CI on every push. See the [release notes](https://github.com/nicglazkov/Chalkboard/releases/tag/v0.3.0).

[0.9.4]: https://github.com/nicglazkov/Chalkboard/tree/v0.9.4
[0.9.3]: https://github.com/nicglazkov/Chalkboard/tree/v0.9.3
[0.9.2]: https://github.com/nicglazkov/Chalkboard/tree/v0.9.2
[0.9.1]: https://github.com/nicglazkov/Chalkboard/tree/v0.9.1
[0.9.0]: https://github.com/nicglazkov/Chalkboard/tree/v0.9.0
[0.8.0]: https://github.com/nicglazkov/Chalkboard/tree/v0.8.0
[0.6.0]: https://github.com/nicglazkov/Chalkboard/tree/v0.6.0
[0.5.1]: https://github.com/nicglazkov/Chalkboard/tree/v0.5.1
[0.5.0]: https://github.com/nicglazkov/Chalkboard/tree/v0.5.0
[0.4.0]: https://github.com/nicglazkov/Chalkboard/tree/v0.4.0
[0.3.1]: https://github.com/nicglazkov/Chalkboard/tree/v0.3.1
[0.3.0]: https://github.com/nicglazkov/Chalkboard/releases/tag/v0.3.0
