# Export a CSAR after three modelling mistakes that a first-time user made (HiPEAC dry run, Dec 2026), then undo:
# inside a transaction that is always rolled back, on the first topology template with three node templates
# under a modifiable <<ToscaModel>> package:
# - a policy created next to the Policies box instead of in it (not exported);
# - a second HostedOn link from the first node template, to another node template (hosted on two nodes);
# - a property or metadata value typed with a leading space (exported as typed).
# Runs through ModelioAutoTest's ScriptServer client (its prelude gives PARAMS, result, session, project_service).
# PARAMS: out_file (the .csar to write)
# Result: {"topology", "policy", "hosted", "value" (owner, name; None if no value to change), "problems",
#          "written", "dirty_before", "dirty_after"} or {"skipped": reason}
import os
from org.modelio.metamodel.uml.statik import Class

peer = Modelio.getInstance().getModuleService().getPeerModule("ToscaDesigner")
loader = peer.getClass().getClassLoader()
STD = "fr.softeam.toscadesigner.api.tosca.standard."
TPolicy = loader.loadClass(STD + "class_.TPolicy")
TRelationshipTemplate = loader.loadClass(STD + "association.TRelationshipTemplate")
TRelationshipType = loader.loadClass(STD + "class_.TRelationshipType")

def st(e, name):
    return any(s.getName() == name for s in e.getExtension())

dirty_before = bool(project_service().isDirty())
classes = list(session().findByClass(Class))
hosted_on = [c for c in classes if c.getName().lower() == "hostedon" and st(c, "TRelationshipType")]
target = None
for topo in classes:
    if not topo.getStatus().isModifiable() or not st(topo, "TTopologyTemplate"):
        continue
    package = topo.getOwner()
    if package is None or not package.isStereotyped("ToscaDesigner", "ToscaModel"):
        continue
    nodes = [e for e in topo.getOwnedElement() if st(e, "TNodeTemplate")]
    if len(nodes) >= 3:
        target = (topo, package, nodes)
        break

if target is None or not hosted_on:
    result({"skipped": "no topology template with three node templates under a modifiable <<ToscaModel>> "
                       "package, or no hostedOn relationship type"})
else:
    topo, package, nodes = target
    out_file = PARAMS["out_file"]
    if os.path.exists(out_file):
        os.remove(out_file)
    model = session().getModel()
    value = None
    t = session().createTransaction("temporary modelling mistakes (rolled back)")
    try:
        policy = TPolicy.create(session()).getElement()
        policy.setOwner(topo)
        policy.setName("misplaced_policy")
        source = nodes[0]
        for i, other in enumerate(nodes[1:3]):
            link = model.createAssociation(source, other, "")
            link.setName("mistake_host_%d" % i)
            link.addStereotype("ToscaDesigner", "TRelationshipTemplate")
            TRelationshipTemplate.safeInstantiate(link).setRelationshipType(
                TRelationshipType.safeInstantiate(hosted_on[0]))
        for n in nodes:
            attributes = [a for a in n.getOwnedAttribute() if st(a, "TPropertyDef") or st(a, "Metadata")]
            if attributes:
                attributes[0].setValue(" " + (attributes[0].getValue() or "x"))
                value = (n.getName(), attributes[0].getName())
                break
        problems = [str(p) for p in peer.exportCsar(package, out_file)]
    finally:
        t.rollback()
        t.close()
    if bool(project_service().isDirty()) and not dirty_before:
        on_ui(lambda: project_service().saveProject(null_monitor()))
    result({"topology": topo.getName(), "policy": "misplaced_policy", "hosted": source.getName(), "value": value,
            "problems": problems, "written": os.path.exists(out_file), "dirty_before": dirty_before,
            "dirty_after": bool(project_service().isDirty())})
