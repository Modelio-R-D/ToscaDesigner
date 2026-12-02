# Export a CSAR from a model with a duplicate name, then undo: inside a transaction that is always rolled back,
# give the second <<TNodeTemplate>> of a topology template the name of the first one, export the owning
# <<ToscaModel>> package through the peer API (exportCsar), and report what it returned.
# Runs through ModelioAutoTest's ScriptServer client (its prelude gives PARAMS, result, session, project_service).
# PARAMS: out_file (the .csar to write)
# Result: {"topology", "duplicate", "problems" (exportCsar's return value), "written", "name_after",
#          "dirty_before", "dirty_after"} or {"skipped": reason}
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
    if len(nodes) >= 2:
        target = (topo, package, nodes[0], nodes[1])
        break

if target is None:
    result({"skipped": "no topology template with two node templates under a modifiable <<ToscaModel>> package"})
else:
    topo, package, first, second = target
    old_name = second.getName()
    out_file = PARAMS["out_file"]
    if os.path.exists(out_file):
        os.remove(out_file)
    t = session().createTransaction("temporary duplicate name (rolled back)")
    try:
        second.setName(first.getName())
        problems = [str(p) for p in peer.exportCsar(package, out_file)]
    finally:
        t.rollback()
        t.close()
    dirty_after_rollback = bool(project_service().isDirty())
    if dirty_after_rollback and not dirty_before:
        # Modelio flags the project as modified after a rollback although the model is restored: save, so the
        # test leaves the project as it found it (only the fragment's stamp changes)
        on_ui(lambda: project_service().saveProject(null_monitor()))
    result({"topology": topo.getName(), "duplicate": first.getName(), "problems": problems,
            "written": os.path.exists(out_file), "name_after": second.getName(), "old_name": old_name,
            "dirty_before": dirty_before, "dirty_after": bool(project_service().isDirty())})
