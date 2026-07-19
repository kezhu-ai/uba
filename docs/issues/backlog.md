# UBA Issues Backlog

> UBA (Universal Browser Brain) starter issues, derived from `docs/deep-research-report.md` strategic table.
> Status legend: `[ ]` open · `[x]` done · Labels: `feat` / `docs` / `bug` / `good first issue` / `priority:p1-p3` / `eval`

## Summary Table

| # | Title | Labels | Difficulty | Hours | Status |
|---|---|---|---|---|---|
| 1 | Add Chrome profile snapshot provider for local-first sessions | `feat`, `priority:p1` | medium | 6h | [ ] open |
| 2 | Introduce page.json v0.1 observation schema | `feat`, `priority:p1` | medium | 4h | [x] done |
| 3 | Support annotated screenshots with @eN ref alignment | `feat`, `priority:p2` | medium | 4h | [ ] open |
| 4 | Add reflection pipeline with diff-based outcome verification | `feat`, `priority:p1` | medium | 6h | [x] done |
| 5 | Add episodic memory store backed by SQLite | `feat`, `priority:p1`, `good first issue` | easy | 3h | [x] done |
| 6 | Add semantic memory retrieval with LanceDB | `feat`, `priority:p1` | hard | 10h | [ ] open |
| 7 | Add approval policy engine for high-risk actions | `feat`, `priority:p1` | medium | 5h | [x] done |
| 8 | Add MCP server wrapper for `uba observe plan act recall` | `feat`, `priority:p1` | hard | 8h | [x] done |
| 9 | Write README section: why UBA is not another browser-use clone | `docs`, `priority:p1`, `good first issue` | easy | 2h | [x] done |
| 10 | Create public benchmark for page understanding and recovery | `eval`, `priority:p2` | hard | 12h | [ ] open |

---

## Issue #1 · Chrome profile snapshot provider

- **Title**: feat: add Chrome profile snapshot provider for local-first sessions
- **Labels**: `feat`, `priority:p1`
- **Difficulty**: medium
- **Estimated Hours**: 6h

### Description

Implement a Chrome profile snapshot provider so UBA can launch sessions from a **read-only snapshot** of the user's local Chrome profile instead of mutating the original profile. This is the foundation of "real browser identity" — UBA inherits cookies, localStorage, and IndexedDB state without ever writing back to the source profile. The provider must live behind the existing `BrowserPool` abstraction so the rest of UBA treats snapshot-launched and ephemeral sessions uniformly.

### Acceptance Criteria

- [ ] New module `uba/core/profile_snapshot.py` exporting `SnapshotProvider` class
- [ ] `SnapshotProvider.materialize(src_profile_dir, dest_dir)` creates a copy-on-write snapshot using filesystem reflink (Windows: `fsutil hardlink`, macOS: `cp -c`, Linux: `btrfs reflink`); falls back to recursive copy
- [ ] `BrowserPool.acquire(session_id, profile="snapshot:zhihu")` resolves the snapshot before launching Patchright Chromium
- [ ] Provider refuses to write to the source profile (read-only flag + filesystem ACL check on Windows)
- [ ] Unit tests cover: reflink path, copy fallback path, read-only enforcement, cleanup on session close
- [ ] Integration test: open a site with seeded cookies in snapshot, verify cookies are present and original profile is unchanged after close

### Files to Modify / Create

- **Create** `uba/core/profile_snapshot.py`
- **Create** `tests/core/test_profile_snapshot.py`
- **Modify** `uba/core/browser.py` (extend `BrowserPool` to accept profile spec)
- **Modify** `uba/core/config.py` (add `UBA_PROFILE_SNAPSHOT_DIR` setting)
- **Modify** `docs/architecture.md` (add diagram of snapshot lifecycle)

### References

- `docs/deep-research-report.md` § 3.1 "Local-first by default" (profile snapshot pattern)
- `docs/deep-research-report.md` § 5 "Real Browser Identity" (provider abstraction table)
- Patchright launch API for `user_data_dir`
- Chromium `--user-data-dir` semantics (read-only enforcement via `--disk-cache-dir` redirection)

---

## Issue #2 · page.json v0.1 observation schema

- **Title**: feat: introduce page.json v0.1 observation schema
- **Labels**: `feat`, `priority:p1`
- **Difficulty**: medium
- **Estimated Hours**: 4h

### Description

Replace the raw accessibility tree output of `browse_snapshot` with a structured `page.json` document. The schema covers `session_id`, `url`, `site`, `page_type`, `auth_state`, `user_goal`, `summary`, `entities[]`, `primary_actions[]`, `risk_flags[]`, `memory_hooks{}`, and `evidence{}`. This is UBA's keystone data structure — every layer downstream (Brain Engine, Planning, Reflection, Memory) consumes it.

### Acceptance Criteria

- [x] `uba/core/page.py` defines `PageObservation` Pydantic v2 model with all fields listed above
- [x] Pydantic schema validates with strict types (`extra="forbid"`, `Literal` enums for `page_type`)
- [x] `uba/tools/snapshot.py` rewritten to emit `PageObservation` JSON instead of raw a11y tree
- [x] `browse_snapshot` MCP tool returns serialized `page.json`
- [x] `docs/page-schema.md` documents every field with one example each
- [x] Round-trip test: snapshot → JSON → re-validate → all fields preserved

### Files to Modify / Create

- **Create** `uba/core/page.py`
- **Create** `docs/page-schema.md`
- **Modify** `uba/tools/snapshot.py`
- **Modify** `uba/server.py` (update tool return type hint)

### References

- `docs/deep-research-report.md` § 2 "page.json — the unified observation object"
- `docs/deep-research-report.md` § 4 "Brain Engine inputs"
- `README.md` "page.json Schema" section

---

## Issue #3 · Annotated screenshots with @eN ref alignment

- **Title**: feat: support annotated screenshots with @eN ref alignment
- **Labels**: `feat`, `priority:p2`
- **Difficulty**: medium
- **Estimated Hours**: 4h

### Description

Generate screenshots where each interactive element is overlaid with its `@eN` ref label and a colored bounding box. The screenshot must align pixel-perfect with the ref IDs returned by `browse_snapshot`, so an LLM can ground a click decision on either the structured `page.json` ref list or the annotated image. This is the second pillar of perception (a11y tree + visual).

### Acceptance Criteria

- [ ] `uba/tools/screenshot.py` gains `screenshot_annotated(session_id, refs)` method
- [ ] Bounding boxes drawn from `element.bounding_box` API, with color-coded roles (`button=blue`, `input=green`, `link=orange`, `risk=red`)
- [ ] Ref labels rendered using PIL with system-monospace font; font fallback chain covers Windows / macOS / Linux
- [ ] MCP tool `browse_screenshot` accepts `annotated: bool = True` flag
- [ ] Coordinate alignment test: for 10 randomly clicked elements, the click at `@eN` lands inside the annotated box (±2px tolerance)
- [ ] Docs: add example screenshot to `docs/perception.md`

### Files to Modify / Create

- **Create** `uba/perception/annotate.py`
- **Modify** `uba/tools/screenshot.py`
- **Modify** `uba/server.py` (extend `browse_screenshot` signature)
- **Create** `docs/perception.md`
- **Create** `tests/perception/test_annotate.py`

### References

- `docs/deep-research-report.md` § 2.3 "Annotated screenshot alignment"
- `docs/deep-research-report.md` § 4.2 "Visual grounding for multimodal models"
- `README.md` "Perception" layer description

---

## Issue #4 · Reflection pipeline with diff-based outcome verification

- **Title**: feat: add reflection pipeline with diff-based outcome verification
- **Labels**: `feat`, `priority:p1`
- **Difficulty**: medium
- **Estimated Hours**: 6h

### Description

After every `act`, run a reflection step that diffs `before.page.json` against `after.page.json`, classifies the outcome (success / failure / partial / side-effect), attributes failure causes (selector miss / auth expired / captcha / network / unknown), and decides a retry strategy. The reflection result is persisted to episodic memory so future sessions can recall "this kind of click usually fails on this site."

### Acceptance Criteria

- [x] `uba/core/reflection.py` implements `reflect(before, action, after) -> Reflection`
- [x] `Reflection` Pydantic model: `outcome` (Literal), `failure_cause?`, `diff_summary`, `retry_strategy?`, `confidence`
- [x] Page diff implemented at entity level (added / removed / changed) using `PageObservation.entities[]`
- [x] Failure cause classifier covers at least: `selector_miss`, `auth_expired`, `captcha`, `network`, `rate_limit`, `unknown`
- [x] `uba_reflect` MCP tool wired into `uba/server.py`
- [x] Reflection records persisted via `uba/memory/episode.py`
- [x] Unit tests cover 6 failure cause scenarios with golden outputs

### Files to Modify / Create

- **Create** `uba/core/reflection.py`
- **Modify** `uba/memory/episode.py` (add `record_reflection()`)
- **Modify** `uba/server.py`
- **Create** `tests/core/test_reflection.py`

### References

- `docs/deep-research-report.md` § 4 "Reflection Engine — diff-based outcome verification"
- `docs/deep-research-report.md` § 6 "Failure cause taxonomy"
- `README.md` "Reflection" layer description

---

## Issue #5 · Episodic memory store backed by SQLite

- **Title**: feat: add episodic memory store backed by SQLite
- **Labels**: `feat`, `priority:p1`, `good first issue`
- **Difficulty**: easy
- **Estimated Hours**: 3h

### Description

Implement the **episodic memory** layer using SQLite (local-first, zero-config). Each episode records `(session_id, ts, action, before_url, after_url, outcome, reflection_id?)`. This is the simplest memory tier and an excellent onboarding issue — it touches the schema, the DAO, and the recall helpers without requiring embeddings or LanceDB.

### Acceptance Criteria

- [x] `uba/memory/store.py` defines `Episode` Pydantic model and SQLite schema migration
- [x] `record_episode(episode)` and `recall_episodes(site, limit)` DAO functions implemented with parameterized queries (no string concat)
- [x] Default location `~/.uba/memory.db` (overridable via `UBA_MEMORY_DB` env)
- [x] `uba/memory/recall.py` exposes `recall_site(site) -> list[Episode]` and `format_for_prompt(episodes) -> str`
- [x] Thread-safe connection (single writer lock via `sqlite3` `check_same_thread=False` + per-call lock)
- [x] Unit tests for: insert, recall by site, recall by session, prompt formatting
- [x] Schema migration script idempotent and versioned

### Files to Modify / Create

- **Create** `uba/memory/store.py`
- **Create** `uba/memory/episode.py`
- **Create** `uba/memory/recall.py`
- **Create** `tests/memory/test_store.py`
- **Create** `tests/memory/test_recall.py`

### References

- `docs/deep-research-report.md` § 5.1 "Episodic memory schema"
- `README.md` "Memory Schema" section (SQLite tables list)
- Mem0 paper for episode record shape

---

## Issue #6 · Semantic memory retrieval with LanceDB

- **Title**: feat: add semantic memory retrieval with LanceDB
- **Labels**: `feat`, `priority:p1`
- **Difficulty**: hard
- **Estimated Hours**: 10h

### Description

Layer **semantic memory** on top of episodic memory using LanceDB for vector storage. Embeddings come from a configurable backend (default: `litellm.embedding()` against OpenAI / Voyage / local sentence-transformers). Queries return the top-K episodes by cosine similarity over `(site, page_type, summary, risk_flags)` joint embedding. This is the hardest single issue because it spans embedding model selection, LanceDB schema design, hybrid scoring with the SQLite filter, and graceful degradation when no embedding backend is configured.

### Acceptance Criteria

- [ ] `uba/memory/semantic.py` implements `SemanticIndex` class with `add(episode)`, `query(text, k=5, site_filter?)`, `delete(session_id)`
- [ ] LanceDB table `uba_episodes` with schema: `id`, `site`, `page_type`, `summary`, `risk_flags`, `embedding vector(1024)`
- [ ] Embedding backend pluggable via `uba.core.config.UBA_EMBEDDING_MODEL` (litellm-compatible)
- [ ] Graceful no-op when `UBA_EMBEDDING_MODEL` is unset (returns SQLite-only results with a warning log)
- [ ] Hybrid recall: `recall_site` returns merged results from SQLite (exact match) + LanceDB (semantic) deduplicated by `episode_id`
- [ ] Latency target: p95 query < 200ms on a 10k-episode index
- [ ] Unit tests with mocked embedding model cover: add, query, hybrid merge, fallback path
- [ ] Integration test against a small real corpus (50 episodes) verifies recall precision > 0.7

### Files to Modify / Create

- **Create** `uba/memory/semantic.py`
- **Create** `tests/memory/test_semantic.py`
- **Modify** `uba/memory/recall.py` (add hybrid merge)
- **Modify** `uba/core/config.py` (add embedding settings)
- **Modify** `pyproject.toml` (add `lancedb` and `pyarrow` dependencies)
- **Modify** `docs/memory.md`

### References

- `docs/deep-research-report.md` § 5.2 "Semantic memory tier"
- `docs/deep-research-report.md` § 7.1 "Embedding strategy and cost"
- `README.md` "v0.2" roadmap entry
- LanceDB Python SDK docs (columnar vector store)

---

## Issue #7 · Approval policy engine

- **Title**: feat: add approval policy engine for high-risk actions
- **Labels**: `feat`, `priority:p1`
- **Difficulty**: medium
- **Estimated Hours**: 5h

### Description

Implement an **approval policy engine** that gates high-risk actions (`submit_form`, `payment`, `delete_account`, `send_message`, `login_submit`) behind explicit user confirmation. Policy is expressed declaratively (YAML or Python dict), supports per-site overrides, and defaults to "deny unless allowlisted." This is the safety backbone for UBA — without it, UBA cannot claim "AI agent safety" as a differentiator.

### Acceptance Criteria

- [x] `uba/core/policy.py` defines `Policy`, `Rule`, `Action` Pydantic models
- [x] Default policy file `uba/core/policies/default.yaml` deny-by-default for high-risk action types
- [x] `uba/core/policy.py::evaluate(action, context) -> Decision` returns `allow` / `deny` / `require_approval`
- [x] MCP tool `uba_approve(action_id, approve: bool)` lets the user respond to pending approvals
- [x] Per-site override file `~/.uba/policies/<site>.yaml` (optional, loaded lazily)
- [x] Audit log: every approval decision written to `~/.uba/audit.log` (JSON-lines)
- [x] Unit tests cover: default-deny, allowlist override, approval flow end-to-end, audit log shape

### Files to Modify / Create

- **Create** `uba/core/policy.py`
- **Create** `uba/core/policies/default.yaml`
- **Create** `tests/core/test_policy.py`
- **Modify** `uba/server.py` (add `uba_approve` tool)
- **Modify** `docs/safety.md`

### References

- `docs/deep-research-report.md` § 8 "Safety & Approval Policy"
- `docs/deep-research-report.md` § 8.2 "Risk taxonomy"
- OpenAI Operator "takeover mode" pattern
- Anthropic Computer Use sandbox patterns

---

## Issue #8 · MCP server wrapper for observe / plan / act / recall

- **Title**: feat: add MCP server wrapper for uba observe plan act recall
- **Labels**: `feat`, `priority:p1`
- **Difficulty**: hard
- **Estimated Hours**: 8h

### Description

Expose the five high-level orchestration verbs (`observe`, `plan`, `act`, `reflect`, `recall`) as MCP tools so any MCP-compatible client (Claude Code, Cursor, Continue) can drive UBA through the closed loop. The wrapper must compose the lower-level `browse_*` tools plus the policy engine plus the memory layer into single-call primitives that an LLM can invoke without knowing about refs, providers, or storage.

### Acceptance Criteria

- [x] `uba/orchestrator.py` implements `observe()`, `plan()`, `act()`, `reflect()`, `recall()` async functions
- [x] Each orchestrator function returns a Pydantic model with both result and trace
- [x] `uba/server.py` registers all 5 verbs as MCP tools with strict input schemas
- [x] `uba_run(goal: str, url?: str)` high-level tool chains all 5 verbs end-to-end
- [x] Tool descriptions reference the canonical `docs/page-schema.md` and `docs/safety.md`
- [x] End-to-end test: start `uba-server`, connect a mock MCP client, drive `uba_run("get top 5 zhihu hotlist")`, assert page.json returned and memory written
- [x] Structured logging (structlog JSON) at each verb boundary with `session_id`, `latency_ms`, `tokens_used`

### Files to Modify / Create

- **Create** `uba/orchestrator.py`
- **Modify** `uba/server.py`
- **Create** `tests/integration/test_orchestrator_mcp.py`
- **Modify** `docs/mcp-tools.md`

### References

- `docs/deep-research-report.md` § 6 "6 actions core interface"
- `README.md` "CLI and MCP" section
- Anthropic MCP spec (FastMCP `Tool` decorator)

---

## Issue #9 · README section: why UBA is not another browser-use clone

- **Title**: docs: write README section explaining why UBA is not another browser-use clone
- **Labels**: `docs`, `priority:p1`, `good first issue`
- **Difficulty**: easy
- **Estimated Hours**: 2h

### Description

Draft the "Why UBA" and "What UBA Is Not" sections of `README.md`. This is the single most-read piece of copy in the repo — it determines whether a Hacker News visitor scrolls past or stars the repo. The section must crisply enumerate the 6-layer architecture, the 3 differentiators (page.json, Memory OS, Reflection), and explicitly reject the "browser-use fork" framing. Existing draft in `README.md` is a good starting skeleton but needs sharpening.

### Acceptance Criteria

- [x] "Why UBA" section (3-5 paragraphs) explaining the gap UBA fills versus browser-use / agent-browser / BrowserMCP / CloakBrowser / Operator
- [x] "What UBA Is" / "What UBA Is Not" two-column comparison
- [x] ASCII diagram of the 6-layer architecture inline (already present, refine only if unclear)
- [x] All claims cite `docs/deep-research-report.md` sections or external URLs
- [x] First-time reader comprehension test: hand the README to a developer unfamiliar with UBA and verify they can answer (a) what UBA is, (b) what UBA is not, (c) the 3 differentiators
- [x] Spell-check, link-check, and consistent terminology (always "Brain Brain" not "browser brain", always "page.json" not "Page JSON")

### Files to Modify / Create

- **Modify** `README.md`

### References

- `docs/deep-research-report.md` § 1 "Strategic positioning"
- `docs/deep-research-report.md` § 10 "Differentiation matrix"
- `CLAUDE.md` "关键差异化" section

---

## Issue #10 · Public benchmark for page understanding and recovery

- **Title**: eval: create public benchmark for page understanding and recovery
- **Labels**: `eval`, `priority:p2`
- **Difficulty**: hard
- **Estimated Hours**: 12h

### Description

Build a public, reproducible benchmark (`uba-bench v0.1`) of 20-50 tasks across 5 categories: (1) page understanding (extract entities from given URL), (2) action grounding (click the right @eN), (3) multi-step navigation (login → navigate → extract), (4) failure recovery (intentionally broken selector, agent must recover), (5) memory recall (second-visit task, agent should leverage prior episodes). Each task ships with a docker-compose stack for reproducibility and a JSON schema for scoring.

### Acceptance Criteria

- [ ] `bench/` directory with 20-50 task definitions under `bench/tasks/<category>/<id>.yaml`
- [ ] Task schema: `id`, `category`, `url`, `goal`, `setup_steps`, `assertions[]`, `scoring`
- [ ] `bench/runner.py` executes UBA against each task, records structured trace
- [ ] `bench/scorer.py` produces: `action_success_rate`, `token_cost_per_task`, `memory_recall_precision/recall`, `recovery_rate_from_failure`
- [ ] `bench/docker-compose.yaml` spins up deterministic test sites (local static HTML fixtures + `nginx`)
- [ ] Results CSV/JSON published under `bench/results/<date>/`
- [ ] `bench/README.md` explains how to run, how to add a task, and how to interpret scores
- [ ] CI hook (optional): `bench/smoke.py` runs 3 representative tasks on every PR

### Files to Modify / Create

- **Create** `bench/runner.py`
- **Create** `bench/scorer.py`
- **Create** `bench/docker-compose.yaml`
- **Create** `bench/tasks/` (5 categories x 4-10 tasks)
- **Create** `bench/fixtures/` (static HTML for reproducible sites)
- **Create** `bench/README.md`
- **Create** `bench/smoke.py`
- **Modify** `pyproject.toml` (add `bench` optional-dependency group)

### References

- `docs/deep-research-report.md` § 11 "Benchmark v0.1"
- `README.md` "Benchmarks and Evals" section
- WE-Bench / WebArena / Mind2Web task format inspiration
- VisualWebArena scoring methodology

---

## How to Use This Backlog

1. Pick any `[ ] open` issue, comment "I'd like to take this", then open a PR.
2. New contributors: start with **#5** or **#9** (`good first issue`).
3. Hard issues (#6, #8, #10) require familiarity with the existing `uba/core/`, `uba/memory/`, `uba/server.py` modules.
4. Every issue lists acceptance criteria as a checklist — copy it into the PR description and tick boxes as you go.
5. All issues inherit UBA's coding conventions from `CLAUDE.md` (Pydantic v2, async, structlog JSON, Apache-2.0 license headers).