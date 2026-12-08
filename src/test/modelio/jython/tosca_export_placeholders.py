# Export a CSAR from a model whose deployment artifacts name files, then undo: inside a transaction that is always
# rolled back, give the first <<TNodeTemplate>> of a topology template a <<TDeploymentArtifacts>> container with
# one artifact per given file, export the owning <<ToscaModel>> package through the peer API (exportCsarReport),
# and report what it returned and which entries the CSAR holds.
# Runs through ModelioAutoTest's ScriptServer client (its prelude gives PARAMS, result, session, project_service).
# PARAMS: out_file (the .csar to write), files (JSON object: artifact name -> file path)
# Result: {"node", "problems", "to_complete", "entries" (name -> size), "written", "restored", "dirty_before",
#          "dirty_after"} or {"skipped": reason}
import os, json, zipfile
from org.modelio.metamodel.uml.statik import Class

peer = Modelio.getInstance().getModuleService().getPeerModule("ToscaDesigner")
loader = peer.getClass().getClassLoader()
PKG = "fr.softeam.toscadesigner.api.tosca.standard.class_."
TNodeTemplate = loader.loadClass(PKG + "TNodeTemplate")
TDeploymentArtifact = loader.loadClass(PKG + "TDeploymentArtifact")
TDeploymentArtifacts = loader.loadClass(PKG + "TDeploymentArtifacts")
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
        target = (package, nodes[0])
        break

if not hasattr(peer, "exportCsarReport"):
    result({"skipped": "this ToscaDesigner has no exportCsarReport peer API"})
elif target is None:
    result({"skipped": "no topology template with a node template under a modifiable <<ToscaModel>> package"})
else:
    package, node = target
    owned_before = node.getOwnedElement().size()
    files = json.loads(PARAMS["files"])
    out_file = PARAMS["out_file"]
    if os.path.exists(out_file):
        os.remove(out_file)
    t = session().createTransaction("temporary deployment artifacts (rolled back)")
    try:
        model = session().getModel()
        holder = model.createClass("TestDeploymentArtifacts", node, "ToscaDesigner", "TDeploymentArtifacts")
        TNodeTemplate.safeInstantiate(node).setDeploymentArtifacts(TDeploymentArtifacts.safeInstantiate(holder))
        for name in sorted(files):
            artifact = model.createClass(name, holder, "ToscaDesigner", "TDeploymentArtifact")
            TDeploymentArtifact.safeInstantiate(artifact).setFile(files[name])
            TDeploymentArtifacts.safeInstantiate(holder).addDeploymentArtifact(
                TDeploymentArtifact.safeInstantiate(artifact))
        report = peer.exportCsarReport(package, out_file)
        problems = [unicode(p) for p in report.get("problems")]
        to_complete = [unicode(p) for p in report.get("toComplete")]
    finally:
        t.rollback()
        t.close()
    if bool(project_service().isDirty()) and not dirty_before:
        # Modelio flags the project as modified after a rollback although the model is restored: save, so the
        # test leaves the project as it found it (only the fragment's stamp changes)
        on_ui(lambda: project_service().saveProject(null_monitor()))
    entries = {}
    if os.path.exists(out_file):
        z = zipfile.ZipFile(out_file)
        for info in z.infolist():
            entries[info.filename] = info.file_size
        z.close()
    result({"node": node.getName(), "problems": problems, "to_complete": to_complete, "entries": entries,
            "written": os.path.exists(out_file), "restored": node.getOwnedElement().size() == owned_before,
            "dirty_before": dirty_before, "dirty_after": bool(project_service().isDirty())})
