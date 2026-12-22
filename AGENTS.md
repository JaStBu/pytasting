# pytasting

Python library and CLI for documenting tasting sets (e.g. advent calendars): validates JSON data and generates a static, localized HTML site.

## Rules

- Tests only use data from `tests/` (`tmp_path`, `tests/fixtures/data`), never the real `data/`.
- The package contains code only. The data lives in separate data repositories.

## Agent profile

- Checks: `uv run pytest`; `uvx --from git+https://github.com/JaStBu/sast-hub@v1 sast-hub run` (add `--only ruff,ruff-format,mypy` without Docker on Intel Macs)
- Plans: `docs/plans/<slug>.md`
- Architecture: `docs/IMPLEMENTATION_PLAN.md` (living overview; update after each feature)
- Content language: English

## Docs

- [README.md](README.md): read for commands, data model, data repository setup and the legal notice.
- [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md): read before changing architecture, modules or the test strategy (written in German).
