from pathlib import Path

import pytest

from pytasting import __url__, __version__
from pytasting.cli import main
from pytasting.languages import DEFAULT_LANGUAGE
from pytasting.repository.json_repository import JsonRepository
from pytasting.site.builder import BuildError, build, normalize_base_url

FIXTURES = Path(__file__).parent / "fixtures" / "data"


def test_normalize_base_url():
    assert normalize_base_url("") == "/"
    assert normalize_base_url("/") == "/"
    assert normalize_base_url("TastingSets") == "/TastingSets/"
    assert normalize_base_url("/TastingSets") == "/TastingSets/"


def test_build_writes_expected_files(data_dir, tmp_path):
    out = tmp_path / "dist"
    written = build(JsonRepository(data_dir), out)
    assert (out / "index.html").is_file()
    assert (out / "de" / "index.html").is_file()
    assert (out / "de" / "stats" / "index.html").is_file()
    assert (out / "de" / "sets" / "advent-2025" / "index.html").is_file()
    assert (out / "de" / "sets" / "advent-2026" / "index.html").is_file()
    assert (out / "static" / "style.css").is_file()
    assert out / "de" / "index.html" in written


def test_default_build_includes_all_locale_files(data_dir, tmp_path):
    locales_dir = tmp_path / "locales"
    locales_dir.mkdir()
    source_locales = Path(__file__).parents[1] / "src" / "pytasting" / "locales"
    for language in ("de", "fr"):
        source = source_locales / ("en.json" if language == "fr" else "de.json")
        contents = source.read_text(encoding="utf-8")
        (locales_dir / f"{language}.json").write_text(contents, encoding="utf-8")

    out = tmp_path / "dist"
    build(JsonRepository(data_dir), out, locales_dir=locales_dir)

    assert (out / "de" / "index.html").is_file()
    assert (out / "fr" / "index.html").is_file()
    assert not (out / "en" / "index.html").exists()
    assert "url=/de/" in (out / "index.html").read_text(encoding="utf-8")


def test_build_requires_default_language(data_dir, tmp_path):
    out = tmp_path / "dist"
    with pytest.raises(ValueError, match="default language"):
        build(JsonRepository(data_dir), out, languages=["en"])
    assert not out.exists()


def test_build_requires_default_locale_file(data_dir, tmp_path):
    locales_dir = tmp_path / "locales"
    locales_dir.mkdir()
    (locales_dir / "en.json").write_text("{}", encoding="utf-8")
    out = tmp_path / "dist"
    with pytest.raises(FileNotFoundError, match="default language"):
        build(
            JsonRepository(data_dir),
            out,
            languages=[DEFAULT_LANGUAGE, "en"],
            locales_dir=locales_dir,
        )
    assert not out.exists()


def test_redirect_points_to_default_language(data_dir, tmp_path):
    out = tmp_path / "dist"
    build(JsonRepository(data_dir), out, languages=["en", DEFAULT_LANGUAGE])
    assert f"url=/{DEFAULT_LANGUAGE}/" in (out / "index.html").read_text(encoding="utf-8")


def test_set_page_lists_members_with_details(data_dir, tmp_path):
    out = tmp_path / "dist"
    build(JsonRepository(data_dir), out)
    html = (out / "de" / "sets" / "advent-2025" / "index.html").read_text(encoding="utf-8")
    assert "Advent 2025" in html
    assert 'id="member-1"' in html and 'id="member-2"' in html
    assert "Ardbeg 10" in html
    assert "Vereinigtes Königreich" in html  # localized country
    assert "Secret Distillery" in html  # distillery without entry
    assert "46,0 %" in html  # German number format
    assert "Anmerkung" not in html
    assert 'href="https://example.org/secret"' in html


def test_set_page_shows_region_name_and_free_text_region(tmp_path):
    from conftest import DISTILLERIES, make_data_dir

    distilleries = [{**DISTILLERIES[0], "country": "GB-SCT", "region": "Islay"}, DISTILLERIES[1]]
    root = make_data_dir(tmp_path / "data", distilleries=distilleries)
    out = tmp_path / "dist"
    build(JsonRepository(root), out, languages=["de", "en"])
    de = (out / "de" / "sets" / "advent-2025" / "index.html").read_text(encoding="utf-8")
    en = (out / "en" / "sets" / "advent-2025" / "index.html").read_text(encoding="utf-8")
    assert "Schottland" in de and "Scotland" in en
    assert "Islay" in de and "Islay" in en


def test_scotland_region_stats_only_for_sets_with_scottish_members(tmp_path):
    from conftest import DISTILLERIES, TASTING_SETS, make_data_dir

    distilleries = [{**DISTILLERIES[0], "country": "GB-SCT", "region": "Islay"}, DISTILLERIES[1]]
    grappa_set = {
        "_id": "grappa-2026",
        "names": {"de": "Grappa 2026"},
        "members": [{"member_id": "1", "spirit_id": "nonino-grappa"}],
    }
    root = make_data_dir(
        tmp_path / "data", distilleries=distilleries, tasting_sets=[*TASTING_SETS, grappa_set]
    )
    out = tmp_path / "dist"
    build(JsonRepository(root), out, languages=["de", "en"])
    title = "Flaschen pro Region (Schottland)"
    set_html = (out / "de" / "sets" / "advent-2025" / "index.html").read_text(encoding="utf-8")
    stats_html = (out / "de" / "stats" / "index.html").read_text(encoding="utf-8")
    assert title in set_html and title in stats_html
    assert "<td>Islay</td>" in stats_html
    assert set_html.index("Flaschen pro Land") < set_html.index(title)
    assert stats_html.index("Flaschen pro Land") < stats_html.index(title)
    en_stats = (out / "en" / "stats" / "index.html").read_text(encoding="utf-8")
    assert "Bottles per region (Scotland)" in en_stats
    grappa_html = (out / "de" / "sets" / "grappa-2026" / "index.html").read_text(encoding="utf-8")
    assert "Flaschen pro Land" in grappa_html
    assert "Flaschen pro Region" not in grappa_html


def test_region_stats_hidden_without_members_from_country(data_dir, tmp_path):
    out = tmp_path / "dist"
    build(JsonRepository(data_dir), out)
    for page in (Path("stats"), Path("sets") / "advent-2025"):
        html = (out / "de" / page / "index.html").read_text(encoding="utf-8")
        assert "Flaschen pro Region" not in html


def test_region_stats_title_and_labels_for_countries_and_across(tmp_path, monkeypatch):
    from conftest import DISTILLERIES, make_data_dir
    from pytasting import stats

    distilleries = [
        {**DISTILLERIES[0], "country": "GB-SCT", "region": "Islay"},
        {**DISTILLERIES[1], "region": "Friuli"},
    ]
    root = make_data_dir(tmp_path / "data", distilleries=distilleries)
    monkeypatch.setattr(stats, "REGION_STATS_COUNTRIES", (None, stats.SCOTLAND, "IT"))
    out = tmp_path / "dist"
    build(JsonRepository(root), out, languages=["de"])
    html = (out / "de" / "stats" / "index.html").read_text(encoding="utf-8")
    assert "<h3>Flaschen pro Region</h3>" in html
    assert "Flaschen pro Region (Schottland)" in html
    assert "Flaschen pro Region (Italien)" in html
    markers = [
        "Flaschen pro Land",
        "<h3>Flaschen pro Region</h3>",
        "<td>Schottland, Islay</td>",
        "Flaschen pro Region (Schottland)",
        "<td>Islay</td>",
        "Flaschen pro Region (Italien)",
        "<td>Friuli</td>",
    ]
    positions = [html.index(marker) for marker in markers]
    assert positions == sorted(positions)
    assert "<td>Italien, Friuli</td>" in html


def test_set_name_is_localized(data_dir, tmp_path):
    out = tmp_path / "dist"
    build(JsonRepository(data_dir), out, languages=["de", "en"])
    de = (out / "de" / "sets" / "advent-2025" / "index.html").read_text(encoding="utf-8")
    en = (out / "en" / "sets" / "advent-2025" / "index.html").read_text(encoding="utf-8")
    assert "Advent 2025" in de and "Advent 2025" in en  # no English name -> fallback
    index_en = (out / "en" / "index.html").read_text(encoding="utf-8")
    assert "Advent 2026" in index_en


def test_stats_page_content(data_dir, tmp_path):
    out = tmp_path / "dist"
    build(JsonRepository(data_dir), out)
    html = (out / "de" / "stats" / "index.html").read_text(encoding="utf-8")
    assert "Flaschen pro Brennerei" in html
    assert "advent-2025/1, advent-2026/2, advent-2026/3" in html
    assert "unbekannt" in html


def test_footer_shows_version_and_project_link(data_dir, tmp_path):
    out = tmp_path / "dist"
    build(JsonRepository(data_dir), out)
    html = (out / "de" / "index.html").read_text(encoding="utf-8")
    assert __url__ == "https://github.com/JaStBu/pytasting"
    assert f'<a href="{__url__}">pytasting v{__version__}</a>' in html


def test_base_url_is_used_in_links(data_dir, tmp_path):
    out = tmp_path / "dist"
    build(JsonRepository(data_dir), out, base_url="/TastingSets")
    index = (out / "de" / "index.html").read_text(encoding="utf-8")
    assert (out / "en" / "index.html").is_file()
    assert 'href="/TastingSets/de/sets/advent-2025/"' in index
    assert 'href="/TastingSets/static/style.css"' in index
    root = (out / "index.html").read_text(encoding="utf-8")
    assert "url=/TastingSets/de/" in root


def test_multiple_languages(data_dir, tmp_path):
    out = tmp_path / "dist"
    build(JsonRepository(data_dir), out, languages=["de", "en"])
    en = (out / "en" / "sets" / "advent-2025" / "index.html").read_text(encoding="utf-8")
    assert "United Kingdom" in en
    assert "46.0 %" in en
    assert 'href="/de/sets/advent-2025/"' in en  # language switch


def test_html_is_escaped(data_dir, tmp_path):
    from conftest import SPIRITS, make_data_dir

    evil = {**SPIRITS[0], "name": "<script>alert(1)</script>"}
    root = make_data_dir(tmp_path / "evil", spirits=[evil, *SPIRITS[1:]])
    build(JsonRepository(root), tmp_path / "dist")
    html = (tmp_path / "dist" / "de" / "sets" / "advent-2025" / "index.html").read_text(
        encoding="utf-8"
    )
    assert "<script>alert" not in html
    assert "&lt;script&gt;" in html


def test_build_aborts_on_errors(tmp_path):
    out = tmp_path / "dist"
    with pytest.raises(BuildError) as excinfo:
        build(JsonRepository(FIXTURES), out)
    assert any(i.code == "UNKNOWN_SPIRIT" for i in excinfo.value.issues)
    assert not out.exists()


def test_cli_build(data_dir, tmp_path, capsys):
    out = tmp_path / "dist"
    assert main(["build", "--data", str(data_dir), "--out", str(out), "--base-url", "/x/"]) == 0
    assert (out / "de" / "index.html").is_file()
    assert (out / "en" / "index.html").is_file()
    assert "wrote" in capsys.readouterr().out


def test_cli_build_fails_on_invalid_data(tmp_path, capsys):
    assert main(["build", "--data", str(FIXTURES), "--out", str(tmp_path / "dist")]) == 1
    assert "site not generated" in capsys.readouterr().err


def test_cli_build_missing_data_dir(tmp_path):
    assert main(["build", "--data", str(tmp_path / "nope"), "--out", str(tmp_path / "d")]) == 2


def test_imprint_page_uses_environment_values(data_dir, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("PYTASTING_IMPRINT_NAME", "Erika Mustermann")
    monkeypatch.setenv("PYTASTING_IMPRINT_ADDRESS", "Musterweg 1\\n12345 Musterstadt")
    monkeypatch.setenv("PYTASTING_IMPRINT_EMAIL", "erika@example.org")
    monkeypatch.delenv("PYTASTING_IMPRINT_PHONE", raising=False)
    out = tmp_path / "dist"
    assert main(["build", "--data", str(data_dir), "--out", str(out), "--require-imprint"]) == 0

    de = (out / "de" / "imprint" / "index.html").read_text(encoding="utf-8")
    assert "Erika Mustermann" in de
    assert "<br>12345 Musterstadt" in de
    assert 'href="mailto:erika@example.org"' in de
    assert "Telefon" not in de
    assert "Legal notice" in (out / "en" / "imprint" / "index.html").read_text(encoding="utf-8")
    assert 'href="/de/imprint/">Impressum</a>' in (out / "de" / "index.html").read_text(
        encoding="utf-8"
    )


def test_privacy_page_names_controller_and_is_linked(data_dir, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("PYTASTING_IMPRINT_NAME", "Erika Mustermann")
    monkeypatch.setenv("PYTASTING_IMPRINT_ADDRESS", "Musterweg 1")
    monkeypatch.setenv("PYTASTING_IMPRINT_EMAIL", "erika@example.org")
    out = tmp_path / "dist"
    assert main(["build", "--data", str(data_dir), "--out", str(out), "--require-imprint"]) == 0

    de = (out / "de" / "privacy" / "index.html").read_text(encoding="utf-8")
    assert "Datenschutzerklärung" in de
    assert "Erika Mustermann" in de
    assert 'href="mailto:erika@example.org"' in de
    assert "Privacy policy" in (out / "en" / "privacy" / "index.html").read_text(encoding="utf-8")
    assert 'href="/de/privacy/">Datenschutz</a>' in (out / "de" / "index.html").read_text(
        encoding="utf-8"
    )


def test_missing_imprint_warns_or_fails_on_request(data_dir, tmp_path, monkeypatch, capsys):
    for name in ("NAME", "ADDRESS", "EMAIL", "PHONE"):
        monkeypatch.delenv(f"PYTASTING_IMPRINT_{name}", raising=False)
    out = tmp_path / "dist"
    args = ["build", "--data", str(data_dir), "--out", str(out)]

    assert main([*args, "--require-imprint"]) == 2
    assert not out.exists()
    assert "PYTASTING_IMPRINT_NAME" in capsys.readouterr().err

    assert main(args) == 0
    assert "warning" in capsys.readouterr().err
    assert "nicht konfiguriert" in (out / "de" / "imprint" / "index.html").read_text(
        encoding="utf-8"
    )
