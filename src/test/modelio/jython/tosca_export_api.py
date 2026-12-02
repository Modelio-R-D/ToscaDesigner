# List the <<ToscaModel>> packages a user can export (modifiable ones) with their model browser path, and export
# each one to a CSAR through the peer API (IToscaDesignerPeerModule.exportCsar, 0.6.00+: no dialogs).
# The UI export test compares the CSAR the menu command writes with these.
# Runs through ModelioAutoTest's ScriptServer client (its prelude gives PARAMS, result, session, project_service).
# PARAMS: out_dir (folder Modelio can write; created if missing); export (optional, default true).
# Result: {"packages": [{"id", "name", "path", "file", "size", "error", "problems"}], "project", "dirty",
#          "module_version",
#          "has_export_api"}
import os, re
from java.lang import Throwable
from org.modelio.metamodel.uml.statik import Package

out_dir = PARAMS["out_dir"]
export = PARAMS.get("export", True)
gproject = project_service().getOpenedProject()
peer = Modelio.getInstance().getModuleService().getPeerModule("ToscaDesigner")
if peer is None:
    raise Exception("the ToscaDesigner module is not started in this project")
has_api = hasattr(peer, "exportCsar")

module_version = None
for part in gproject.getParts():
    if part.getId() == "ToscaDesigner" and part.getClass().getSimpleName() == "GModule":
        module_version = str(part.getVersion())


def browser_path(element):
    """Model browser labels: the fragment, then the owners down to the element."""
    chain = []
    o = element
    while o is not None:
        chain.insert(0, o.getName())
        o = o.getCompositionOwner()
    fragment = gproject.getFragment(element)
    return ([fragment.getId()] if fragment is not None else []) + chain


if not os.path.isdir(out_dir):
    os.makedirs(out_dir)
packages = []
for pkg in session().findByClass(Package):
    if not pkg.getStatus().isModifiable() or not pkg.isStereotyped("ToscaDesigner", "ToscaModel"):
        continue
    path = browser_path(pkg)
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", "-".join(path[-2:]))
    entry = {"id": pkg.getUuid(), "name": pkg.getName(), "path": path, "stem": stem, "file": None, "size": None,
             "error": None, "problems": None}
    if export and has_api:
        f = os.path.join(out_dir, stem + "-api.csar")
        try:
            problems = peer.exportCsar(pkg, f)      # a list since the YAML check; None before
            entry["file"], entry["size"] = f, os.path.getsize(f)
            entry["problems"] = [str(p) for p in problems] if problems is not None else None
        except (Exception, Throwable), ex:
            entry["error"] = str(ex)
    packages.append(entry)

result({"packages": packages, "project": gproject.getName(), "dirty": bool(project_service().isDirty()),
        "module_version": module_version, "has_export_api": has_api})
