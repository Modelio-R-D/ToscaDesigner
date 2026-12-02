"""TOSCA Designer reports generated files that are not valid YAML, in a running Modelio (any OS, no UI).

A duplicate name in a topology (here two node templates) becomes a duplicate YAML key, which orchestrators
reject or silently resolve by dropping elements. exportCsar must still write the CSAR and return the problem,
with the file and line. The model change is made in a transaction that is always rolled back.

    MAT_PORT=9222 MAT_PROJECT="MYRTUS Face Application" pytest src/test/modelio/test_export_checks.py -v
"""
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SNIPPET = str(HERE / "jython" / "tosca_export_duplicate.py")


@pytest.fixture(scope="module")
def duplicate_export(ss, modelio, work_dir):
    if "ToscaDesigner" not in modelio["started_modules"]:
        pytest.skip("the ToscaDesigner module is not started in the open project")
    has_api = ss.call("result(hasattr(Modelio.getInstance().getModuleService().getPeerModule('ToscaDesigner'), "
                      "'exportCsar'))\n")
    if not has_api:
        pytest.skip("this ToscaDesigner has no exportCsar peer API")
    out = work_dir / "tosca-checks" / "duplicate-node-template.csar"
    out.parent.mkdir(parents=True, exist_ok=True)
    r = ss.call(SNIPPET, timeout=180, out_file=str(out))
    if "skipped" in r:
        pytest.skip(r["skipped"])
    return r


def test_duplicate_name_reported(duplicate_export):
    r = duplicate_export
    expected = f"found duplicate key {r['duplicate']}"
    assert r["problems"] is not None and any(expected in p for p in r["problems"]), (
        f"exportCsar did not report the duplicate node template {r['duplicate']!r} in {r['topology']}: "
        f"{r['problems']}")
    assert any(p.startswith(f"{r['topology']}.tosca, line ") for p in r["problems"]), \
        f"the problem does not name the file and line: {r['problems']}"


def test_csar_still_written(duplicate_export):
    assert duplicate_export["written"], "exportCsar did not write the CSAR when the YAML check found a problem"


def test_model_restored(duplicate_export):
    r = duplicate_export
    assert r["name_after"] == r["old_name"], "the temporary rename was not rolled back"
    assert r["dirty_after"] == r["dirty_before"], "the project was left modified"
