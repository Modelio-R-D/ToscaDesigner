"""A new user's first TOSCA Designer project, from nothing, in a Modelio Open Source 5.4 that the test launches.

The test starts its own Modelio (own configuration, data and workspace folders, own ScriptServer port), so it runs
next to Modelio windows already open. Steps, in order (a step is skipped when an earlier one failed):

1. create a blank project, like File > New project (ModelioAutoTest's new_project recipe: a copy of a project that
   has ScriptServer serves as a throwaway bootstrap; the new project gets ScriptServer and is reopened for real);
2. install the TOSCA Designer module built in this repository (target/ToscaDesigner_*.jmdac): it starts and deploys
   its ToscaLibrary model component;
3. right-click the root package > TOSCA Designer > TOSCA Model: a <<ToscaModel>> package and its diagram;
4. right-click that package > TOSCA Designer > Topology Template > Topology Template Diagram;
5. three node templates from the diagram palette (SWT mouse events on the palette and canvas), named in place;
6. deploy the MyrtusNodeTypes model component (skipped when no .ramc is found);
7. type the node templates: ToscaLibrary's Compute, MYRTUS's MyrtusEdgeDevice and MyrtusSWComponent (through the
   module's proxy API: the UI sets the same <<MDAAssocDep>> link);
8. export the CSAR (peer API): no problem reported, TOSCA.meta, valid YAML, every node template type defined;
   then export it like a user (Windows): right-click the TOSCA model > TOSCA Designer > Export, answer the
   Save dialog, and get "Success";
9. close Modelio (saving) and reopen the project: the module starts and the model is unchanged.

Menu and palette labels are read in English or French. UI steps need the SWTBot jars ([ui] swtbot_lib).

    MAT_CONFIG=<ModelioAutoTest config with [ui] swtbot_lib> pytest src/test/modelio/test_blank_project.py -v

Demo video (Windows: ffmpeg on PATH or MAT_FFMPEG; see modelio_autotest.recording): with TD_VIDEO=<folder>, the
launched Modelio is maximized and recorded from step 1 to the menu export, each step captioned and followed by a
pause (TD_VIDEO_PAUSE seconds, 2.5), into <folder>/tosca-designer-blank-project.mp4. Only Modelio's windows are
recorded. In the video, context menus and the palette are driven with real mouse and keyboard input (the cursor
moves, menus open on screen, names are typed): the session must be unlocked (the test fails at once otherwise) and
nobody may use the mouse or keyboard meanwhile. Modelio is kept above other windows while recording, and a click is
refused when the cursor is not over Modelio. The Save dialog types the CSAR's full path: for a video to share, set
TD_BLANK_DIR outside your user folder, e.g. C:/Users/Public/ToscaDesignerDemo/blank-project.

Settings (environment), with their defaults:
    TD_MODELIO54            modelio.exe of Modelio Open Source 5.4 (config [modelio] executable, or usual places)
    TD_BLANK_PORT           ScriptServer port of the launched Modelio (9333; must be free)
    TD_BLANK_DIR            folder for its workspace, configuration and data (%LOCALAPPDATA%/ToscaDesignerTests/
                            blank-project; emptied at the start; keep it out of OneDrive)
    TD_SEED_PROJECT         a Modelio 5.4 project with ScriptServer, copied as the bootstrap (the smallest one found
                            in the config's workspace and ~/modelio/workspace)
    TD_SCRIPTSERVER_JMDAC   ScriptServer for the new project (the newest one in the seed's data/backups)
    TD_JMDAC                TOSCA Designer to install (the newest target/ToscaDesigner_*.jmdac)
    TD_NODETYPES_RAMC       MyrtusNodeTypes model component (MyrtusNodeTypes*/MyrtusNodeTypes_*.ramc in the same
                            workspaces)
    TD_KEEP_OPEN=1          leave the launched Modelio open at the end (to look at the result, or demo from it)
"""
import dataclasses
import os
import re
import shutil
import socket
import sys
import time
import zipfile
from pathlib import Path

import pytest

from modelio_autotest import launcher, native_dialogs, recipes
from modelio_autotest.scriptserver import ScriptServer

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
JY = HERE / "jython"
PROJECT = "TD_Blank"
MARKER = ".td-blank-project"        # only a folder holding this file is emptied

# English and French labels (src/main/conf/module*.properties)
TOSCA_DESIGNER = "TOSCA Designer"
TOSCA_MODEL = ("TOSCA Model", "Modèle TOSCA")
TOPOLOGY_GROUP = ("Topology Template", "Modèle de Topologie")
TOPOLOGY_DIAGRAM = ("Topology Template Diagram", "Diagramme de Modèle de Topologie")
NODE_TEMPLATE_TOOL = ("NodeTemplate", "Modèle de Nœud")
EXPORT = ("Export", "Exporter")
SUCCESS_TITLE = "Success"
PROBLEMS_TITLE = "CSAR file generated with problems"     # CsarFileGenerator.PROBLEMS_TITLE
VIDEO_NAME = "tosca-designer-blank-project"

# node template -> (node type, where it comes from)
# app: a MyrtusNodeTypes type with requirements (host, accelerator), whose links lost their role tags in the RAMC
NODES = {"web_server": ("Compute", "ToscaLibrary"), "edge_node": ("MyrtusEdgeDevice", "MyrtusNodeTypes"),
         "app": ("MyrtusSWComponent", "MyrtusNodeTypes")}


# --- settings --------------------------------------------------------------------------------------------------

def _workspaces(cfg):
    out = [Path(p) for p in (cfg.workspace, Path.home() / "modelio" / "workspace") if p]
    return [p for p in dict.fromkeys(out) if p.is_dir()]


def _modelio54(cfg):
    candidates = [os.environ.get("TD_MODELIO54"), cfg.executable if cfg.version == "5.4" else None,
                  Path.home() / "modelio" / "Modelio Open Source 5.4" / "modelio.exe",
                  Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Modelio Open Source 5.4" / "modelio.exe",
                  "/opt/modelio-open-source-5.4/modelio.sh"]
    return next((str(p) for p in candidates if p and Path(p).is_file()), None)


def _size(folder):
    return sum(f.stat().st_size for f in Path(folder).rglob("*") if f.is_file())


def _seed(cfg):
    if os.environ.get("TD_SEED_PROJECT"):
        return Path(os.environ["TD_SEED_PROJECT"])
    seeds = []
    for ws in _workspaces(cfg):
        for conf in ws.glob("*/project.conf"):
            text = conf.read_text(encoding="utf-8", errors="replace")
            if 'modelioVersion="5.4"' in text and '<module name="ScriptServer"' in text \
                    and list(conf.parent.glob("data/backups/modules/ScriptServer/*.jmdac")):
                seeds.append(conf.parent)
    return min(seeds, key=_size) if seeds else None


def _newest(paths):
    paths = [Path(p) for p in paths if Path(p).is_file()]
    return max(paths, key=lambda p: p.stat().st_mtime) if paths else None


def _port_free(port):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def _empty_dir(root):
    """Empty the test folder, refusing a non-empty folder that this test did not create."""
    if root.exists():
        if any(root.iterdir()) and not (root / MARKER).exists():
            pytest.fail(f"{root} is not empty and was not created by this test (no {MARKER}): set TD_BLANK_DIR")
        shutil.rmtree(root)
    root.mkdir(parents=True)
    (root / MARKER).write_text("created by ToscaDesigner/src/test/modelio/test_blank_project.py\n")


# --- the launched Modelio ----------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def blank(cfg, swtbot_lib):
    exe = _modelio54(cfg)
    if not exe:
        pytest.skip("Modelio Open Source 5.4 not found: set TD_MODELIO54")
    seed = _seed(cfg)
    if not seed or not (seed / "project.conf").is_file():
        pytest.skip("no Modelio 5.4 project with ScriptServer to use as the bootstrap: set TD_SEED_PROJECT")
    ss_jmdac = Path(os.environ["TD_SCRIPTSERVER_JMDAC"]) if os.environ.get("TD_SCRIPTSERVER_JMDAC") else \
        _newest(seed.glob("data/backups/modules/ScriptServer/*.jmdac"))
    if not ss_jmdac or not ss_jmdac.is_file():
        pytest.skip("no ScriptServer .jmdac for Modelio 5.4: set TD_SCRIPTSERVER_JMDAC")
    jmdac = Path(os.environ["TD_JMDAC"]) if os.environ.get("TD_JMDAC") else \
        _newest((REPO / "target").glob("ToscaDesigner_*.jmdac"))
    if not jmdac or not jmdac.is_file():
        pytest.skip("no TOSCA Designer .jmdac: build the module (mvn package) or set TD_JMDAC")
    ramc = Path(os.environ["TD_NODETYPES_RAMC"]) if os.environ.get("TD_NODETYPES_RAMC") else \
        _newest([r for ws in _workspaces(cfg) for r in ws.glob("MyrtusNodeTypes*/MyrtusNodeTypes_*.ramc")])

    if os.environ.get("TD_VIDEO"):     # the video drives menus and palette with real input: an unlocked screen
        from modelio_autotest.recording import keep_awake, session_locked
        if session_locked():
            pytest.fail("TD_VIDEO: the session is locked; real input (menus, palette) needs it unlocked")
        keep_awake()
    port = int(os.environ.get("TD_BLANK_PORT", "9333"))
    if not _port_free(port):
        pytest.fail(f"port {port} is in use (another Modelio?): close it or set TD_BLANK_PORT")
    local = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache")
    root = Path(os.environ.get("TD_BLANK_DIR") or local / "ToscaDesignerTests" / "blank-project")
    _empty_dir(root)
    (root / "ws").mkdir()
    run = dataclasses.replace(
        cfg, mode="launch", executable=exe, workspace=str(root / "ws"), project=PROJECT, version="5.4", port=port,
        timeout=max(cfg.timeout, 120), start_timeout=max(cfg.start_timeout, 300),
        extra_args=["-configuration", str(root / "conf"), "-data", str(root / "data"),
                    "-muser", "modelio", "-mpassword", "modelio"])
    state = {"cfg": run, "ss": ScriptServer(run.host, run.port, run.timeout), "root": root, "jmdac": jmdac,
             "ramc": ramc, "seed": seed, "ss_jmdac": ss_jmdac, "swtbot_lib": swtbot_lib, "done": set(),
             "info": None, "error": None}
    try:
        state["info"] = recipes.new_project(run, PROJECT, seed, ss_jmdac, log_dir=root)
    except Exception as e:      # reported by the first test, with the launcher log
        state["error"] = f"{type(e).__name__}: {e}"
    state["rec"] = None
    if os.environ.get("TD_VIDEO") and state["error"] is None:
        from modelio_autotest.recording import Recorder
        state["rec"] = Recorder(os.environ["TD_VIDEO"], VIDEO_NAME, pid=native_dialogs.modelio_pid(state["ss"]),
                                maximize=True, on_top=True)
        state["rec"].start()
    yield state
    end_video(state)
    if os.environ.get("TD_VIDEO"):
        from modelio_autotest.recording import keep_awake
        keep_awake(False)
    if os.environ.get("TD_KEEP_OPEN") != "1":
        launcher.stop(run, save=True)


# --- demo video (TD_VIDEO) ---------------------------------------------------------------------------------------

def show(blank, caption):
    """Caption the step about to run in the video, and give viewers time to read it."""
    if blank.get("rec"):
        blank["rec"].caption(caption)
        hold(blank)


def hold(blank, factor=1.0):
    """In the video, a pause to look at what the step did."""
    if blank.get("rec"):
        time.sleep(float(os.environ.get("TD_VIDEO_PAUSE", "2.5")) * factor)


def end_video(blank):
    """Stop recording and add the cards; the end card shows the exported CSAR (from the menu export, if done)."""
    rec = blank.get("rec")
    if not rec:
        return
    blank["rec"] = None
    rec.stop()
    lines = blank.get("video_end") or ["(the export was not reached)"]
    out = rec.finish(title="TOSCA Designer for Modelio 5.4",
                     subtitle="From a blank project to a CSAR: TOSCA model, topology, node templates, export",
                     end_lines=lines, note="Recorded from an automated UI test (ToscaDesigner/src/test/modelio)")
    print(f"\ndemo video: {out}")


def needs(blank, *steps):
    missing = [s for s in steps if s not in blank["done"]]
    if missing:
        pytest.skip(f"an earlier step failed: {', '.join(missing)}")


def ui(blank, snippet, **params):
    # in a video, menus and palette are driven with real input (the cursor moves, menus open on screen)
    if blank.get("rec") and snippet in ("swtbot_context_menu", "ui_palette_create"):
        params.setdefault("human", True)
    return blank["ss"].call(snippet, timeout=300, swtbot_lib=blank["swtbot_lib"], **params)


def menu_path(blank, path, wanted):
    """The context-menu labels to click under TOSCA Designer: each level matches one of its candidate labels."""
    tree = ui(blank, "swtbot_context_menu_list", path=path, root=TOSCA_DESIGNER, depth=len(wanted))
    labels, level = [TOSCA_DESIGNER], tree
    for candidates in wanted:
        names = [x for x in level if isinstance(x, str)] + [x[0] for x in level if isinstance(x, list)]
        hit = next((c for c in candidates if c in names), None)
        if hit is None:
            pytest.fail(f"none of {candidates} in the context menu of {'/'.join(path)} > {' > '.join(labels)}: "
                        f"{tree}")
        labels.append(hit)
        level = next((x[1] for x in level if isinstance(x, list) and x[0] == hit), [])
    return labels


def summary(blank):
    return blank["ss"].call(str(JY / "tosca_model_summary.py"))


# --- the steps ---------------------------------------------------------------------------------------------------

def test_01_blank_project_created(blank):
    log = blank["root"] / "launcher.log"
    assert blank["error"] is None, (f"creating {PROJECT} from the seed {blank['seed']} failed: {blank['error']}\n"
                                    f"(launcher log: {log}, Modelio console: {blank['root'] / 'modelio-console.log'})")
    info = blank["info"]
    assert info["project"] == PROJECT
    assert info["modelio_version"].startswith("5.4"), info["modelio_version"]
    assert set(info["started_modules"]) == {"ModelerModule", "ScriptServer"}, info["started_modules"]
    s = summary(blank)
    assert s["models"] == [], f"a blank project has no TOSCA model: {s['models']}"
    blank["root_path"] = s["root_path"]
    show(blank, f"1. A blank project in Modelio {info['modelio_version'][:3]}: {PROJECT}, with no TOSCA model yet")
    blank["done"].add("project")


def test_02_install_tosca_designer(blank):
    needs(blank, "project")
    show(blank, "2. Install the TOSCA Designer module: it brings the TOSCA normative types (ToscaLibrary)")
    ss = blank["ss"]
    r = ss.call("install_module", jmdac=str(blank["jmdac"]), timeout=300)
    assert r["status"] == "installed", r
    ss.call("save_project", timeout=120)
    info = ss.call("project_info")
    assert "ToscaDesigner" in info["started_modules"], f"not started after install: {info['started_modules']}"
    fragments = [p["id"] for p in info["parts"] if p["type"] == "GRamcFragment"]
    assert any(f.startswith("ToscaLibrary") for f in fragments), \
        f"the module did not deploy its ToscaLibrary model component: {fragments}"
    hold(blank)
    blank["done"].add("module")


def test_03_tosca_model_from_context_menu(blank):
    needs(blank, "module")
    path = blank["root_path"]
    menu = menu_path(blank, path, [TOSCA_MODEL])
    show(blank, f"3. Right-click the root package > {' > '.join(menu)}")
    r = ui(blank, "swtbot_context_menu", path=path, menu=menu, settle=2)
    assert r["selection"] == [path[-1]], f"the root package was not selected: {r['selection']}"
    models = summary(blank)["models"]
    assert len(models) == 1, f"expected one <<ToscaModel>> package: {models}"
    assert [d["stereotypes"] for d in models[0]["diagrams"]] == [["ToscaDiagram"]], models[0]["diagrams"]
    opened = [d["name"] for d in r.get("new_diagrams", [])]
    assert models[0]["diagrams"][0]["name"] in opened, f"the TOSCA model diagram was not opened: {opened}"
    blank["model"] = models[0]
    hold(blank)
    blank["done"].add("model")


def test_04_topology_template_from_context_menu(blank):
    needs(blank, "model")
    path = blank["model"]["path"]
    menu = menu_path(blank, path, [TOPOLOGY_GROUP, TOPOLOGY_DIAGRAM])
    show(blank, f"4. Right-click the TOSCA model > {' > '.join(menu)}")
    r = ui(blank, "swtbot_context_menu", path=path, menu=menu, settle=2)
    tops = summary(blank)["models"][0]["topologies"]
    assert len(tops) == 1, f"expected one <<TTopologyTemplate>> in {blank['model']['name']}: {tops}"
    assert [d["stereotypes"] for d in tops[0]["diagrams"]] == [["TopologyTemplateDiagram"]], tops[0]["diagrams"]
    opened = [d["name"] for d in r.get("new_diagrams", [])]
    assert tops[0]["diagrams"][0]["name"] in opened, f"the topology diagram was not opened: {opened}"
    blank["topology"] = tops[0]
    hold(blank)
    blank["done"].add("topology")


def test_05_node_templates_from_palette(blank):
    needs(blank, "topology")
    diagram = blank["topology"]["diagrams"][0]["name"]
    show(blank, f"5. Palette: Node Template, clicked in the diagram, {len(NODES)} times: {', '.join(NODES)}")
    for k, name in enumerate(NODES):
        r, errors = None, []
        for tool in NODE_TEMPLATE_TOOL:
            try:
                r = ui(blank, "ui_palette_create", diagram=diagram, tool=tool, at=[250 + 200 * k, 180], name=name)
                break
            except Exception as e:      # the other language's label
                errors.append(str(e).splitlines()[0])
        assert r is not None, f"no node template tool {NODE_TEMPLATE_TOOL} in the palette of {diagram}: {errors}"
        made = [(e["name"], e["stereotypes"]) for e in r["new_owned"]]
        assert made == [(name, ["TNodeTemplate"])], f"palette {r['active_tool']}: created {made}"
        assert [d["name"] for d in r["new_drawn"]] == [name], f"not drawn in {diagram}: {r['new_drawn']}"
        hold(blank, 0.5)
    nodes = [n["name"] for n in summary(blank)["models"][0]["topologies"][0]["nodes"]]
    assert sorted(nodes) == sorted(NODES), nodes
    blank["ss"].call("save_project", timeout=120)
    blank["done"].add("nodes")


def test_06_deploy_myrtus_node_types(blank):
    needs(blank, "module")
    if not blank["ramc"]:
        pytest.skip("no MyrtusNodeTypes .ramc found: set TD_NODETYPES_RAMC")
    show(blank, "6. Deploy the MyrtusNodeTypes model component: the MYRTUS node types (eu.myrtus)")
    r = blank["ss"].call(str(JY / "tosca_deploy_ramc.py"), ramc=str(blank["ramc"]), timeout=300)
    assert any(c.startswith("MyrtusNodeTypes ") for c in r["components"]), r["components"]
    hold(blank)
    blank["done"].add("ramc")


@pytest.mark.parametrize("node", list(NODES))
def test_07_type_node_template(blank, node):
    needs(blank, "nodes")
    node_type, source = NODES[node]
    if source == "MyrtusNodeTypes":
        needs(blank, "ramc")
    show(blank, f"7. Node type of {node}: {node_type} ({'TOSCA normative type' if source == 'ToscaLibrary' else 'MYRTUS'})")
    r = blank["ss"].call(str(JY / "tosca_set_node_type.py"), node=node, node_type=node_type, timeout=120)
    assert r["type_of_node"] == node_type, r
    blank["done"].add(f"typed:{node}")


@pytest.fixture(scope="module")
def export(blank):
    needs(blank, "nodes")
    out = blank["root"] / "export"
    r = blank["ss"].call(str(JY / "tosca_export_api.py"), out_dir=str(out), timeout=300)
    assert len(r["packages"]) == 1, r
    pkg = r["packages"][0]
    assert pkg["error"] is None, f"exportCsar failed: {pkg['error']}"
    types = blank["ss"].call(str(JY / "tosca_csar_types.py"), csar=pkg["file"])["files"]
    return {"package": pkg, "file": Path(pkg["file"]), "files": types}


def test_08_export_reports_no_problem(export):
    assert export["package"]["problems"] == [], export["package"]["problems"]


def test_08_export_content(export):
    with zipfile.ZipFile(export["file"]) as z:
        meta = z.read("TOSCA-Metadata/TOSCA.meta").decode("utf-8")
    assert re.search(r"^Entry-Definitions: \S", meta, re.M), meta
    bad = {f: e["error"] for f, e in export["files"].items() if e["error"]}
    assert not bad, f"definitions that are not valid YAML: {bad}"
    templates = {n: t for e in export["files"].values() for n, t in e["node_templates"].items()}
    assert sorted(templates) == sorted(NODES), f"node templates in the CSAR: {templates}"


def _resolves(export, node):
    """The node template's type is a node type the CSAR declares, or a TOSCA normative type."""
    declared = {t for e in export["files"].values() for t in e["node_types"]}
    templates = {n: t for e in export["files"].values() for n, t in e["node_templates"].items()}
    t = templates.get(node)
    assert t and (t in declared or re.fullmatch(r"tosca\.nodes\.[A-Z][\w.]*", t)), (
        f"{node}: type {t!r} is neither declared in the CSAR ({sorted(declared)}) nor a TOSCA normative type")


def test_08_myrtus_node_type_resolves(blank, export):
    needs(blank, "typed:edge_node")
    _resolves(export, "edge_node")


def test_08_tosca_library_node_type_resolves(blank, export):
    needs(blank, "typed:web_server")
    _resolves(export, "web_server")


def test_08_type_names(blank, export):
    """Types are referenced by their TOSCA names: ToscaLibrary's normative types as tosca.*, capitalized, and not
    re-declared in the CSAR; requirement definitions of the MyrtusNodeTypes types keep their capability and
    relationship (the model component lost the links' role tags)."""
    needs(blank, "typed:web_server")
    declared = {t for e in export["files"].values() for t in e["node_types"]}
    assert not [t for t in declared if t.startswith(("tosca.", "nodes."))], declared
    with zipfile.ZipFile(export["file"]) as z:
        text = {n: z.read(n).decode("utf-8") for n in z.namelist() if n.endswith(".tosca")}
    wrong = re.compile(r"^\s*-?\s*(type|capability|relationship|node|derived_from):"
                       r"\s*(\.|$|tosca\.(nodes|relationships)\.[a-z])")
    bad = [f"{n}: {line.strip()}" for n, t in text.items() for line in t.splitlines() if wrong.search(line)]
    assert not bad, "empty or wrong type references:\n" + "\n".join(bad)
    assert not [n for n, t in text.items() if "\r" in t], "CRLF in the exported files"


@pytest.mark.skipif(sys.platform != "win32" or not native_dialogs.supported(),
                    reason="the native Save dialog is answered on Windows only")
def test_08_export_from_menu(blank, export):
    """Export like a user: right-click the TOSCA model > TOSCA Designer > Export, the Save dialog, "Success" (no
    problem). The CSAR has the same entries as the peer API's."""
    needs(blank, "typed:web_server")
    path = blank["model"]["path"]
    menu = menu_path(blank, path, [EXPORT])
    target = blank["root"] / "export" / f"{PROJECT}-menu.csar"
    if target.exists():
        target.unlink()
    show(blank, f"8. Right-click the TOSCA model > {' > '.join(menu)}, then save the CSAR")
    pid = native_dialogs.modelio_pid(blank["ss"])
    with native_dialogs.SaveDialogAnswerer(pid, target, then_close_title=[SUCCESS_TITLE, PROBLEMS_TITLE],
                                           then_button="OK", timeout=120) as answerer:
        ui(blank, "swtbot_context_menu", path=path, menu=menu, out_file=str(target), wait=60, settle=1)
    assert answerer.code == 0, f"Save / Success dialogs: {answerer.outcome}\n  " + "\n  ".join(answerer.trace)
    assert answerer.closed_title == SUCCESS_TITLE, f"'{answerer.closed_title}' shown instead of '{SUCCESS_TITLE}'"
    assert target.is_file(), f"no CSAR written by the menu command at {target}"
    with zipfile.ZipFile(target) as z, zipfile.ZipFile(export["file"]) as api:
        assert sorted(z.namelist()) == sorted(api.namelist()), (z.namelist(), api.namelist())
        files = [n for n in z.namelist() if n.endswith(".tosca")]
    templates = {n: t for e in export["files"].values() for n, t in e["node_templates"].items()}
    blank["video_end"] = ([f"{target.name}: {len(files)} definitions files, no problem reported"]
                          + [f"{n}: {t}" for n, t in templates.items()])
    hold(blank)


def test_09_reopen_project(blank):
    end_video(blank)        # the video ends with the export: closing and reopening Modelio is not part of it
    needs(blank, "nodes")
    before = summary(blank)
    assert not before["dirty"], "the project has unsaved changes before closing"
    run = blank["cfg"]
    launcher.stop(run, save=True)
    launcher.start(run, log_dir=blank["root"])
    info = launcher.wait_ready(run)
    assert "ToscaDesigner" in info["started_modules"], f"not started after reopening: {info['started_modules']}"
    after = summary(blank)
    assert after["models"] == before["models"], "the TOSCA model changed after closing and reopening the project"
