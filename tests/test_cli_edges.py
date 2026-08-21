"""Malformed input and boundary cases for the JSON CLI loader."""

import json
from io import StringIO

import pytest

from schemaweaver.cli import DEMO_DOCS, main


def test_cli_missing_file(tmp_path):
    missing = tmp_path / "nope.json"
    with pytest.raises(SystemExit, match="File not found"):
        main([str(missing)])


def test_cli_broken_and_truncated_json(tmp_path):
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    with pytest.raises(SystemExit, match="Invalid JSON"):
        main([str(broken)])

    truncated = tmp_path / "trunc.json"
    truncated.write_text('[{"title": "A", "price":', encoding="utf-8")
    with pytest.raises(SystemExit, match="Invalid JSON"):
        main([str(truncated)])


def test_cli_truncated_html_is_not_json(tmp_path):
    html = tmp_path / "page.html"
    html.write_text("<html><body><h1>Widget", encoding="utf-8")
    with pytest.raises(SystemExit, match="Invalid JSON"):
        main([str(html)])


def test_cli_wrong_schema_object_and_primitives(tmp_path, capsys):
    obj = tmp_path / "object.json"
    obj.write_text('{"title": "A"}', encoding="utf-8")
    with pytest.raises(SystemExit, match="JSON array of objects"):
        main([str(obj)])

    nums = tmp_path / "nums.json"
    nums.write_text("[1, 2, 3]", encoding="utf-8")
    with pytest.raises(SystemExit, match="item 0 is int"):
        main([str(nums)])

    nulls = tmp_path / "nulls.json"
    nulls.write_text('[null, {"title": "A"}]', encoding="utf-8")
    with pytest.raises(SystemExit, match="item 0 is NoneType"):
        main([str(nulls)])


def test_cli_duplicate_json_keys_keep_last(tmp_path, capsys):
    path = tmp_path / "dups.json"
    path.write_text('[{"a": 1, "a": 2}, {"a": 3}]', encoding="utf-8")
    main([str(path), "--min-frequency", "0"])
    payload = json.loads(capsys.readouterr().out)
    field = next(f for f in payload["fields"] if f["name"] == "a")
    assert field["examples"] == [2, 3]


def test_cli_mixed_columns_extra_and_missing(tmp_path, capsys):
    path = tmp_path / "mixed.json"
    path.write_text(
        json.dumps(
            [
                {"title": "A", "price": 1, "color": "red"},
                {"name": "B", "amount": 2},
            ]
        ),
        encoding="utf-8",
    )
    main([str(path), "--min-frequency", "0.6"])
    payload = json.loads(capsys.readouterr().out)
    names = {f["name"] for f in payload["fields"]}
    assert names == {"title", "price"}
    assert "color" not in names


def test_cli_empty_array(tmp_path, capsys):
    path = tmp_path / "empty.json"
    path.write_text("[]", encoding="utf-8")
    main([str(path)])
    payload = json.loads(capsys.readouterr().out)
    assert payload["fields"] == []
    assert payload["n_documents"] == 0


def test_cli_unicode_values(tmp_path, capsys):
    path = tmp_path / "uni.json"
    path.write_text('[{"title": "价格 🔥 café", "price": 1}]', encoding="utf-8")
    main([str(path), "--min-frequency", "1"])
    payload = json.loads(capsys.readouterr().out)
    title = next(f for f in payload["fields"] if f["name"] == "title")
    assert title["examples"] == ["价格 🔥 café"]


def test_cli_non_utf8_file(tmp_path):
    path = tmp_path / "latin1.json"
    path.write_bytes(b'[{"title": "caf\xe9"}]')
    with pytest.raises(SystemExit, match="not valid UTF-8"):
        main([str(path)])


def test_cli_utf8_bom(tmp_path, capsys):
    path = tmp_path / "bom.json"
    path.write_bytes(b'\xef\xbb\xbf[{"title": "A", "price": 1}]')
    main([str(path), "--min-frequency", "1"])
    payload = json.loads(capsys.readouterr().out)
    assert {f["name"] for f in payload["fields"]} == {"title", "price"}


def test_cli_stdin_and_path_conflict():
    with pytest.raises(SystemExit, match="not both"):
        main(["samples.json", "--stdin"])


def test_cli_stdin(monkeypatch, capsys):
    monkeypatch.setattr(
        "sys.stdin",
        StringIO('[{"product_name": "X", "cost": 2}]'),
    )
    main(["--stdin", "--min-frequency", "1"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert {f["name"] for f in payload["fields"]} == {"title", "price"}
    assert "title" in captured.err


def test_cli_stdin_empty_and_invalid(monkeypatch):
    monkeypatch.setattr("sys.stdin", StringIO(""))
    with pytest.raises(SystemExit, match="Invalid JSON"):
        main(["--stdin"])

    monkeypatch.setattr("sys.stdin", StringIO("not json"))
    with pytest.raises(SystemExit, match="Invalid JSON"):
        main(["--stdin"])


def test_cli_ndjson_rejected(tmp_path):
    path = tmp_path / "ndjson.json"
    path.write_text('{"a": 1}\n{"a": 2}\n', encoding="utf-8")
    with pytest.raises(SystemExit, match="Invalid JSON"):
        main([str(path)])


def test_cli_min_frequency_nan_and_inf():
    with pytest.raises(SystemExit, match=r"\[0, 1\]"):
        main(["--min-frequency", "nan"])
    with pytest.raises(SystemExit, match=r"\[0, 1\]"):
        main(["--min-frequency", "inf"])
    with pytest.raises(SystemExit, match=r"\[0, 1\]"):
        main(["--min-frequency", "-1"])


def test_cli_bad_model_name():
    with pytest.raises(SystemExit, match="valid Python identifier"):
        main(["--model-name", "123"])


def test_cli_directory_not_a_file(tmp_path):
    with pytest.raises(SystemExit, match="Could not read"):
        main([str(tmp_path)])


def test_demo_docs_unchanged():
    assert len(DEMO_DOCS) == 4
    assert DEMO_DOCS[0]["product_name"] == "Widget"
