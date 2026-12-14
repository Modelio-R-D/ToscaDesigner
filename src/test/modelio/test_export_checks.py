"""TOSCA Designer reports generated files that are not valid YAML, in a running Modelio (any OS, no UI).

A duplicate name in a topology (here two node templates) becomes a duplicate YAML key, which orchestrators
reject or silently resolve by dropping elements. exportCsar must still write the CSAR and return the problem,
with the file and line. The model change is made in a transaction that is always rolled back.

    MAT_PORT=9222 MAT_PROJECT="MYRTUS Face Application" pytest src/test/modelio/test_export_checks.py -v
"""
import zipfile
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


# Deployment artifact files: the model names them, whoever deploys the CSAR provides them. Files that belong in the
# CSAR get an empty placeholder; files on the host are only listed. Both are "to complete", not problems.
ARTIFACT_FILES = {
    "winery_style": "/servicetemplates/ns/ST/files/proxy/nginx.conf",   # in the CSAR (Winery layout)
    "relative": "files/app.conf",                                         # relative to _definitions/
    "relative_again": "files/app.conf",                                   # same file: one placeholder
    "on_host": "/home/someone/cert/fullchain.pem",                        # on the target host
    "by_url": "https://example.org/app.tgz",                              # fetched at deployment
}
PLACEHOLDERS_SNIPPET = str(HERE / "jython" / "tosca_export_placeholders.py")


@pytest.fixture(scope="module")
def placeholders_export(ss, modelio, work_dir):
    import json
    if "ToscaDesigner" not in modelio["started_modules"]:
        pytest.skip("the ToscaDesigner module is not started in the open project")
    out = work_dir / "tosca-checks" / "deployment-placeholders.csar"
    out.parent.mkdir(parents=True, exist_ok=True)
    r = ss.call(PLACEHOLDERS_SNIPPET, timeout=180, out_file=str(out), files=json.dumps(ARTIFACT_FILES))
    if "skipped" in r:
        pytest.skip(r["skipped"])
    return r


def test_placeholders_written(placeholders_export):
    """Each file that belongs in the CSAR is in it, empty, once."""
    entries = placeholders_export["entries"]
    for entry in ("servicetemplates/ns/ST/files/proxy/nginx.conf", "_definitions/files/app.conf"):
        assert entries.get(entry) == 0, f"no empty placeholder {entry}: {sorted(entries)}"
    assert not [e for e in entries if "someone" in e or "example.org" in e], sorted(entries)


def test_placeholders_listed_to_complete(placeholders_export):
    """The placeholders and the host's files are listed to complete before deployment; URLs are not."""
    lines = placeholders_export["to_complete"]
    assert any("placeholder servicetemplates/ns/ST/files/proxy/nginx.conf" in l and "'winery_style'" in l
               for l in lines), lines
    assert sum("placeholder _definitions/files/app.conf" in l for l in lines) == 2, lines
    assert any("host provides /home/someone/cert/fullchain.pem" in l for l in lines), lines
    assert not [l for l in lines if "example.org" in l], lines


def test_placeholders_are_not_problems(placeholders_export):
    """Files to provide are deployment information, not model problems."""
    assert not [p for p in placeholders_export["problems"] if "placeholder" in p or "provides" in p], \
        placeholders_export["problems"]


def test_placeholders_model_restored(placeholders_export):
    assert placeholders_export["restored"], "the temporary deployment artifacts were not rolled back"
    assert placeholders_export["dirty_after"] == placeholders_export["dirty_before"], "the project was left modified"


# Mistakes a first-time user made in the HiPEAC dry run (Dec 2026), which 0.6.02 reports (see the snippet)
MISTAKES_SNIPPET = str(HERE / "jython" / "tosca_export_mistakes.py")


@pytest.fixture(scope="module")
def mistakes_export(ss, modelio, work_dir):
    if "ToscaDesigner" not in modelio["started_modules"]:
        pytest.skip("the ToscaDesigner module is not started in the open project")
    out = work_dir / "tosca-checks" / "mistakes.csar"
    out.parent.mkdir(parents=True, exist_ok=True)
    r = ss.call(MISTAKES_SNIPPET, timeout=180, out_file=str(out))
    if "skipped" in r:
        pytest.skip(r["skipped"])
    r["entries"] = zipfile.ZipFile(out).namelist() if out.is_file() else []
    return r


def test_misplaced_policy_reported(mistakes_export):
    """A policy outside the Policies box is not exported: say so, and how to fix it."""
    assert any(f"policy '{mistakes_export['policy']}'" in p and "not exported" in p
               for p in mistakes_export["problems"]), mistakes_export["problems"]


def test_two_hosts_reported(mistakes_export):
    """A HostedOn link to a second node makes the node template hosted twice: reported, not left as is."""
    assert any(f"node template '{mistakes_export['hosted']}' is hosted on" in p
               for p in mistakes_export["problems"]), mistakes_export["problems"]


def test_value_with_space_reported(mistakes_export):
    if mistakes_export["value"] is None:
        pytest.skip("no property or metadata value in the topology")
    owner, name = mistakes_export["value"]
    assert any(f"node template '{owner}'" in p and f"'{name}'" in p and "starts or ends with a space" in p
               for p in mistakes_export["problems"]), mistakes_export["problems"]


def test_no_empty_folders(mistakes_export):
    """Empty nodetypes/ and servicetemplates/ folders looked like missing content to first-time users."""
    folders = [e for e in mistakes_export["entries"] if e.endswith("/")]
    assert set(folders) <= {"_definitions/", "TOSCA-Metadata/"}, folders


def test_mistakes_model_restored(mistakes_export):
    assert mistakes_export["dirty_after"] == mistakes_export["dirty_before"], "the project was left modified"
