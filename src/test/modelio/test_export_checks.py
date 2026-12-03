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


# Text that a single-byte platform charset (windows-1252 on Windows) cannot write, plus YAML-special characters
VALUE = 'Café – 東京 "quoted" KEY=a:b #not a comment \\ end'
VALUE_SNIPPET = str(HERE / "jython" / "tosca_export_value.py")


def _yaml_quoted(text):
    """The value as TOSCA Designer writes it (YamlFormatter.formatQuoted)."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


@pytest.fixture(scope="module")
def value_export(ss, modelio, work_dir):
    if "ToscaDesigner" not in modelio["started_modules"]:
        pytest.skip("the ToscaDesigner module is not started in the open project")
    out = work_dir / "tosca-checks" / "property-value.csar"
    out.parent.mkdir(parents=True, exist_ok=True)
    r = ss.call(VALUE_SNIPPET, timeout=180, out_file=str(out), value=VALUE)
    if "skipped" in r:
        pytest.skip(r["skipped"])
    r["out"] = out
    return r


def test_text_is_utf8(value_export):
    """Non-ASCII text survives the export: the topology file is UTF-8 and holds the value, YAML-quoted."""
    import zipfile
    r = value_export
    assert r["written"], "no CSAR written"
    with zipfile.ZipFile(r["out"]) as z:
        raw = z.read(f"_definitions/{r['topology']}.tosca")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        pytest.fail(f"{r['topology']}.tosca is not UTF-8 ({e}); bytes around it: {raw[max(0, e.start - 20):e.end + 20]!r}")
    assert f"{r['property']}: {_yaml_quoted(VALUE)}" in text, (
        f"{r['node']}.{r['property']} not written as {_yaml_quoted(VALUE)} in {r['topology']}.tosca")


def test_value_export_reports_no_yaml_problem(value_export):
    """The value does not break the YAML. Model problems of the project (e.g. an artifact without type) are
    reported too since 0.6.01, and are not this test's business: YAML problems name a file and a line."""
    yaml = [p for p in value_export["problems"] if ".tosca, line " in p]
    assert yaml == [], f"exportCsar reported: {yaml}"


def test_value_export_model_restored(value_export):
    assert value_export["restored"], "the temporary property value was not rolled back"
    assert value_export["dirty_after"] == value_export["dirty_before"], "the project was left modified"


# A topology name with a space and a '/' (a file name must not make folders), a node name YAML would misread unquoted
TOPOLOGY_NAME = "Face App/v2"
NODE_NAME = "Edge node: #1"
NAMES_SNIPPET = str(HERE / "jython" / "tosca_export_names.py")
TYPES_SNIPPET = str(HERE / "jython" / "tosca_csar_types.py")


@pytest.fixture(scope="module")
def names_export(ss, modelio, work_dir):
    if "ToscaDesigner" not in modelio["started_modules"]:
        pytest.skip("the ToscaDesigner module is not started in the open project")
    out = work_dir / "tosca-checks" / "awkward-names.csar"
    out.parent.mkdir(parents=True, exist_ok=True)
    r = ss.call(NAMES_SNIPPET, timeout=180, out_file=str(out), topology_name=TOPOLOGY_NAME, node_name=NODE_NAME)
    if "skipped" in r:
        pytest.skip(r["skipped"])
    r["files"] = ss.call(TYPES_SNIPPET, csar=str(out))["files"] if r["written"] else {}
    return r


def test_names_file_name_sanitized(names_export):
    """The topology's file is named after it with spaces and special characters replaced: no folder, no space."""
    assert "_definitions/Face_App_v2.tosca" in names_export["files"], sorted(names_export["files"])


def test_names_yaml_valid(names_export):
    """A node name with ': ' and '#' is quoted: every file parses, the node template keeps its name, and no YAML
    problem is reported."""
    bad = {f: e["error"] for f, e in names_export["files"].items() if e["error"]}
    assert not bad, bad
    templates = {n for e in names_export["files"].values() for n in e["node_templates"]}
    assert NODE_NAME in templates, sorted(templates)
    assert not [p for p in names_export["problems"] if ", line " in p], names_export["problems"]


def test_names_model_restored(names_export):
    assert names_export["restored"], "the temporary names were not rolled back"
    assert names_export["dirty_after"] == names_export["dirty_before"], "the project was left modified"
