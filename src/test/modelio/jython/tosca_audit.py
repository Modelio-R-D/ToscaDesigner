# Audit every modifiable <<ToscaModel>> package of the open project through the peer API
# (IToscaDesignerPeerModule.auditTopology, 0.6.01+), writing one HTML report each. The model is only read.
# Runs through ModelioAutoTest's ScriptServer client (its prelude gives PARAMS, result, session, project_service).
# PARAMS: out_dir (folder Modelio can write; created if missing).
# Result: {"has_api", "dirty", "packages": [{"name", "file", "size", "findings", "error"}]}
import os, re
from java.lang import Throwable
from org.modelio.metamodel.uml.statik import Package

out_dir = PARAMS["out_dir"]
peer = Modelio.getInstance().getModuleService().getPeerModule("ToscaDesigner")
if peer is None:
    raise Exception("the ToscaDesigner module is not started in this project")
has_api = hasattr(peer, "auditTopology")
if not os.path.isdir(out_dir):
    os.makedirs(out_dir)

packages = []
if has_api:
    for pkg in session().findByClass(Package):
        if not pkg.getStatus().isModifiable() or not pkg.isStereotyped("ToscaDesigner", "ToscaModel"):
            continue
        f = os.path.join(out_dir, re.sub(r"[^A-Za-z0-9._-]+", "_", pkg.getName()) + "_audit.html")
        entry = {"name": pkg.getName(), "file": f, "size": None, "findings": None, "error": None}
        try:
            entry["findings"] = [unicode(line) for line in peer.auditTopology(pkg, f)]
            entry["size"] = os.path.getsize(f)
        except (Exception, Throwable), ex:
            entry["error"] = unicode(ex)
        packages.append(entry)

result({"has_api": has_api, "dirty": bool(project_service().isDirty()), "packages": packages})
