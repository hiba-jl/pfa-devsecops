#!/usr/bin/env python3
"""Quality gate : lit les rapports des scanners et applique security/policy.yml.

Codes de sortie : 0 = livrable, 1 = bloqué par la politique, 2 = erreur technique.
"""

import argparse
import datetime as dt
import json
import sys
from collections import Counter
from pathlib import Path

import yaml

LEVELS = ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
EXCEPTION_FIELDS = {"outil", "regle", "fichier", "raison", "responsable", "expire"}


class GateError(Exception):
    """Rapport ou politique inutilisable : on bloque plutôt que de laisser passer."""


def finding(rule, severity, place, message, line=None):
    severity = severity if severity in LEVELS else "MEDIUM"
    return dict(regle=rule, severite=severity, fichier=place, ligne=line, message=message)


def parse_gitleaks(data):
    # Le secret lui-même n'est jamais recopié.
    return [
        finding(x["RuleID"], "CRITICAL", x["File"], x["Description"], x["StartLine"]) for x in data
    ]


def parse_bandit(data):
    if data["errors"]:
        raise GateError(f"bandit n'a pas pu tout analyser : {data['errors']}")
    return [
        finding(x["test_id"], x["issue_severity"], x["filename"], x["issue_text"], x["line_number"])
        for x in data["results"]
    ]


def parse_semgrep(data):
    if any(e.get("level") == "error" for e in data["errors"]):
        raise GateError("semgrep a rencontré une erreur d'analyse")
    levels = {"ERROR": "HIGH", "WARNING": "MEDIUM", "INFO": "LOW"}
    return [
        finding(
            x["check_id"].split(".")[-1],
            levels.get(x["extra"]["severity"], x["extra"]["severity"]),
            x["path"],
            x["extra"]["message"],
            x["start"]["line"],
        )
        for x in data["results"]
    ]


def parse_pip_audit(data):
    # pip-audit ne donne pas de score : correctif disponible = HIGH, sinon MEDIUM.
    out = []
    for dep in data["dependencies"]:
        if "skip_reason" in dep:
            raise GateError(f"dépendance non analysée : {dep['name']} ({dep['skip_reason']})")
        for v in dep["vulns"]:
            cve = next((a for a in v["aliases"] if a.startswith("CVE-")), v["id"])
            fixes = ", ".join(v["fix_versions"])
            msg = f"{dep['name']} {dep['version']}, corrigé en : {fixes or 'aucun correctif'}"
            out.append(finding(cve, "HIGH" if fixes else "MEDIUM", dep["name"], msg))
    return out


def parse_hadolint(data):
    levels = {"error": "HIGH", "warning": "MEDIUM"}
    return [
        finding(x["code"], levels.get(x["level"], "LOW"), x["file"], x["message"], x["line"])
        for x in data
    ]


def parse_trivy(data):
    if "SchemaVersion" not in data:
        raise GateError("rapport trivy invalide")
    out = []
    for res in data.get("Results") or []:
        for v in res.get("Vulnerabilities") or []:
            msg = f"{v['PkgName']} {v['InstalledVersion']}, corrigé en : {v.get('FixedVersion')}"
            out.append(finding(v["VulnerabilityID"], v["Severity"], v["PkgName"], msg))
        for m in res.get("Misconfigurations") or []:
            if m["Status"] == "FAIL":
                line = (m.get("CauseMetadata") or {}).get("StartLine")
                out.append(finding(m["ID"], m["Severity"], res["Target"], m["Title"], line))
    return out


def parse_zap(data):
    levels = {"3": "HIGH", "2": "MEDIUM", "1": "LOW"}  # 0 = simple information
    out = []
    for site in data["site"]:
        for a in site["alerts"]:
            # confiance 0 = faux positif déclaré dans ZAP
            if a["riskcode"] in levels and a["confidence"] != "0":
                first = a["instances"][0]
                path = "/" + "/".join(first["uri"].split("?")[0].split("/")[3:])
                msg = (
                    f"{a['alert']}, {a['count']} occurrence(s), paramètre : {first['param'] or '-'}"
                )
                out.append(finding(a["pluginid"], levels[a["riskcode"]], path, msg))
    if not data["site"]:
        raise GateError("zap n'a testé aucune page")
    return out


PARSERS = {
    "secrets": parse_gitleaks,
    "bandit": parse_bandit,
    "semgrep": parse_semgrep,
    "sca": parse_pip_audit,
    "dockerfile": parse_hadolint,
    "iac": parse_trivy,
    "image": parse_trivy,
    "dast": parse_zap,
}


def load_policy(path: Path) -> dict:
    policy = yaml.safe_load(path.read_text(encoding="utf-8"))
    if policy.get("mode") not in ("audit", "enforce"):
        raise GateError("mode doit valoir audit ou enforce")
    if set(policy["seuils"]) != set(LEVELS):
        raise GateError(f"seuils doit définir exactement : {', '.join(LEVELS)}")
    unknown = (set(policy["rapports"]) | set(policy["toujours_bloquant"])) - set(PARSERS)
    if unknown:
        raise GateError(f"contrôles inconnus : {', '.join(sorted(unknown))}")
    for exc in policy.get("exceptions") or []:
        missing = EXCEPTION_FIELDS - {k for k, v in exc.items() if v}
        if missing:
            raise GateError(f"exception incomplète, il manque : {', '.join(sorted(missing))}")
        if not isinstance(exc["expire"], dt.date):
            raise GateError("expire doit être une date AAAA-MM-JJ")
    return policy


def collect(policy: dict, reports: Path) -> list[dict]:
    findings = []
    for tool, name in policy["rapports"].items():
        try:
            data = json.loads((reports / name).read_text(encoding="utf-8"))
            parsed = PARSERS[tool](data)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            raise GateError(f"rapport {name} absent ou illisible ({exc!r})") from exc
        for f in parsed:
            # pip-audit cite parfois deux fois la même CVE (bases PYSEC et GHSA).
            if {"outil": tool, **f} not in findings:
                findings.append({"outil": tool, **f})
    return findings


def split_exceptions(findings, exceptions, today):
    active = {
        (e["outil"], e["regle"], e["fichier"]) for e in exceptions or [] if e["expire"] >= today
    }
    kept, accepted = [], []
    for f in findings:
        (accepted if (f["outil"], f["regle"], f["fichier"]) in active else kept).append(f)
    return kept, accepted


def decide(findings, policy):
    """Renvoie (bloqué, raisons)."""
    count = Counter(f["severite"] for f in findings)
    over = [
        f"{level} : {count[level]} trouvée(s), {limit} tolérée(s)"
        for level, limit in policy["seuils"].items()
        if limit is not None and count[level] > limit
    ]
    hard = sorted({f["outil"] for f in findings if f["outil"] in policy["toujours_bloquant"]})
    reasons = over + [f"contrôle toujours bloquant : {t}" for t in hard]
    return bool(hard) or (bool(over) and policy["mode"] == "enforce"), reasons


def cell(text) -> str:
    return " ".join(str(text).split()).replace("|", "\\|").replace("<", "&lt;")


def summary(findings, accepted, blocked, reasons, mode) -> str:
    verdict = "BLOQUÉ" if blocked else ("ALERTE (mode audit)" if reasons else "CONFORME")
    out = [f"## Quality gate : {verdict}", "", f"Mode : `{mode}`", ""]
    out += [f"- {r}" for r in reasons]
    out += ["", "| Contrôle | " + " | ".join(LEVELS) + " |", "|---|" + "---|" * len(LEVELS)]
    for tool in PARSERS:
        c = Counter(f["severite"] for f in findings if f["outil"] == tool)
        out.append(f"| {tool} | " + " | ".join(str(c[x]) for x in LEVELS) + " |")
    out += ["", f"Exceptions appliquées : {len(accepted)}", ""]
    top = sorted(findings, key=lambda f: LEVELS.index(f["severite"]))[:50]
    if top:
        out += ["| Sévérité | Contrôle | Règle | Emplacement | Détail |", "|---|---|---|---|---|"]
    for f in top:
        place = f["fichier"] + (f":{f['ligne']}" if f["ligne"] else "")
        cells = (f["severite"], f["outil"], f["regle"], place, f["message"][:160])
        out.append("| " + " | ".join(cell(x) for x in cells) + " |")
    if len(findings) > len(top):
        out += ["", f"{len(findings) - len(top)} autres résultats dans metrics.json."]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--reports", type=Path, default=Path("reports"))
    ap.add_argument("--policy", type=Path, default=Path("security/policy.yml"))
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        policy = load_policy(args.policy)
        found = collect(policy, args.reports)
    except (GateError, OSError, yaml.YAMLError, KeyError, TypeError) as exc:
        print(f"## Quality gate : ERREUR TECHNIQUE\n\n{exc}")
        return 2
    kept, accepted = split_exceptions(found, policy.get("exceptions"), dt.date.today())
    blocked, reasons = decide(kept, policy)
    print(summary(kept, accepted, blocked, reasons, policy["mode"]))
    metrics = {
        "date": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "mode": policy["mode"],
        "bloque": blocked,
        "par_severite": dict(Counter(f["severite"] for f in kept)),
        "resultats": kept,
        "exceptions": accepted,
    }
    (args.reports / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return int(blocked)


if __name__ == "__main__":
    sys.exit(main())
