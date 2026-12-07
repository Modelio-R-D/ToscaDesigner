"""A new user's first TOSCA Designer project, from nothing, in a Modelio Open Source 5.4 that the test launches.

The test starts its own Modelio (own configuration, data and workspace folders, own ScriptServer port), so it runs
next to Modelio windows already open. Steps, in order (a step is skipped when an earlier one failed):

1. create a blank project, like File > New project (ModelioAutoTest's new_project recipe: a copy of a project that
   has ScriptServer serves as a throwaway bootstrap; the new project gets ScriptServer and is reopened for real);
2. install the TOSCA Designer module built in this repository (target/ToscaDesigner_*.jmdac): it starts and deploys
   its ToscaLibrary model component;
3. right-click the root package > TOSCA Designer > TOSCA Model: a <<ToscaModel>> package and its diagram;
   it also deploys the MyrtusNodeTypes model component (the MYRTUS node types), bundled in the module;
4. right-click that package > TOSCA Designer > Topology Template > Topology Template Diagram; the TOSCA model is
   expanded in the model browser;
5. three node templates from the diagram palette (SWT mouse events on the palette and canvas), named in place;
6. type the node templates in the TOSCA Properties view (Node Type row; in a video, Ctrl+Space and a double click
   in Modelio's chooser): MYRTUS's MyrtusEdgeDevice and MyrtusSWComponent, ToscaLibrary's Compute;
7. two relationship templates from the palette: click the source node template, then the target;
8. a property in two node templates, from the palette, clicked inside the node template and named in place;
9. in the TOSCA Properties view: the relationship templates' type (and a name); each property's Type, the node
   type's property definition (MyrtusSWComponent.docker_image, MyrtusEdgeDevice.protocol), and its value; then
   a modelled requirement on the named relationship template, as hand-made and Winery-imported models have:
   palette Requirements clicked in the source node template, Requirement clicked in that box and named, its Node
   and Relationship set in the TOSCA Properties view; the box lists it ("+host": the palette tool shows a
   container's content as a list);
10. export the CSAR (peer API): no problem reported, TOSCA.meta, valid YAML, every node template type defined, the
   relationships as requirements of their source node template, the property values; then export it like a user
   (Windows): right-click the TOSCA model > TOSCA Designer > Export, answer the Save dialog, and get "Success";
11. close Modelio (saving) and reopen the project: the module starts and the model is unchanged.

Modelio is launched in English (Eclipse -nl en; TD_LOCALE). Menu and palette labels are read in English or French. UI steps need the SWTBot jars ([ui] swtbot_lib).

    MAT_CONFIG=<ModelioAutoTest config with [ui] swtbot_lib> pytest src/test/modelio/test_blank_project.py -v

Demo video (Windows: ffmpeg on PATH or MAT_FFMPEG; see modelio_autotest.recording): with TD_VIDEO=<folder>, the
launched Modelio is maximized and recorded from step 1 to the menu export, each step captioned and followed by a
pause (TD_VIDEO_PAUSE seconds, 2.5), into <folder>/tosca-designer-blank-project.mp4. Only Modelio's windows are
recorded. In the video, context menus, the palette, the model browser and the TOSCA Properties view are driven
with real mouse and keyboard input (the cursor moves, menus open on screen, names are typed): the session must be unlocked (the test fails at once otherwise) and
nobody may use the mouse or keyboard meanwhile. Modelio is kept above other windows while recording, and a click is
refused when the cursor is not over Modelio. The Save dialog types the CSAR's full path: for a video to share, set
TD_BLANK_DIR outside your user folder, e.g. C:/Users/Public/ToscaDesignerDemo/blank-project.

Settings (environment), with their defaults:
    TD_MODELIO54            modelio.exe of Modelio Open Source 5.4 (config [modelio] executable, or usual places)
    TD_BLANK_PORT           ScriptServer port of the launched Modelio (9333; must be free)
    TD_BLANK_DIR            folder for its workspace, configuration and data (%LOCALAPPDATA%/ToscaDesignerTests/
                            blank-project; emptied at the start; keep it out of OneDrive)
    TD_SEED_PROJECT         a Modelio 5.4 project with ScriptServer, copied as the bootstrap (the empty project of
                            an earlier run, kept in %LOCALAPPDATA%/ToscaDesignerTests/seed-5.4; else the smallest
                            one found in the config's workspace and ~/modelio/workspace)
    TD_SCRIPTSERVER_JMDAC   ScriptServer for the new project (the newest one in the seed's data/backups)
    TD_JMDAC                TOSCA Designer to install (the newest target/ToscaDesigner_*.jmdac)
    TD_LOCALE               language of Modelio and of the module (en; fr; empty: the system's). Native Windows
                            dialogs, such as Save as, keep the language of Windows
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
RELATIONSHIP_TOOL = ("RelationshipTemplate", "Modèle de Relation")
PROPERTY_TOOL = ("Property (Node Template)", "Propriété (Modèle de Nœud)")
REQUIREMENTS_TOOL = ("Requirements (Node Template)", "Exigences (Modèle de Nœud)")
REQUIREMENT_TOOL = ("Requirement (Node Template)", "Exigence (Modèle de Nœud)")
REQUIREMENTS_BOX = "Requirements"     # the name the palette gives the container
REQUIREMENTS_W = 150                  # its width, widened after creation (the palette makes it 108 wide)
PROPERTIES_VIEW = "TOSCA Properties"
UNNAMED_END = "+<"
PROPERTY_TYPE_SHOWN = lambda owner, name: name    # how the Type row of a property reads once set                  # a relationship's end in the model browser: "+<no name>" / "+<pas de nom>"
EXPORT = ("Export", "Exporter")
SUCCESS_TITLE = "Success"
PROBLEMS_TITLE = "CSAR file generated with problems"     # CsarFileGenerator.PROBLEMS_TITLE
VIDEO_NAME = "tosca-designer-blank-project"

# node template -> (node type, where it comes from), drawn left to right in this order
# app: a MyrtusNodeTypes type with requirements (host, accelerator), whose links lost their role tags in the RAMC
NODES = {"edge_node": ("MyrtusEdgeDevice", "MyrtusNodeTypes"), "web_server": ("Compute", "ToscaLibrary"),
         "app": ("MyrtusSWComponent", "MyrtusNodeTypes")}
NODE_X = {name: 40 + 260 * k for k, name in enumerate(NODES)}       # left of each node template, in the diagram
NODE_Y, NODE_W = 180, 190       # widened after creation (the palette makes them 110 wide): no label ends in "..."
HEADER_DY, BODY_DY = 12, 55     # the name bar (clicked to draw links) and the inside of a node template

# relationship templates: (source, target, relationship type, name or None, requirement expected in the CSAR)
RELATIONS = [("app", "web_server", "hostedOn", "app_host", "host"),
             ("edge_node", "web_server", "connectsTo", None, None)]
# the relationship template that also gets a modelled requirement (TRequirement), as in Winery-imported models
MODELLED = RELATIONS[0]
# properties of the node types, created in a node template, typed with the node type's property definition and
# given a value: (node template, property, value, node type defining it). Its Type reads <node type>.<property>.
PROPERTIES = [("app", "docker_image", "myrtus/app:1.0", "MyrtusSWComponent"),
              ("edge_node", "protocol", "MQTT", "MyrtusEdgeDevice")]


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


def _seed_cache():
    """A neutral bootstrap kept between runs: the empty project of a previous run (ScriptServer, nothing else)."""
    local = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache")
    return local / "ToscaDesignerTests" / "seed-5.4" / PROJECT


def _seed(cfg):
    """The project copied as the bootstrap (it opens on screen for a moment). The cached empty project if there is
    one; else the smallest 5.4 project with ScriptServer in the workspaces, preferring one without TOSCA Designer."""
    if os.environ.get("TD_SEED_PROJECT"):
        return Path(os.environ["TD_SEED_PROJECT"])
    cache = _seed_cache()
    if (cache / "project.conf").is_file() and list(cache.glob("data/backups/modules/ScriptServer/*.jmdac")):
        return cache
    seeds = []
    for ws in _workspaces(cfg):
        for conf in ws.glob("*/project.conf"):
            text = conf.read_text(encoding="utf-8", errors="replace")
            if 'modelioVersion="5.4"' in text and '<module name="ScriptServer"' in text \
                    and list(conf.parent.glob("data/backups/modules/ScriptServer/*.jmdac")):
                seeds.append(('<module name="ToscaDesigner"' in text, _size(conf.parent), conf.parent))
    return min(seeds)[2] if seeds else None


def _newest(paths):
    paths = [Path(p) for p in paths if Path(p).is_file()]
    return max(paths, key=lambda p: p.stat().st_mtime) if paths else None


def _locale_args():
    """Eclipse's -nl: the language of Modelio and of the module (English by default, TD_LOCALE=fr for French,
    TD_LOCALE= for the system's). Native Windows dialogs (Save as) keep the language of Windows."""
    nl = os.environ.get("TD_LOCALE", "en")
    return ["-nl", nl] if nl else []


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


def _keep_seed(project):
    """Keep the new empty project (ScriptServer only, Modelio closed) as the bootstrap of the next runs."""
    cache = _seed_cache()
    if (cache / "project.conf").is_file():
        return
    shutil.rmtree(cache.parent, ignore_errors=True)
    shutil.copytree(project, cache)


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
                    "-muser", "modelio", "-mpassword", "modelio"] + _locale_args())
    state = {"cfg": run, "ss": ScriptServer(run.host, run.port, run.timeout), "root": root, "jmdac": jmdac,
             "seed": seed, "ss_jmdac": ss_jmdac, "swtbot_lib": swtbot_lib, "done": set(),
             "info": None, "error": None}
    try:
        recipes.new_project(run, PROJECT, seed, ss_jmdac, log_dir=root, reopen=False)
        _keep_seed(Path(run.workspace) / PROJECT)
        launcher.start(run, project=PROJECT, log_dir=root)
        state["info"] = launcher.wait_ready(run, project=PROJECT)
        recipes.close_welcome(state["ss"])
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
    if blank.get("rec") and snippet in ("swtbot_context_menu", "ui_palette_create", "ui_tree_expand",
                                        "ui_property_view_set"):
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


def palette(blank, tools, **params):
    """ui_palette_create with the tool's English or French label."""
    errors = []
    for tool in tools:
        try:
            return ui(blank, "ui_palette_create", diagram=blank["topology"]["diagrams"][0]["name"], tool=tool,
                      **params)
        except Exception as e:      # the other language's label
            errors.append(str(e).splitlines()[0])
    pytest.fail(f"no palette tool {tools}: {errors}")


def expand(blank, path):
    r = ui(blank, "ui_tree_expand", path=path)
    assert r["expanded"], f"{'/'.join(path)} not expanded: {r['trace']}"
    return r["children"]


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
    show(blank, "2. Install the TOSCA Designer module: it brings the TOSCA normative types and the MYRTUS node types")
    ss = blank["ss"]
    r = ss.call("install_module", jmdac=str(blank["jmdac"]), timeout=300)
    assert r["status"] == "installed", r
    ss.call("save_project", timeout=120)
    info = ss.call("project_info")
    assert "ToscaDesigner" in info["started_modules"], f"not started after install: {info['started_modules']}"
    fragments = [p["id"] for p in info["parts"] if p["type"] == "GRamcFragment"]
    for component in ("ToscaLibrary", "MyrtusNodeTypes"):
        assert any(f.startswith(component) for f in fragments), \
            f"the module did not deploy its {component} model component: {fragments}"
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
    hold(blank, 0.5)
    children = expand(blank, path)
    assert tops[0]["name"] in children, f"{tops[0]['name']} not under {path[-1]}: {children}"
    hold(blank)
    blank["done"].add("topology")


def test_05_node_templates_from_palette(blank):
    needs(blank, "topology")
    show(blank, f"5. Palette: Node Template, clicked in the diagram, {len(NODES)} times: {', '.join(NODES)}")
    for name in NODES:
        r = palette(blank, NODE_TEMPLATE_TOOL, at=[NODE_X[name], NODE_Y], name=name)
        made = [(e["name"], e["stereotypes"]) for e in r["new_owned"]]
        assert made == [(name, ["TNodeTemplate"])], f"palette {r['active_tool']}: created {made}"
        assert [d["name"] for d in r["new_drawn"]] == [name], f"not drawn: {r['new_drawn']}"
        # wide enough for its properties once typed ("+ docker_image : string"), which would otherwise be cut
        size = blank["ss"].call("diagram_node_size", diagram=blank["topology"]["diagrams"][0]["name"], element=name,
                                width=NODE_W)
        assert size["after"][2] == NODE_W, f"{name} not resized: {size}"
        hold(blank, 0.5)
    nodes = [n["name"] for n in summary(blank)["models"][0]["topologies"][0]["nodes"]]
    assert sorted(nodes) == sorted(NODES), nodes
    children = expand(blank, blank["topology"]["path"])
    assert set(NODES) <= set(children), f"node templates in the model browser: {children}"
    blank["ss"].call("save_project", timeout=120)
    hold(blank)
    blank["done"].add("nodes")


@pytest.mark.parametrize("node", list(NODES))
def test_06_type_node_template(blank, node):
    needs(blank, "nodes")
    """TOSCA Properties view of the node template: its Node Type, picked with Ctrl+Space in a video (the chooser
    lists all the node types of the project and of the model components)."""
    node_type, source = NODES[node]
    kind = "TOSCA normative type" if source == "ToscaLibrary" else "MYRTUS node type"
    show(blank, f"6. TOSCA Properties of {node}: Node Type, Ctrl+Space, {node_type} ({kind})")
    set_in_view(blank, blank["topology"]["path"] + [node], "Node Type", node_type, element=True, prefix="")
    r = blank["ss"].call(str(JY / "tosca_model_summary.py"))
    typed = {n["name"]: n.get("type") for n in r["models"][0]["topologies"][0]["nodes"]}
    assert typed.get(node) == node_type, f"{node} typed {typed.get(node)!r} in the model, not {node_type!r}"
    blank["ss"].call("save_project", timeout=120)
    hold(blank, 0.5)
    blank["done"].add(f"typed:{node}")


def _header(name):
    return [NODE_X[name] + NODE_W // 2, NODE_Y + HEADER_DY]


@pytest.mark.parametrize("relation", RELATIONS, ids=[f"{r[0]}-{r[1]}" for r in RELATIONS])
def test_07_relationship_from_palette(blank, relation):
    """Palette: Relationship Template, then a click on the source node template's name bar and one on the target's
    (Modelio's link tools take two clicks, not a drag): a <<TRelationshipTemplate>> association, drawn between them."""
    needs(blank, "nodes")
    source, target = relation[:2]
    show(blank, f"7. Palette: Relationship Template, click {source}, then {target}")
    r = palette(blank, RELATIONSHIP_TOOL, at=_header(source), to=_header(target))
    # GEF draws the link as one of its ends, so from/to may be reversed: the export checks the direction
    links = [sorted([d["from"], d["to"]]) for d in r["new_drawn"] if d.get("link") and "from" in d]
    assert links == [sorted([source, target])], f"palette {r['active_tool']}: drew {r['new_drawn']}\n{r['trace']}"
    hold(blank, 0.5)
    blank["done"].add(f"relation:{source}")


@pytest.mark.parametrize("prop", PROPERTIES, ids=[p[0] for p in PROPERTIES])
def test_08_property_from_palette(blank, prop):
    """Palette: Property (Node Template), clicked inside the node template, named after the node type's property."""
    needs(blank, "nodes")
    node, name = prop[:2]
    show(blank, f"8. Palette: Property, clicked in {node}, named {name}")
    r = palette(blank, PROPERTY_TOOL, at=[NODE_X[node] + NODE_W // 2, NODE_Y + BODY_DY], name=name)
    made = [(e["name"], e["owner"]) for e in r["new_owned"] if "TPropertyDef" in e["stereotypes"]]
    assert made == [(name, node)], f"palette {r['active_tool']}: created {r['new_owned']}\n{r['trace']}"
    blank["ss"].call("save_project", timeout=120)
    hold(blank, 0.5)
    blank["done"].add(f"property:{node}")


def set_in_view(blank, path, row, value, element=False, owner=None, shown=None, prefix=None):
    """Set a row of the TOSCA Properties view; `shown` is what the row then reads (default: `value`); `prefix` is
    typed before Ctrl+Space in a video ("": the chooser lists every element the row accepts)."""
    params = {k: v for k, v in (("owner", owner), ("prefix", prefix)) if v is not None}
    r = ui(blank, "ui_property_view_set", view=PROPERTIES_VIEW, path=path, row=row, value=value, element=element,
           **params)
    got = dict((k, v) for k, v in r["rows_after"])
    value = shown or value
    assert got.get(row) == value, f"{'/'.join(path)}: {row} is {got.get(row)!r}, not {value!r}\n{r['trace']}"


@pytest.mark.parametrize("relation", RELATIONS, ids=[f"{r[0]}-{r[1]}" for r in RELATIONS])
def test_09_relationship_in_properties_view(blank, relation):
    """TOSCA Properties view of the relationship (its end in the source node template): the type, picked with
    Ctrl+Space in a video, and a name."""
    source, target, rel_type, name = relation[:4]
    needs(blank, f"relation:{source}")
    path = blank["topology"]["path"] + [source, UNNAMED_END]
    show(blank, f"9. TOSCA Properties of the relationship {source} -> {target}: type {rel_type}"
                + (f", name {name}" if name else ""))
    set_in_view(blank, path, "Type", rel_type, element=True)
    if name:
        set_in_view(blank, path, "Name", name)
    blank["ss"].call("save_project", timeout=120)
    hold(blank, 0.5)
    blank["done"].add(f"relation-set:{source}")


@pytest.mark.parametrize("prop", PROPERTIES, ids=[p[0] for p in PROPERTIES])
def test_09_property_in_properties_view(blank, prop):
    """TOSCA Properties view of the property: its Type, the node type's property definition picked with Ctrl+Space
    in a video (<node type>.<property>), then its value."""
    node, name, value, defined_by = prop
    needs(blank, f"property:{node}")
    show(blank, f"9. TOSCA Properties of {node}'s {name}: Type, Ctrl+Space, {defined_by}.{name}; value {value}")
    path = blank["topology"]["path"] + [node, "+" + name]
    set_in_view(blank, path, "Type", name, element=True, owner=defined_by, shown=PROPERTY_TYPE_SHOWN(defined_by, name))
    set_in_view(blank, path, "Value", value)
    blank["ss"].call("save_project", timeout=120)
    hold(blank, 0.5)
    blank["done"].add(f"value:{node}")


def test_09_modelled_requirement(blank):
    """The source of the named relationship template also gets a modelled requirement (TRequirement) naming the
    same target and relationship template: the export must write that link once, not once per source."""
    source, target, _, name, requirement = MODELLED
    needs(blank, f"relation-set:{source}")
    diagram = blank["topology"]["diagrams"][0]["name"]
    # the Requirements box, from the palette, clicked in the free space at the bottom of the node template (the new
    # box's top left corner goes where the click is)
    nodes = blank["ss"].call("diagram_geometry", name=diagram)["nodes"]
    box = next(n for n in nodes if n["name"] == source and n["depth"] == 0)
    show(blank, f"9. Palette: Requirements, clicked in {source}; Requirement, clicked in that box")
    r = palette(blank, REQUIREMENTS_TOOL, at=[box["x"] + 10, box["y"] + box["h"] - 12], name=REQUIREMENTS_BOX)
    made = [(e["name"], e["owner"]) for e in r["new_owned"] if "RequirementsType" in e["stereotypes"]]
    assert made == [(REQUIREMENTS_BOX, source)], f"palette {r['active_tool']}: created {r['new_owned']}\n{r['trace']}"
    drawn = next(d for d in r["new_drawn"] if d["name"] == REQUIREMENTS_BOX)
    bx, by, bw, bh = drawn["bounds"]
    # wide enough for the new requirement's default name ("+Requirement"), which would otherwise be cut
    size = blank["ss"].call("diagram_node_size", diagram=diagram, element=REQUIREMENTS_BOX, width=REQUIREMENTS_W)
    assert size["after"][2] == REQUIREMENTS_W, f"{REQUIREMENTS_BOX} not resized: {size}"
    bw = REQUIREMENTS_W
    # a click in the middle of the box (near its bottom edge, the click falls on the node template)
    r = palette(blank, REQUIREMENT_TOOL, at=[bx + bw // 2, by + bh // 2])
    made = [e for e in r["new_owned"] if "TRequirement" in e["stereotypes"]]
    assert [e["owner"] for e in made] == [REQUIREMENTS_BOX], \
        f"palette {r['active_tool']}: created {r['new_owned']}\n{r['trace']}"
    blank["ss"].call("save_project", timeout=120)
    hold(blank, 0.5)
    # its name, target and relationship template, in the TOSCA Properties view (a requirement listed in the box
    # opens no in-place editor; Ctrl+Space lists the candidates)
    show(blank, f"9. TOSCA Properties of the requirement: Name {requirement}; Node, Ctrl+Space, {target}; "
                f"Relationship, Ctrl+Space, {name}")
    set_in_view(blank, blank["topology"]["path"] + [source, REQUIREMENTS_BOX, made[0]["name"]], "Name", requirement)
    path = blank["topology"]["path"] + [source, REQUIREMENTS_BOX, requirement]
    set_in_view(blank, path, "Node", target, element=True, prefix="")
    set_in_view(blank, path, "Relationship", name, element=True, prefix="")
    blank["ss"].call("save_project", timeout=120)
    hold(blank, 1.0)
    # the box lists the requirement ("+host"): the palette tool shows a container's content as a list
    shown = blank["ss"].call(str(JY / "tosca_box_display.py"), owner=source, stereotype="RequirementsType")["boxes"]
    assert shown, f"the Requirements box of {source} is in no diagram"
    for d in shown:
        assert d["CLASS_INNERVIEWMODE"] == "LIST" and d["CLASS_INNER_SHOWSTEREOTYPES"] == "ICON" \
            and d["listed"] == [requirement], f"{source}'s Requirements box: {d}"
    blank["done"].add("modelled-requirement")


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


def test_10_export_reports_no_problem(export):
    assert export["package"]["problems"] == [], export["package"]["problems"]


def test_10_export_content(export):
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


def test_10_myrtus_node_type_resolves(blank, export):
    needs(blank, "typed:edge_node")
    _resolves(export, "edge_node")


def test_10_tosca_library_node_type_resolves(blank, export):
    needs(blank, "typed:web_server")
    _resolves(export, "web_server")


def test_10_type_names(blank, export):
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


def test_10_relationships_as_requirements(blank, export):
    """A relationship template is exported as a requirement of its source node template (named after the node
    type's requirement definition with that relationship type), naming the target; a named one is also in
    relationship_templates, an unnamed one is not."""
    reqs = {n: r for e in export["files"].values() for n, r in e["requirements"].items()}
    rels = {n: t for e in export["files"].values() for n, t in e["relationship_templates"].items()}
    for source, target, rel_type, name, requirement in RELATIONS:
        needs(blank, f"relation-set:{source}")
        got = [(k, v) for r in reqs.get(source, []) for k, v in r.items()
               if isinstance(v, dict) and v.get("node") == target]
        assert len(got) == 1, f"{source}: no single requirement on {target}: {reqs.get(source)}"
        if requirement:
            assert got[0][0] == requirement, f"{source} -> {target}: requirement {got[0][0]}, not {requirement}"
        relationship = got[0][1].get("relationship", "")
        if name:
            assert relationship == name, f"{source} -> {target}: relationship {relationship!r}, not {name!r}"
            assert rel_type.lower() in (rels.get(name) or "").lower(), f"relationship_templates: {rels}"
        else:
            assert rel_type.lower() in relationship.lower(), f"{source} -> {target}: relationship {relationship!r}"
    assert set(rels) == {r[3] for r in RELATIONS if r[3]}, f"relationship_templates: {rels}"


def test_10_requirement_definition_nodes_packaged(blank, export):
    """Requirement definitions name their node type (node:), and the CSAR declares every node type named so: a
    parser resolves them (coenvl/tosca-parser, likely MIRTO's, fails on a requirement definition without node:
    whose capability no node type offers)."""
    needs(blank, "typed:app")
    declared = {t for e in export["files"].values() for t in e["node_types"]}
    with zipfile.ZipFile(export["file"]) as z:
        text = {n: z.read(n).decode("utf-8") for n in z.namelist() if n.endswith(".tosca")}
    sw = [t for n, t in text.items() if re.search(r"^  eu\.myrtus\.MyrtusSWComponent:", t, re.M)]
    assert sw and "node: eu.myrtus.MyrtusCompute" in sw[0], "MyrtusSWComponent's host requirement has no node:"
    named = {m for n, t in text.items() if "node_types:" in t
             for m in re.findall(r"^\s+node: (\S+)$", t, re.M)}
    missing = sorted(m for m in named if m not in declared and not m.startswith("tosca."))
    assert not missing, f"node types named by requirement definitions but not in the CSAR: {missing}"


def test_10_property_values(blank, export):
    props = {n: p for e in export["files"].values() for n, p in e["properties"].items()}
    for node, name, value, _ in PROPERTIES:
        needs(blank, f"value:{node}")
        assert (props.get(node) or {}).get(name) == value, f"{node}: properties {props.get(node)}"


@pytest.mark.skipif(sys.platform != "win32" or not native_dialogs.supported(),
                    reason="the native Save dialog is answered on Windows only")
def test_10_export_from_menu(blank, export):
    """Export like a user: right-click the TOSCA model > TOSCA Designer > Export, the Save dialog, "Success" (no
    problem). The CSAR has the same entries as the peer API's."""
    needs(blank, "typed:web_server")
    path = blank["model"]["path"]
    menu = menu_path(blank, path, [EXPORT])
    target = blank["root"] / "export" / f"{PROJECT}-menu.csar"
    if target.exists():
        target.unlink()
    show(blank, f"10. Right-click the TOSCA model > {' > '.join(menu)}, then save the CSAR")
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


def test_11_reopen_project(blank):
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
