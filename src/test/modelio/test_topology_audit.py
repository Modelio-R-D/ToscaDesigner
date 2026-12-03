"""The "Audit topology" feature: architectural audit rules ported from tosca_audit.py (TOSCA-continuum-governance).

test_rules_match_reference needs no Modelio: it runs the built audit classes (target/classes, so run `mvn package`
first) on a topology that triggers all 21 rules and compares the findings with those of the Python script.
The other tests audit the open project's TOSCA models through the peer API, in a running Modelio.

    pytest src/test/modelio/test_topology_audit.py -k rules -v
    MAT_PORT=9222 MAT_PROJECT=MyrtusFaceAppToscaDesigner pytest src/test/modelio/test_topology_audit.py -v
"""
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
RESOURCES = REPO / "src" / "test" / "resources" / "audit"
SNIPPET = str(HERE / "jython" / "tosca_audit.py")
FINDING = re.compile(r"^(CRITICAL|WARNING|INFO) [A-Z]+-\d{3} .+: .+")


def _snakeyaml_jar():
    if os.environ.get("MAT_SNAKEYAML_JAR"):
        return Path(os.environ["MAT_SNAKEYAML_JAR"])
    jars = sorted((Path.home() / ".m2" / "repository" / "org" / "yaml" / "snakeyaml").glob("2.*/snakeyaml-2.*.jar"))
    return jars[-1] if jars else None


def _run_audit(*files):
    classes = REPO / "target" / "classes"
    jar = _snakeyaml_jar()
    if not (classes / "fr" / "softeam" / "toscadesigner" / "audit" / "CsarAudit.class").exists():
        pytest.skip("build the module first (mvn package): no audit classes in target/classes")
    if jar is None or shutil.which("java") is None:
        pytest.skip("needs java and a SnakeYAML 2.x jar (MAT_SNAKEYAML_JAR or ~/.m2)")
    out = subprocess.run(["java", "-cp", os.pathsep.join([str(classes), str(jar)]),
                          "fr.softeam.toscadesigner.audit.CsarAudit", *map(str, files)],
                         capture_output=True, check=True)
    return [line for line in out.stdout.decode("utf-8").splitlines() if line and not line.startswith("==")]


def test_rules_match_reference():
    expected = [line for line in (RESOURCES / "all_rules.expected.txt").read_text(encoding="utf-8").splitlines()
                if line and not line.startswith("#")]
    got = _run_audit(RESOURCES / "all_rules.yaml")
    assert sorted(got) == sorted(expected)
    assert len({line.split()[1] for line in got}) == 21, "the reference topology no longer covers every rule"


def test_standard_tosca_and_myrtus_properties():
    """Hardware described with TOSCA host/os capabilities and a MYRTUS accelerator node, on a derived type."""
    got = _run_audit(RESOURCES / "standard_tosca.yaml")
    rules = {line.split()[1] for line in got}
    assert {"ARCH-001", "MEM-001", "CPU-001", "CPU-002", "ACCEL-003"} <= rules, got
    assert "WARNING ACCEL-001 Continuum: Single NPU node (rpi) — SPOF for inference workloads" in got


@pytest.fixture(scope="module")
def audits(ss, modelio, work_dir):
    if "ToscaDesigner" not in modelio["started_modules"]:
        pytest.skip("the ToscaDesigner module is not started in the open project")
    dirty_before = ss.call("result(bool(project_service().isDirty()))\n")
    out = work_dir / "tosca-audit"
    r = ss.call(SNIPPET, timeout=180, out_dir=str(out))
    if not r["has_api"]:
        pytest.skip("this ToscaDesigner has no auditTopology peer API")
    if not r["packages"]:
        pytest.skip("no modifiable <<ToscaModel>> package in the open project")
    r["dirty_before"] = dirty_before
    return r


def test_reports_written(audits):
    for p in audits["packages"]:
        assert p["error"] is None, f"{p['name']}: {p['error']}"
        assert p["size"], f"{p['name']}: no report written"
        html = Path(p["file"]).read_text(encoding="utf-8")
        assert "TOSCA Architectural Audit" in html and p["name"] in html


def test_findings_format(audits):
    for p in audits["packages"]:
        for line in p["findings"]:
            assert FINDING.match(line), f"{p['name']}: unexpected finding line {line!r}"


def test_model_not_modified(audits):
    assert audits["dirty"] == audits["dirty_before"], "the audit left the project modified"
