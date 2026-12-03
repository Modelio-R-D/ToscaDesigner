# Export a CSAR from a model with awkward names, then undo: inside a transaction that is always rolled back, rename
# a topology template (PARAMS topology_name, e.g. with a space and a '/') and its first <<TNodeTemplate>> (PARAMS
# node_name, e.g. with ': ' and '#', which YAML reads as syntax when unquoted), export the owning <<ToscaModel>>
# package through the peer API (exportCsar), and report what it returned.
# Runs through ModelioAutoTest's ScriptServer client (its prelude gives PARAMS, result, session, project_service).
# PARAMS: out_file (the .csar to write), topology_name, node_name
# Result: {"problems", "written", "restored", "dirty_before", "dirty_after"} or {"skipped": reason}
import os
from org.modelio.metamodel.uml.statik import Class

peer = Modelio.getInstance().getModuleService().getPeerModule("ToscaDesigner")
dirty_before = bool(project_service().isDirty())
target = None
for topo in session().findByClass(Class):
    if not topo.getStatus().isModifiable() or not topo.isStereotyped("ToscaDesigner", "TTopologyTemplate"):
        continue
    package = topo.getOwner()
    if package is None or not package.isStereotyped("ToscaDesigner", "ToscaModel"):
        continue
    nodes = [e for e in topo.getOwnedElement() if e.isStereotyped("ToscaDesigner", "TNodeTemplate")]
    if nodes:
        target = (topo, package, nodes[0])
        break

if target is None:
    result({"skipped": "no topology template with a node template under a modifiable <<ToscaModel>> package"})
else:
    topo, package, node = target
    old = (topo.getName(), node.getName())
    out_file = PARAMS["out_file"]
    if os.path.exists(out_file):
        os.remove(out_file)
    t = session().createTransaction("temporary names (rolled back)")
    try:
        topo.setName(PARAMS["topology_name"])
        node.setName(PARAMS["node_name"])
        problems = [str(p) for p in peer.exportCsar(package, out_file)]
    finally:
        t.rollback()
        t.close()
    if bool(project_service().isDirty()) and not dirty_before:
        # Modelio flags the project as modified after a rollback although the model is restored (see
        # tosca_export_duplicate.py): save, so the test leaves the project as it found it
        on_ui(lambda: project_service().saveProject(null_monitor()))
    result({"problems": problems, "written": os.path.exists(out_file),
            "restored": (topo.getName(), node.getName()) == old,
            "dirty_before": dirty_before, "dirty_after": bool(project_service().isDirty())})
