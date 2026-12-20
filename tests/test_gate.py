"""Tests du quality gate : un gate qui laisse passer par erreur est pire que pas de gate."""

import datetime as dt
import json

import pytest
import yaml

from scripts import gate

EMPTY = {
    "gitleaks.json": [],
    "bandit.json": {"errors": [], "results": []},
    "semgrep.json": {"errors": [], "results": []},
    "pip-audit.json": {"dependencies": []},
    "hadolint.json": [],
    "trivy-config.json": {"SchemaVersion": 2},
    "trivy-image.json": {"SchemaVersion": 2},
    "zap.json": {"site": [{"alerts": []}]},
}
LEAK = [{"RuleID": "aws", "File": "x.py", "Description": "clé", "StartLine": 1, "Secret": "ABC"}]
CVE = {
    "SchemaVersion": 2,
    "Results": [
        {
            "Target": "img",
            "Vulnerabilities": [
                {
                    "VulnerabilityID": "CVE-1",
                    "PkgName": "openssl",
                    "InstalledVersion": "1",
                    "FixedVersion": "2",
                    "Severity": "HIGH",
                }
            ],
        }
    ],
}


@pytest.fixture
def run(tmp_path):
    def _run(mode="enforce", reports=None, exceptions=()):
        with open("security/policy.yml", encoding="utf-8") as f:
            policy = yaml.safe_load(f)
        policy.update(mode=mode, exceptions=list(exceptions))
        (tmp_path / "policy.yml").write_text(yaml.safe_dump(policy), encoding="utf-8")
        for name, data in {**EMPTY, **(reports or {})}.items():
            if data is not None:
                (tmp_path / name).write_text(json.dumps(data), encoding="utf-8")
        return gate.main(["--reports", str(tmp_path), "--policy", str(tmp_path / "policy.yml")])

    return _run


def exception(days):
    return {
        "outil": "image",
        "regle": "CVE-1",
        "fichier": "openssl",
        "raison": "test",
        "responsable": "test",
        "expire": dt.date.today() + dt.timedelta(days=days),
    }


def test_clean_passes(run):
    assert run() == 0


def test_high_blocks_only_in_enforce(run):
    assert run("enforce", {"trivy-image.json": CVE}) == 1
    assert run("audit", {"trivy-image.json": CVE}) == 0


def test_secret_always_blocks_and_is_not_printed(run, capsys):
    assert run("audit", {"gitleaks.json": LEAK}) == 1
    assert "ABC" not in capsys.readouterr().out


@pytest.mark.parametrize("bad", [None, {}, "texte"])
def test_missing_or_invalid_report_is_an_error(run, bad):
    assert run("audit", {"bandit.json": bad}) == 2


def test_exception_expires(run):
    assert run("enforce", {"trivy-image.json": CVE}, [exception(1)]) == 0
    assert run("enforce", {"trivy-image.json": CVE}, [exception(-1)]) == 1


def test_incomplete_exception_is_refused(run):
    exc = exception(1)
    del exc["raison"]
    assert run("enforce", {}, [exc]) == 2


def test_unknown_mode_is_refused(run):
    assert run("desactive") == 2


def test_dast_high_blocks_and_empty_scan_is_refused(run):
    alert = {
        "riskcode": "3",
        "confidence": "2",
        "pluginid": "40018",
        "alert": "SQL Injection",
        "count": "1",
        "instances": [{"uri": "http://127.0.0.1:8000/?q=1", "param": "q"}],
    }
    assert run("enforce", {"zap.json": {"site": [{"alerts": [alert]}]}}) == 1
    assert run("audit", {"zap.json": {"site": []}}) == 2
