import csv
import runpy
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock

import psycopg
import pytest

from vanta import cli

REFERENCE = Path(__file__).resolve().parents[1] / "docs" / "phase-0.1"


def test_phase_0_1_reference(capsys):
    """Lock the independently transcribed benchmark before connecting EDGAR."""
    checker = runpy.run_path(str(REFERENCE / "check_statements.py"))
    with checker["SOURCE"].open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    data = checker["validate"](rows)
    expected = {
        "KO": ["24.72", "21.23", "28.71"],
        "PEP": ["13.10", "14.03", "12.24"],
        "KDP": ["21.55", "16.88", "21.53"],
    }
    for ticker, margins in expected.items():
        for year, margin in enumerate(margins, start=2023):
            revenue, *_, income = data[ticker, year]
            assert f"{Decimal(income) * 100 / revenue:.2f}" == margin
    revenue, *_, income = data["KO", 2025]
    assert (revenue, income) == (47941, 13762)
    checker["report"](data)
    assert "+7.47 pp" in capsys.readouterr().out


def test_offline_check_without_config(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("VANTA_DATABASE_URL", raising=False)
    monkeypatch.delenv("VANTA_SEC_USER_AGENT", raising=False)
    assert cli.main(["check"]) == 0
    assert cli.main(["check", "--database", "--sec"]) == 1


def test_settings_precedence(tmp_path, monkeypatch):
    key = "VANTA_DATABASE_URL"
    monkeypatch.delenv(key, raising=False)
    (tmp_path / ".local").mkdir()
    (tmp_path / ".local" / "database.env").write_text(f"{key}=generated")
    assert cli.settings(tmp_path)[key] == "generated"
    (tmp_path / ".env").write_text(f"{key}=custom")
    assert cli.settings(tmp_path)[key] == "custom"
    monkeypatch.setenv(key, "override")
    assert cli.settings(tmp_path)[key] == "override"


def test_database_failure_hides_credentials(monkeypatch, capsys):
    def fail(url, **kwargs):
        raise psycopg.OperationalError(url)

    monkeypatch.setattr(psycopg, "connect", fail)
    monkeypatch.setenv("VANTA_DATABASE_URL", "postgresql://user:secret@localhost/db")
    assert cli.main(["check", "--database"]) == 1
    out, err = capsys.readouterr()
    assert "OperationalError" in err
    assert "secret" not in out + err


def test_database_check_is_read_only(monkeypatch):
    connect = MagicMock()
    conn = connect.return_value.__enter__.return_value

    def read_version(query):
        assert conn.read_only is True
        assert query.startswith("SELECT ")
        return MagicMock(fetchone=lambda: ("vanta", "17.12"))

    conn.execute.side_effect = read_version
    monkeypatch.setattr(psycopg, "connect", connect)
    cli.check_database("postgresql://localhost/vanta")
    conn.execute.assert_called_once()


@pytest.mark.parametrize(
    "agent", ["", "VantA", "person@example.org", "A\nB person@example.org", "A a\x00b@example.org"]
)
def test_invalid_contact(agent):
    with pytest.raises(ValueError):
        cli.check_sec(agent)


def test_sec_check_is_local(monkeypatch, capsys):
    monkeypatch.setenv("VANTA_SEC_USER_AGENT", "VantA Research person@example.org")
    assert cli.main(["check", "--sec"]) == 0
    assert "person@example.org" not in capsys.readouterr().out
