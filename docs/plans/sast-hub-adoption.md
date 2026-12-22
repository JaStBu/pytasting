# Switch from local ruff to sast-hub (semgrep, ruff, mypy)

Status: ready

## Goal and scope

- Replace the local ruff steps and dependency with the central [sast-hub](https://github.com/JaStBu/sast-hub) (private, `JaStBu/sast-hub`): checks `ruff`, `ruff-format`, `mypy`, `semgrep`, all with the **hub default presets** (`mode: default`).
- Call the reusable workflow as job `sast` **inside `ci.yml`**. That way the existing `workflow_dispatch` start from `release.yml` also delivers the sast checks to the release pull request.
- Pin the reusable workflow by commit SHA with a version comment, as `secops-hub` does: `1e0dec3ded6f323dd4a50d0fe404539e9d00595a # v1.1.1` (`v1` currently points to the same commit).
- Bring the code base to green under the presets:
  - reformat to the preset line length of 120,
  - fix the ruff findings (I001, RUF001/RUF002),
  - fix the 6 mypy findings in `src`.
- Remove `ruff` from the dev group and `[tool.ruff]` from `pyproject.toml`.
- Out of scope:
  - mypy on `tests/` (11 known findings stay unchecked),
  - the `strict` mypy preset,
  - the optional `sast-fix` workflow, pre-commit hooks and editor settings,
  - changes to `secops.yml`/`secops.json`,
  - GitHub settings (secret, required checks); these are listed as manual steps.

## Acceptance criteria

1. `sast.json` exists at the repo root with `paths: ["src", "tests"]` and the checks `ruff: {}`, `ruff-format: {}`, `semgrep: {}` and `mypy: {"paths": ["src"], "setup": "uv sync --locked"}`. It sets no `mode`, `overrides` or `config`.
2. `uvx --from git+https://github.com/JaStBu/sast-hub@v1 sast-hub run --only ruff,ruff-format,mypy` exits with code 0.
3. `uv run pytest` is green (currently 153 tests). User-visible output is unchanged; in particular `stats.MISSING_REGION` is still U+2013 (EN DASH).
4. `ci.yml`:
   - It has no ruff steps.
   - It has a job `sast` that calls `JaStBu/sast-hub/.github/workflows/sast.yml@1e0dec3ded6f323dd4a50d0fe404539e9d00595a # v1.1.1` with `secrets: inherit` and job permissions `contents: read`, `pull-requests: write`.
   - `code-test` is otherwise unchanged.
5. `pyproject.toml` has no `ruff` in `[dependency-groups].dev` and no `[tool.ruff*]` tables. `uv.lock` matches it (`uv lock --check` passes).
6. `.gitignore` contains `.sast-hub/`.
7. In CI (PR run), `sast / plan`, `sast / ruff`, `sast / ruff-format`, `sast / mypy`, `sast / semgrep` and `sast / report` are green, and `code-test` is green.
8. README, AGENTS.md (Agent profile `Checks`), `docs/IMPLEMENTATION_PLAN.md` and the header comments of `ci.yml`/`release.yml` describe the new setup. None of them mentions local ruff commands any more.

## Relevant files

- Change:
  - `.github/workflows/ci.yml`: remove the steps `Lint` and `Check formatting`; add job `sast`; update the header comment.
  - `.github/workflows/release.yml`: header comment only. Required checks are now `code-test` and `sast / report`; the logic stays unchanged.
  - `pyproject.toml` and `uv.lock` (through `uv remove --dev ruff`).
  - `.gitignore`.
  - `src/pytasting/stats.py`, `src/pytasting/i18n.py`, `src/pytasting/cli.py`, `src/pytasting/schemas.py`: mypy and RUF fixes.
  - `tests/test_stats.py`: RUF001.
  - The 13 files reformatted by `ruff format`: `catalog.py`, `cli.py`, `i18n.py`, `repository/json_repository.py`, `site/builder.py`, `stats.py` and `validation.py` in `src/pytasting/`, plus `test_builder.py`, `test_groups.py`, `test_i18n.py`, `test_languages.py`, `test_models.py` and `test_stats.py` in `tests/`.
  - I001 import sorting in `tests/test_builder.py`, `tests/test_groups.py` and `tests/test_json_repository.py`.
  - `README.md`, `AGENTS.md`, `docs/IMPLEMENTATION_PLAN.md`.
- Create: `sast.json`.
- Do not touch:
  - `secops.yml`, `secops.json` and `renovate.json`,
  - the release logic in `release.yml`,
  - the coverage steps in `ci.yml`,
  - `tests/fixtures/`, templates and locales,
  - anything under `.sast-hub/` (generated, ignored).

## Implementation phases

Work on branch `chore/sast-hub` (create it from `main`). Local tool runs use `SAST="uvx --from git+https://github.com/JaStBu/sast-hub@v1 sast-hub"`; installing over HTTPS works on this machine. **semgrep cannot run locally** here (Intel Mac, no Docker), so always pass `--only ruff,ruff-format,mypy` locally.

### Phase 1 – Configuration

- Create `sast.json` as described in criterion 1, formatted like `secops-hub/sast.json` (2-space indentation).
- Add `.sast-hub/` to `.gitignore`, in the `# pytasting` block at the end.
- Checks: `$SAST run --only ruff,ruff-format,mypy` runs. Findings are expected: 9 ruff findings, 13 ruff-format findings and 6 mypy findings. Exit code 1 is fine at this point; exit code 2 (configuration error) is not.

### Phase 2 – Autofix and formatting

- Run `$SAST run --fix --only ruff,ruff-format`. It applies I001 and the 120-character formatting; no other fixers run.
- Checks: `uv run pytest` is green. Only the RUF001/RUF002 findings are left.

### Phase 3 – Manual fixes (verified in a trial run)

- `stats.py`:
  - `MISSING_REGION = "\u2013"` (escape sequence instead of the literal; same value) with a short comment `# EN DASH`.
  - In the docstring around the former line 144, replace `<country name>, –` with `<country name>, MISSING_REGION`.
- `tests/test_stats.py`: replace the 4 literals `"…, –"` with f-strings that use `stats.MISSING_REGION`, e.g. `f"Italien, {stats.MISSING_REGION}"`.
- `i18n.py`:
  - `Translator._load`: assign the result to `strings: dict[str, str] = json.loads(...)`, then return it.
  - `country_name`: annotate `name: str = subdivision.name`, and return `Locale.parse(lang).territories.get(code, code)` through `territory: str = ...`.
- `cli.py` `main`: `exit_code: int = args.func(args)`, then `return exit_code`.
- `schemas.py` `generate_schemas`: `document_type: Any = model | list[model]  # type: ignore[valid-type]`, then `TypeAdapter(document_type)`. Import `Any` from `typing`. A runtime type built from a loop variable is not expressible for mypy, so the targeted ignore with an error code is intended; the preset enforces `ignore-without-code` and `warn_unused_ignores`.
- No new tests: behaviour does not change. The existing tests in `tests/test_stats.py`, `tests/test_i18n.py`, `tests/test_cli.py` and `tests/test_schemas.py` cover these paths.
- Checks: `$SAST run --only ruff,ruff-format,mypy` exits 0, and `uv run pytest` is green.

### Phase 4 – Remove local ruff

- `uv remove --dev ruff` updates `pyproject.toml` and `uv.lock`.
- Delete `[tool.ruff]` and `[tool.ruff.lint]` from `pyproject.toml`.
- Checks: `uv lock --check`, `uv sync --locked`, `uv run pytest`, and `$SAST run --only ruff,ruff-format,mypy` (still 0).

### Phase 5 – CI

- `ci.yml`:
  - Delete the steps `Lint` and `Check formatting`.
  - Add a job `sast` (next to `code-test`): `permissions: {contents: read, pull-requests: write}`, `uses: JaStBu/sast-hub/.github/workflows/sast.yml@1e0dec3ded6f323dd4a50d0fe404539e9d00595a # v1.1.1` and `secrets: inherit`, with a comment that the secret provides `SAST_HUB_TOKEN`. Pass no `with:` inputs; the defaults are `sast.json` and sticky comment on.
  - In the header comment, add that the run also attaches the `sast / *` checks (required: `sast / report`).
- `release.yml`: in the header comment, mention the required checks `code-test` and `sast / report` (introduction line and step 2).
- Checks: `actionlint` if available (`docker`/binary missing → skip and say so). Optionally check the YAML syntax with `uv run python -c "import yaml…"`, but only if PyYAML is available; do not add it as a dependency.

### Phase 6 – Documentation

- Update the docs as described under *Documentation impact*.
- Checks: `grep -rn "ruff check\|ruff format" README.md AGENTS.md docs/IMPLEMENTATION_PLAN.md .github` shows no local ruff calls. Mentions of `sast-hub`/`ruff-format` as check names are allowed.

## Verification

1. `uv lock --check && uv sync --locked`: succeeds.
2. `uv run pytest`: all tests green.
3. `uvx --from git+https://github.com/JaStBu/sast-hub@v1 sast-hub run --only ruff,ruff-format,mypy`: `Result: ✅ PASSED`, exit code 0.
4. `git diff main --stat`: only the files listed under *Relevant files*, plus `sast.json` and this plan.
5. *manual*: in *Settings → Secrets and variables → Actions*, the repository secret `SAST_HUB_TOKEN` exists (fine-grained PAT, only `JaStBu/sast-hub`, *Contents: Read-only*). Also check that sast-hub allows access from repositories owned by JaStBu.
6. *manual*: push the branch and open a PR. All `sast / *` jobs and `code-test` are green, and a sticky comment with the sast result appears.
   - If `sast / semgrep` reports findings, fix real issues in code.
   - Suppress false positives only individually with `# nosemgrep: <rule-id>` and a reason, or in `sast.json` with `"semgrep": {"exclude_rules": [...]}`. Document each suppression in the PR.
7. *manual*: after the merge, add `sast / report` as a required status check for `main`, next to `code-test`.

## Assumptions, risks, open points

- Decisions (user):
  - job inside `ci.yml` instead of a separate `sast.yml`,
  - hub default ruff preset (line length 100 → 120, more rules),
  - mypy only on `src`,
  - remove the local ruff dependency,
  - SHA pin.
- semgrep findings are unknown because the check could not run locally. Verification step 6 covers them; if they need major code changes, stop and report.
- The reformatting to 120 touches 13 files. It is purely cosmetic, but it makes `git blame` noisy. Optionally, list the formatting commit in a `.git-blame-ignore-revs` file afterwards; that is not part of this plan.
- Parity: docs and the profile use `@v1` locally, while CI pins the SHA of v1.1.1. After a new hub release, the two can differ until Renovate updates the SHA. Renovate needs access to the private hub for that, as in secops-hub.
- `ci.yml` without its own `concurrency`: unchanged; the sast job runs in parallel with `code-test`.
- The RUF001 fix keeps U+2013 as the runtime value. Replacing it with a hyphen would change the rendered page and is deliberately not done.
- Fork PRs get no `SAST_HUB_TOKEN`, so the sast job fails there. This is accepted; the repo uses same-repo PRs.

## Documentation impact

- `README.md`:
  - Commands block: replace `uv run ruff check && uv run ruff format --check` with `uvx --from git+https://github.com/JaStBu/sast-hub@v1 sast-hub run` (check) and `… sast-hub run --fix` (ruff fixes and formatting).
  - Add a short note: this needs HTTPS git access to the private `JaStBu/sast-hub`, and semgrep needs Docker/Podman/Colima on Intel Macs (otherwise use `--only ruff,ruff-format,mypy`, and semgrep runs in CI only). The effective configs are in `.sast-hub/`.
  - Section *Development workflow and releases*:
    - `ci.yml` runs tests with coverage (`code-test`) plus the job `sast`. That job calls the reusable sast-hub workflow (ruff, ruff-format, mypy, semgrep; config in `sast.json`).
    - Required checks are `code-test` and `sast / report`.
    - One-time setup: add the secret `SAST_HUB_TOKEN`.
    - Adjust the release step texts (lines about the required check).
- `AGENTS.md`, Agent profile `Checks`: `uv run pytest`; `uvx --from git+https://github.com/JaStBu/sast-hub@v1 sast-hub run` (add `--only ruff,ruff-format,mypy` without Docker on Intel Macs).
- `docs/IMPLEMENTATION_PLAN.md` (German):
  - Phase 1: dev dependencies are `pytest`, `pytest-cov`; ruff/mypy/semgrep come from sast-hub through `sast.json`; `pyproject.toml` only configures pytest.
  - Item 20 (`ci.yml`): replace steps 4–5 with "Job `sast`: reusable sast-hub workflow (ruff, ruff-format, mypy auf `src`, semgrep)".
  - *Relevant files*: `pyproject.toml` without ruff; add `sast.json`.
  - *Verification* 1: replace `uv run ruff check` with the sast-hub call.
  - *Decisions*, tooling: "uv, `pyproject.toml`, pytest, sast-hub (ruff, mypy, semgrep), Python 3.12 oder neuer".
- `ci.yml`/`release.yml` header comments as described in phase 5.
