"""This library is offline: no HTTP client, scraper, or model-agent layer."""

import pkgutil
import socket

import schemaweaver
from schemaweaver import SchemaWeaver
from schemaweaver.cli import main


def test_package_has_no_agent_or_http_modules():
    names = {m.name for m in pkgutil.iter_modules(schemaweaver.__path__)}
    assert "cli" in names
    assert "discover" in names
    assert "normalize" in names
    assert not names & {"agent", "client", "http", "scrape", "anthropic"}


def test_fit_and_cli_do_not_touch_the_network(monkeypatch, tmp_path, capsys):
    def fail_connect(*_args, **_kwargs):
        raise AssertionError("unexpected network connect")

    monkeypatch.setattr(socket.socket, "connect", fail_connect)
    schema = SchemaWeaver(min_frequency=0.5).fit(
        [{"title": "A", "price": 1}, {"name": "B", "cost": 2}]
    )
    assert {f.name for f in schema.fields} == {"title", "price"}
    path = tmp_path / "docs.json"
    path.write_text('[{"url": "https://example.invalid/x", "title": "A"}]', encoding="utf-8")
    main([str(path), "--min-frequency", "1"])
    out = capsys.readouterr().out
    assert "title" in out
