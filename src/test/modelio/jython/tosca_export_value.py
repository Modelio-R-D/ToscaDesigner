# Export a CSAR with a given property value, then undo: inside a transaction that is always rolled back, set the
# value of the first <<TPropertyDef>> attribute of a <<TNodeTemplate>> (in a topology template under a modifiable
# <<ToscaModel>> package), export the package through the peer API (exportCsar), and report where to find it.
# Runs through ModelioAutoTest's ScriptServer client (its prelude gives PARAMS, result, session, project_service).
# PARAMS: out_file (the .csar to write), value (the text to set)
# Result: {"topology", "node", "property", "problems", "written", "restored", "dirty_before", "dirty_after"}
#         or {"skipped": reason}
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
    for node in topo.getOwnedElement():
        if not node.isStereotyped("ToscaDesigner", "TNodeTemplate"):
            continue
        props = [a for a in node.getOwnedAttribute() if a.isStereotyped("ToscaDesigner", "TPropertyDef")]
        if props:
            target = (topo, package, node, props[0])
            break
    if target:
        break

if target is None:
    result({"skipped": "no node template with a TPropertyDef attribute under a modifiable <<ToscaModel>> package"})
else:
    topo, package, node, prop = target
    old_value = prop.getValue()
    out_file = PARAMS["out_file"]
    if os.path.exists(out_file):
        os.remove(out_file)
    t = session().createTransaction("temporary property value (rolled back)")
    try:
        prop.setValue(PARAMS["value"])
        problems = peer.exportCsar(package, out_file)
        problems = [str(p) for p in problems] if problems is not None else None
    finally:
        t.rollback()
        t.close()
    if bool(project_service().isDirty()) and not dirty_before:
        # Modelio flags the project as modified after a rollback although the model is restored: save
        on_ui(lambda: project_service().saveProject(null_monitor()))
    result({"topology": topo.getName(), "node": node.getName(), "property": prop.getName(), "problems": problems,
            "written": os.path.exists(out_file), "restored": prop.getValue() == old_value,
            "dirty_before": dirty_before, "dirty_after": bool(project_service().isDirty())})
