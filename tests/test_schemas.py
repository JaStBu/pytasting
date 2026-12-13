import json

from pytasting.cli import main
from pytasting.repository.base import COLLECTIONS
from pytasting.schemas import generate_schemas, render_schema, write_schemas


def test_generate_schemas_covers_all_collections_and_uses_aliases():
    schemas = generate_schemas()
    assert set(schemas) == set(COLLECTIONS)
    assert '"_id"' in render_schema(schemas["spirits"])


def test_write_schemas(tmp_path):
    paths = write_schemas(tmp_path / "schemas")
    assert sorted(p.name for p in paths) == sorted(f"{c}.schema.json" for c in COLLECTIONS)
    assert json.loads(paths[0].read_text(encoding="utf-8"))["$schema"]


def test_cli_schema(tmp_path, capsys):
    assert main(["schema", "--out", str(tmp_path / "s")]) == 0
    assert (tmp_path / "s" / "spirits.schema.json").is_file()
    assert "wrote 4 schema(s)" in capsys.readouterr().out
