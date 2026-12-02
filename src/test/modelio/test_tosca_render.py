"""TOSCA Designer regression in a running Modelio: render the CSAR definitions of the open project (read-only),
save them, YAML-check every file and compare them with a baseline.

Uses the ModelioAutoTest pytest plugin (fixtures cfg, modelio, ss) and its generated_files oracles; see README.md.
    MAT_PORT=9997 MAT_PROJECT=FaceApp_060_regress MAT_TOSCA_BASELINE=v0600-migrated pytest src/test/modelio -v
Options (environment): MAT_TOSCA_BASELINE (folder name under baselines/, or a path; none: no comparison),
MAT_TOSCA_VERSION ("1.3" or "2.0": force the generator's TOSCA version; default: what the module decides).
"""
import os
from pathlib import Path

import pytest

from modelio_autotest import generated_files as gf

HERE = Path(__file__).resolve().parent
SNIPPET = str(HERE / "jython" / "tosca_render.py")
DEFINITIONS_VERSION = {"1.3": "tosca_simple_yaml_1_3", "2.0": "tosca_2_0"}


@pytest.fixture(scope="module")
def rendered(ss, cfg, modelio, work_dir):
    if "ToscaDesigner" not in modelio["started_modules"]:
        pytest.skip("the ToscaDesigner module is not started in the open project")
    dirty_before = ss.call("result(bool(project_service().isDirty()))\n")
    requested = os.environ.get("MAT_TOSCA_VERSION", "")
    out = work_dir / "tosca-render" / f"port{cfg.port}{'-' + requested if requested else ''}"
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*.tosca"):
        f.unlink()
    params = {"out_dir": str(out)}
    if requested:
        params["tosca_version"] = requested
    info = ss.call(SNIPPET, timeout=120, **params)
    info.update(out=out, dirty_before=dirty_before, requested=requested)
    return info


def test_something_rendered(rendered):
    assert rendered["files"], (f"no TNodeType / TTopologyTemplate under a <<ToscaModel>> package in "
                               f"{rendered['project']}")


def test_render_is_read_only(rendered):
    assert rendered["dirty"] == rendered["dirty_before"], "rendering modified the project"


def test_no_render_errors(rendered):
    errors = [f"{f['package']}/{f['name']}: {f['error']}" for f in rendered["files"] if f["error"]]
    assert not errors, "render errors:\n" + "\n".join(errors)


def test_files_are_valid_yaml(rendered, cfg):
    try:
        checked = gf.yaml_check(sorted(rendered["out"].glob("*.tosca")), cfg.snakeyaml_jar)
    except RuntimeError as e:
        pytest.skip(str(e))
    invalid = [f"{Path(p).name}: {err}" for p, err in checked.items() if err]
    assert not invalid, f"invalid YAML (ToscaDesigner {rendered['module_version']}):\n" + "\n".join(invalid)


def test_definitions_version(rendered):
    """Every file declares the TOSCA version that was asked for (MAT_TOSCA_VERSION)."""
    if not rendered["requested"]:
        pytest.skip("MAT_TOSCA_VERSION not set")
    expected = f"tosca_definitions_version: {DEFINITIONS_VERSION[rendered['requested']]}"
    wrong = [p.name for p in rendered["out"].glob("*.tosca") if expected not in p.read_text(encoding="utf-8")]
    assert not wrong, f"files without '{expected}': {wrong}"


def test_matches_baseline(rendered, cfg):
    name = os.environ.get("MAT_TOSCA_BASELINE", "")
    if not name:
        pytest.skip("no baseline: set MAT_TOSCA_BASELINE (see baselines/README.md)")
    baseline = HERE / "baselines" / name if not Path(name).is_absolute() else Path(name)
    assert baseline.is_dir(), f"baseline folder not found: {baseline}"
    report = gf.compare(baseline, rendered["out"], "*.tosca", yaml_aware=True, snakeyaml_jar=cfg.snakeyaml_jar)
    lines = gf.problems(report)
    assert not lines, (f"output differs from {baseline.name} (ToscaDesigner {rendered['module_version']}, "
                       f"output in {rendered['out']}):\n" + "\n".join(lines))
