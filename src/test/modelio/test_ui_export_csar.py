"""TOSCA Designer CSAR export done like a user, in a running Modelio (Windows): for every <<ToscaModel>> package of
the open project, click it in the model browser, right-click > TOSCA Designer > Export, type the file name in the
native Save dialog, press Save, then OK in the "Success" message. Real clicks through SWTBot (ModelioAutoTest's
swtbot_context_menu snippet); the native dialog is answered from outside (modelio_autotest.native_dialogs).

Oracles: Modelio had the package selected when the menu opened; the file is written; no dialog is left open; the
CSAR has the TOSCA metadata and valid YAML definitions; the module warns (instead of "Success") exactly when the
peer API reports problems; the CSAR is identical, entry by entry, to the one the peer API writes for the same
package (exportCsar, 0.6.00+); the project is not modified.

    MAT_CONFIG=<ModelioAutoTest config with [ui] swtbot_lib> MAT_PORT=9222 MAT_PROJECT="MYRTUS Face Application" \
        pytest src/test/modelio/test_ui_export_csar.py -v
"""
import shutil
import sys
import zipfile
from pathlib import Path

import pytest

from modelio_autotest import generated_files as gf
from modelio_autotest import native_dialogs

HERE = Path(__file__).resolve().parent
API_SNIPPET = str(HERE / "jython" / "tosca_export_api.py")
EXPORT_LABELS = ("Export", "Exporter")      # English, French (src/main/conf/module*.properties)
SUCCESS_TITLE = "Success"
PROBLEMS_TITLE = "CSAR file generated with problems"     # CsarFileGenerator.PROBLEMS_TITLE

pytestmark = pytest.mark.skipif(sys.platform != "win32" or not native_dialogs.supported(),
                                reason="the native Save dialog is answered on Windows only")


@pytest.fixture(scope="module")
def exports(ss, cfg, modelio, swtbot_lib, work_dir):
    if "ToscaDesigner" not in modelio["started_modules"]:
        pytest.skip("the ToscaDesigner module is not started in the open project")
    out = work_dir / "tosca-ui-export" / f"port{cfg.port}"
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*.csar"):
        f.unlink()
    for d in out.glob("*.unpacked"):
        shutil.rmtree(d)
    dirty_before = ss.call("result(bool(project_service().isDirty()))\n")
    api = ss.call(API_SNIPPET, timeout=180, out_dir=str(out))
    if not api["packages"]:
        pytest.skip(f"no modifiable <<ToscaModel>> package in {api['project']}")
    pid = native_dialogs.modelio_pid(ss)

    # the export command's label depends on Modelio's language: read it from the submenu
    first = api["packages"][0]
    submenu = ss.call("swtbot_context_menu_list", timeout=180, swtbot_lib=swtbot_lib, path=first["path"],
                      root="TOSCA Designer", depth=0)
    labels = [l for l in EXPORT_LABELS if l in submenu]
    if not labels:
        pytest.fail(f"no {EXPORT_LABELS} entry under TOSCA Designer in the context menu of "
                    f"{'/'.join(first['path'])}: {submenu}")

    runs = []
    for pkg in api["packages"]:
        target = out / f"{pkg['stem']}-ui.csar"
        with native_dialogs.SaveDialogAnswerer(pid, target, then_close_title=[SUCCESS_TITLE, PROBLEMS_TITLE],
                                               then_button="OK", timeout=120) as answerer:
            ui = ss.call("swtbot_context_menu", timeout=300, swtbot_lib=swtbot_lib, path=pkg["path"],
                         menu=["TOSCA Designer", labels[0]], out_file=str(target), wait=60, settle=1)
        runs.append({"package": pkg, "ui": ui, "file": target, "dialog": answerer.outcome,
                     "closed_title": answerer.closed_title,
                     "dialog_code": answerer.code, "dialog_trace": answerer.trace})
    dirty_after = ss.call("result(bool(project_service().isDirty()))\n")
    return {"api": api, "runs": runs, "out": out, "dirty_before": dirty_before, "dirty_after": dirty_after}


def _label(run):
    return "/".join(run["package"]["path"])


def test_package_selected_when_menu_opened(exports):
    wrong = [f"{_label(r)}: {r['ui']['selection']}" for r in exports["runs"]
             if r["ui"]["selection"] != [r["package"]["name"]]]
    assert not wrong, "Modelio's selection was not the clicked package:\n" + "\n".join(wrong)


def test_dialogs_answered(exports):
    bad = [f"{_label(r)}: {r['dialog']}\n  " + "\n  ".join(r["dialog_trace"]) for r in exports["runs"]
           if r["dialog_code"] != 0]
    bad += [f"{_label(r)}: still open after the export: {r['ui']['new_windows']}" for r in exports["runs"]
            if r["ui"]["new_windows"]]
    assert not bad, "Save / Success dialogs:\n" + "\n".join(bad)


def test_warning_matches_problems(exports):
    """The menu command shows the problems warning exactly when exportCsar reports problems (YAML check)."""
    if all(r["package"]["problems"] is None for r in exports["runs"]):
        pytest.skip(f"ToscaDesigner {exports['api']['module_version']} does not report problems")
    wrong = []
    for r in exports["runs"]:
        expected = PROBLEMS_TITLE if r["package"]["problems"] else SUCCESS_TITLE
        if r["closed_title"] != expected:
            wrong.append(f"{_label(r)}: '{r['closed_title']}' shown, '{expected}' expected "
                         f"(API problems: {r['package']['problems']})")
    assert not wrong, "\n".join(wrong)


def test_csar_written(exports):
    missing = [f"{_label(r)}: {r['file']}\n  " + "\n  ".join(r["ui"]["trace"]) for r in exports["runs"]
               if not r["file"].is_file()]
    assert not missing, "no CSAR written by the menu command:\n" + "\n".join(missing)


def test_csar_content(exports, cfg):
    """TOSCA-Metadata/TOSCA.meta and at least one definitions file, every .tosca / .yaml entry valid YAML."""
    problems, to_check = [], []
    for r in exports["runs"]:
        if not r["file"].is_file():
            continue
        with zipfile.ZipFile(r["file"]) as z:
            names = [n for n in z.namelist() if not n.endswith("/")]
            if "TOSCA-Metadata/TOSCA.meta" not in names:
                problems.append(f"{_label(r)}: no TOSCA-Metadata/TOSCA.meta ({names})")
            yaml_entries = [n for n in names if n.endswith((".tosca", ".yaml", ".yml"))]
            if not yaml_entries:
                problems.append(f"{_label(r)}: no definitions file ({names})")
            unpacked = exports["out"] / (r["file"].stem + ".unpacked")
            for n in yaml_entries:
                z.extract(n, unpacked)
                to_check.append(unpacked / n)
    if to_check:
        try:
            checked = gf.yaml_check(to_check, cfg.snakeyaml_jar)
        except RuntimeError as e:
            pytest.skip(str(e))
        problems += [f"{Path(p).relative_to(exports['out'])}: {err}" for p, err in checked.items() if err]
    assert not problems, "CSAR content:\n" + "\n".join(problems)


def test_same_as_api_export(exports):
    if not exports["api"]["has_export_api"]:
        pytest.skip(f"ToscaDesigner {exports['api']['module_version']} has no exportCsar peer API")
    diffs = []
    for r in exports["runs"]:
        api_file = r["package"]["file"]
        if r["package"]["error"] or not api_file:
            diffs.append(f"{_label(r)}: API export failed: {r['package']['error']}")
            continue
        if not r["file"].is_file():
            continue
        with zipfile.ZipFile(r["file"]) as ui, zipfile.ZipFile(api_file) as api:
            if ui.namelist() != api.namelist():
                diffs.append(f"{_label(r)}: entries differ: UI {ui.namelist()} / API {api.namelist()}")
                continue
            changed = [n for n in ui.namelist() if ui.read(n) != api.read(n)]
            if changed:
                diffs.append(f"{_label(r)}: entries with other content: {changed}")
    assert not diffs, (f"UI export differs from the API export (ToscaDesigner {exports['api']['module_version']}, "
                       f"files in {exports['out']}):\n" + "\n".join(diffs))


def test_export_is_read_only(exports):
    assert exports["dirty_after"] == exports["dirty_before"], "exporting modified the project"
