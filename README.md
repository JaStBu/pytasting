# pytasting

Python library and CLI for documenting tasting sets (e.g. advent calendars): which bottle number contains which spirit, and statistics over all sets. It validates JSON data and generates a static, localized HTML site that can be published with GitHub Pages. The data model is prepared for a later dynamic web app with MongoDB.

The package contains only code. The data lives in a separate data repository (a folder `data/` with JSON files), for example [JaStBu/TastingSets](https://github.com/JaStBu/TastingSets). Anyone can set up their own data repository, see [Using pytasting in a data repository](#using-pytasting-in-a-data-repository).

The full design is described in [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md).

## Quick start (development)

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv sync                       # install dependencies
uv run pytest                 # run the tests
uv run pytest --cov=pytasting --cov-report=term-missing  # tests with coverage
uvx --from git+https://github.com/JaStBu/sast-hub@v1 sast-hub run        # lint, format, types, security
uvx --from git+https://github.com/JaStBu/sast-hub@v1 sast-hub run --fix  # ruff fixes and formatting
uv run pytasting validate --data tests/fixtures/data     # try the CLI on the test data
```

The tests only use data from `tests/` (`tmp_path`, `tests/fixtures/data`).

The checks come from the central [sast-hub](https://github.com/JaStBu/sast-hub) (private, `JaStBu/sast-hub`): ruff, ruff-format, mypy and semgrep, configured in `sast.json`. Running it locally needs HTTPS git access to the private repository. semgrep needs Docker, Podman or Colima; on Intel Macs it cannot run locally, so use `--only ruff,ruff-format,mypy` there (semgrep then runs in CI only). The effective tool configs are written to `.sast-hub/` (ignored by git).

## Commands

All commands expect a data directory (default `data/` in the current directory).

| Command | Purpose |
| --- | --- |
| `pytasting validate [--data DIR] [--strict]` | Validates all data files. Exit code 1 on errors (with `--strict` also on warnings). Inside GitHub Actions, findings are also printed as annotations. |
| `pytasting build [--data DIR] [--out DIR] [--base-url /my-repo/] [--languages LANG ...] [--require-imprint]` | Validates and generates the static site. By default, builds every language with a JSON file in `src/pytasting/locales/`; `--languages` selects a subset. Aborts on errors. The legal notice is read from environment variables, see [Legal notice](#legal-notice-impressum); `--require-imprint` aborts if they are missing. |
| `pytasting schema [--out DIR]` | Writes the JSON schemas to `schemas/` (editor support only, see [Editor support](#editor-support)). |

## Data model

Each folder under `data/` is one collection (= later one MongoDB collection). Inside a folder, all `*.json` files are loaded in alphabetical order, so a collection may be split over many files (`a-m.json`, `n-z.json`, ...). A file contains one object or a list of objects. Every document has an `_id` that is a lowercase slug (`ardbeg`, `ardbeg-10`).

| Folder | Document | Fields |
| --- | --- | --- |
| `data/categories/` | kind of spirit | `_id`, `names` (language → name, default language required) |
| `data/distilleries/` | distillery | `_id`, `name`, `display_name`?, `country` (ISO 3166-1 alpha-2 such as `DE`, or ISO 3166-2 such as `GB-SCT`), `region`? (free text for non-ISO regions such as `Islay` or `Speyside`, not translated, used for the region statistics, compared case-insensitively) |
| `data/spirits/` | spirit | `_id`, `name`, `display_name`?, `category_id`, `abv` (0–100), `distillery_id`?, `distillery_name`?, `url`? |
| `data/tasting_sets/` | tasting set | `_id`, `names` (language → name, default language required), `year`?, and **either** `members` **or** `groups` |

A *set member* is embedded in its tasting set: `member_id` (string), `spirit_id`.

- `member_id` is unique inside a set (also across groups). Across sets, a member is identified by its fully qualified name `<set_id>/<member_id>`, e.g. `advent-2026/24`.
- **Names:** distillery and spirit names are proper nouns and are not translated (`name`, optional `display_name`). Tasting set names and group names/descriptions are localized (`names`, `description`), because they are descriptive text.
- **Groups (optional):** a set can be divided into display-only sub-groups, e.g. 4 groups of 3 bottles. Instead of `members`, the set then has `groups`, each with `group_id`, `names` (language → name, default language required), `description`? (same format) and its own `members`. So either all bottles of a set are in a group or none. Groups are shown on the set page (header row per group plus a sentence like "2 groups of 3 bottles each") and as a count on the overview page. They have no influence on statistics. Order is preserved: groups as defined, members as in the file.

```json
{
  "_id": "advent-2026",
  "names": { "de": "Adventskalender 2026", "en": "Advent Calendar 2026" },
  "groups": [
    {
      "group_id": "wine-finish",
      "names": { "de": "Weinfinish", "en": "Wine finish" },
      "description": { "de": "Gereift in Weinfässern" },
      "members": [
        { "member_id": "1", "spirit_id": "ardbeg-10" },
        { "member_id": "2", "spirit_id": "ardbeg-uigeadail" }
      ]
    }
  ]
}
```
- A spirit needs `distillery_id` **or** `distillery_name`. If the distillery has no entry in `data/distilleries/`, only give `distillery_name`; this is allowed but produces the warning `MISSING_DISTILLERY_ENTRY`. A `distillery_id` that does not exist is an error (probably a typo).
- Unknown fields are rejected, so typos in field names are found.

### Languages

The default language is defined once in `src/pytasting/languages.py` (currently `de`). It is required in every localized field (`names`, `description`), it is the fallback for localized content and UI strings, it must always be built, and `/index.html` redirects to it. To use another default language (e.g. Spanish), change `DEFAULT_LANGUAGE`, add `src/pytasting/locales/es.json` with the same keys as the other locale files, and add the language to all localized fields in `data/` (`uv run pytasting validate` lists every affected document).

### Validation

| Severity | Code | Meaning |
| --- | --- | --- |
| error | `INVALID_JSON` | file is not valid JSON |
| error | `SCHEMA` | a document violates the data model |
| error | `DUPLICATE_ID` | `_id` used twice in a collection (also across files) |
| error | `DUPLICATE_MEMBER_ID` | `member_id` used twice in one set (also across groups) |
| error | `DUPLICATE_GROUP_ID` | `group_id` used twice in one set |
| error | `UNKNOWN_CATEGORY` / `UNKNOWN_DISTILLERY` / `UNKNOWN_SPIRIT` | reference to a non-existing document |
| warning | `MISSING_DISTILLERY_ENTRY` | spirit names a distillery that has no entry |
| warning | `DISTILLERY_NAME_MATCHES_ENTRY` | `distillery_name` equals an existing distillery; use `distillery_id` |
| warning | `UNUSED_SPIRIT` | spirit is not part of any set |

## Using pytasting in a data repository

A data repository contains the `data/` folder and a minimal `pyproject.toml` that pins a released version of pytasting. The lock file pins pytasting and all its dependencies:

```toml
[project]
name = "my-tasting-data"
version = "0"
requires-python = ">=3.12"
dependencies = ["pytasting"]

[tool.uv]
package = false

[tool.uv.sources]
pytasting = { git = "https://github.com/JaStBu/pytasting", tag = "v1.0.0" }
```

```sh
uv sync                       # install the pinned version
uv run pytasting validate     # check the data in data/
uv run pytasting build        # generate the site into dist/
python -m http.server -d dist # local preview, see http://localhost:8000/de/
```

To update, change the `tag` and run `uv lock`. [Renovate](https://docs.renovatebot.com/) can do this automatically.

### Editor support

VS Code can validate and auto-complete the data files while you type. The schemas are generated from the Pydantic models, so they always match the installed version and are not stored in this repository. In the data repository, generate them once (and again after updating pytasting) and add the mapping; `schemas/` should be ignored by git:

```sh
uv run pytasting schema
```

```json
{
  "json.schemas": [
    { "fileMatch": ["/data/categories/*.json"], "url": "./schemas/categories.schema.json" },
    { "fileMatch": ["/data/distilleries/*.json"], "url": "./schemas/distilleries.schema.json" },
    { "fileMatch": ["/data/spirits/*.json"], "url": "./schemas/spirits.schema.json" },
    { "fileMatch": ["/data/tasting_sets/*.json"], "url": "./schemas/tasting_sets.schema.json" }
  ]
}
```

(`.vscode/settings.json` of the data repository.) The schemas are only a convenience: `pytasting validate` is the actual check, because it also finds problems that JSON schemas cannot express (references between files, duplicate ids, country codes, ...).

## Legal notice (Impressum)

Every page links to a localized legal notice (`/<lang>/imprint/`) in the footer. The provider data is not part of the code or the data; `pytasting build` reads it from environment variables:

| Variable | Required | Content |
| --- | --- | --- |
| `PYTASTING_IMPRINT_NAME` | yes | Name of the responsible person |
| `PYTASTING_IMPRINT_ADDRESS` | yes | Postal address; line breaks as real line breaks or the literal `\n` |
| `PYTASTING_IMPRINT_EMAIL` | yes | Contact email address |
| `PYTASTING_IMPRINT_PHONE` | no | Phone number |

- **Publishing with `--require-imprint`:** the build aborts if a required variable is missing, so a deployment without a legal notice fails. In GitHub Actions, map repository variables (*Settings → Secrets and variables → Actions → Variables*; plain variables, not secrets: the values are published anyway) to these environment variables, as the [TastingSets workflow](https://github.com/JaStBu/TastingSets/blob/main/.github/workflows/pages.yml) does.
- **Later image build:** pass the same `PYTASTING_IMPRINT_*` variables to the build or the container; no code change is needed.
- Without the variables (local builds, smoke builds), the page says that the provider information is not configured and the build prints a warning.

The footer also links to a localized privacy policy (`/<lang>/privacy/`). It names the same person as controller (from the variables above) and describes the hosting on GitHub Pages, the absence of cookies, tracking and external content, email contact and the GDPR rights. Its text lives in the `privacy.*` keys in `src/pytasting/locales/`; if the site starts embedding external content (fonts, scripts, analytics), update it accordingly.

## Publishing a site (GitHub Pages)

The data repository builds and deploys the site, for example with a workflow that installs the pinned version (`uv sync --locked`), runs `uv run pytasting build --out dist --require-imprint --base-url "/<repository-name>/"` with the `PYTASTING_IMPRINT_*` variables and publishes `dist/` with `actions/upload-pages-artifact` and `actions/deploy-pages`. In the data repository, set *Settings → Pages → Source* to **GitHub Actions**. The footer of the site shows `pytasting vX.Y.Z` (the pinned release) with a link to this repository.

## Development workflow and releases

- `.github/workflows/ci.yml` runs tests with coverage (`code-test`) and the job `sast` for pull requests and pushes to `main`. The `sast` job installs the sast-hub CLI at the digest pinned in `tools.json` for its Renovate-managed version, then runs ruff, ruff-format, mypy on `src` and semgrep (config in `sast.json`). The private hub's reusable workflow cannot be called from this public repository. The coverage summary is shown in the job summary and as a comment on same-repository pull requests; no coverage minimum is enforced. It can also be started manually (`workflow_dispatch`), which `release.yml` uses. Required status checks for `main`: `code-test` and `sast`.
- The version is stored in `pyproject.toml` (`version`). Do not edit it by hand: the release workflow does.
- **Release:** two steps, no bypass of the branch protection and no extra secrets needed.
  1. *Actions → Release → Run workflow* on `main`, choose `patch`, `minor` or `major` and optionally check `prerelease` (default: unchecked).
     - Stable version, unchecked: apply the selected bump as usual, e.g. `1.0.2` + `patch` → `1.0.3`.
     - Stable version, checked: apply the selected bump and start an RC, e.g. `1.0.2` + `minor` → `1.1.0rc1`.
     - Existing RC, checked: increment only the RC number, e.g. `1.1.0rc1` → `1.1.0rc2`.
     - Existing RC, unchecked: stabilize the same base version, e.g. `1.1.0rc2` → `1.1.0`.
     - For an existing RC, the selected `patch`/`minor`/`major` bump is ignored in either checkbox state. RC versions use PEP 440 (`1.1.0rc1`), not SemVer notation (`1.1.0-rc.1`); the RC branch and tag include `rcN` (for example `release/v1.1.0rc1` and `v1.1.0rc1`), and the GitHub release is marked as a pre-release.
     The workflow updates `pyproject.toml` and `uv.lock`, pushes the corresponding `release/vX.Y.Z` branch, opens the pull request `Release vX.Y.Z` and starts `ci.yml` on that branch. Pull requests created with the `GITHUB_TOKEN` do not trigger the `pull_request` event, so this explicit start is what delivers the required checks `code-test` and `sast` to the pull request.
  2. Merge the pull request when `code-test` and `sast` are green. The push to `main` makes the same workflow build wheel and sdist, create the tag `vX.Y.Z` on the merge commit and publish a GitHub release with generated notes and the build artifacts. Pushes that do not come from a merged `release/v*` pull request are ignored.
- **One-time setup:** enable *Settings → Actions → General → Allow GitHub Actions to create and approve pull requests*. Optionally enable *Automatically delete head branches* so the release branch disappears after the merge. If the check does not show up on the release pull request, close and reopen it, which starts `ci.yml` through the `pull_request` trigger. Add the repository secret `SAST_HUB_TOKEN` (fine-grained PAT, only `JaStBu/sast-hub`, *Contents: Read-only*) under *Settings → Secrets and variables → Actions*; the `sast` job needs it to read the private hub repository.
- Data repositories pin the tag, see [Using pytasting in a data repository](#using-pytasting-in-a-data-repository).

## Architecture and outlook

```
models → repository (JSON files) → catalog → validation / stats / site builder (Jinja2, i18n)
```

The JSON files have the same structure as the MongoDB documents (`model_dump()` produces `_id`). For the dynamic app only a `MongoRepository` implementing the `Repository` protocol (`src/pytasting/repository/base.py`) and a web layer (e.g. FastAPI) that reuses `Catalog`, `stats` and the templates are needed. A `seed-mongo` command could import the JSON files into the database. Since MongoDB does not check references, `validate` should then also be run against the database.

**Database later.** Data and code live in separate repositories: this package contains only code, and every data repository installs a released version of it (pinned, see [Using pytasting in a data repository](#using-pytasting-in-a-data-repository)). Once the data moves to a database, the app (and the generated site) is deployed from a released package version, so code and database schema stay in step. A change to the data contract (models) should result in a new release, and a breaking change in a new major version.

A tasting set document contains either `members` or `groups[].members`. Queries over all bottles (statistics) must therefore not read `members` directly, but go through `Catalog` / `TastingSet.all_members`, or the `MongoRepository` stores a flat member list in addition when writing; decide this when the `MongoRepository` is implemented. The group is deliberately not part of the fully qualified member name (`<set_id>/<member_id>`): the number is already unique in the set, and links stay stable if groups are rearranged.

**Region statistics.** Besides the statistics per country (`count_by_country`, counted by the exact `country` code, so `GB` and `GB-SCT` are separate entries), bottles are also counted per `region` of the distillery (e.g. `Islay`, `Speyside`):

- *Code:* `count_by_region(catalog, set_ids, country=None, lang)` in `src/pytasting/stats.py` counts bottles by the free-text `region`, case-insensitively (the label is the first spelling found). A region always belongs to its country, so `GB-SCT`/`Highland` and `US`/`Highland` are separate entries.
  - With `country` (exact code, `GB-SCT` is not `GB`) only bottles of that country are counted; bottles without a distillery entry are left out. The label is just the region; if the distillery has no region, the entry is `unknown`.
  - With `None` the count runs across countries. The label is `<localized country name>, <region>`, e.g. `Scotland, Islay`. If the region is missing, the label is `<country name>, –`; bottles without a distillery entry count as `unknown`.
- *Report:* `StatsReport.by_region` is a list of `RegionStats(country, entries)`, one per entry of `REGION_STATS_COUNTRIES` (currently `(SCOTLAND,)` with `SCOTLAND = "GB-SCT"`; `None` stands for the cross-country table). The constant is read when `build_report` is called, or can be passed as `region_countries`.
- *Site:* after "Bottles per country", every non-empty `RegionStats` gets a table on the set pages and on the statistics page. The title comes from the single locale key `stats.by_region`, extended with ` (<localized country name>)`, e.g. "Bottles per region (Scotland)"; the cross-country table has no suffix. A table only appears if the selection contains at least one bottle from that country.
- *More countries:* add the code to `REGION_STATS_COUNTRIES`; locale files and templates stay unchanged. The cross-country table is supported and tested but not enabled.
- *Limits:* `region` is free text. Only upper/lower case is normalized, so whitespace or typos (`"Islay "`, `"Isaly"`) still result in separate entries, and validation does not warn about spelling variants. The format "<title> (<country>)" is assumed to fit all languages; a language that needs a different word order would need a second locale key with a `{country}` placeholder.

**Configurable default language (not implemented yet).** Today the default language is a constant in `src/pytasting/languages.py`; changing it means changing code. If the project is used as a package by others, it could become a setting instead:

- *Where:* the setting belongs to the data contract, not to the build, because changing it invalidates existing data. Candidates are a file next to the collections, e.g. `data/settings.json` (not loaded as a collection), or `[tool.pytasting] default_language` in `pyproject.toml`. With MongoDB, it would be a settings document.
- *Validation:* Pydantic receives the language via the validation context (`model_validate(..., context={"default_language": ...})`, read in the validator via `ValidationInfo.context`) instead of the module constant. `JsonRepository` and later `MongoRepository` pass it through.
- *Other layers:* `i18n`, `stats` and the site builder receive the language as a parameter instead of importing the constant. Because the constant is used in one place only, this is a contained change.
- *Switching:* existing data must be migrated; `validate` shows every document that lacks the new default language.

Implement this only when there is a concrete need.
