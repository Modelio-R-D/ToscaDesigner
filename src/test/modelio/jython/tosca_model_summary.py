# What a TOSCA Designer user has built in the open project: the root package and the modifiable <<ToscaModel>>
# packages, with their model browser paths, diagrams, topology templates and node templates (with their node type).
# Read-only. Runs through ModelioAutoTest's ScriptServer client (its prelude gives result, session, project_service).
# Result: {"project", "root_path", "dirty", "models": [{"name", "path", "diagrams": [{"name", "stereotypes"}],
#          "topologies": [{"name", "path", "diagrams", "nodes": [{"name", "type", "namespace"}]}]}]}
from java.lang import Throwable
from org.modelio.metamodel.uml.statik import Class, Package

gproject = project_service().getOpenedProject()
peer = Modelio.getInstance().getModuleService().getPeerModule("ToscaDesigner")
TNodeTemplate = peer.getClass().getClassLoader().loadClass(
    "fr.softeam.toscadesigner.api.tosca.standard.class_.TNodeTemplate") if peer is not None else None


def browser_path(element):
    """Model browser labels: the fragment, then the owners down to the element."""
    chain = []
    o = element
    while o is not None:
        chain.insert(0, o.getName())
        o = o.getCompositionOwner()
    fragment = gproject.getFragment(element)
    return ([fragment.getId()] if fragment is not None else []) + chain


def diagrams(element):
    return [{"name": d.getName(), "stereotypes": [s.getName() for s in d.getExtension()]}
            for d in element.getProduct()]


def node(c):
    out = {"name": c.getName(), "type": None, "namespace": None}
    if TNodeTemplate is not None:
        try:
            t = TNodeTemplate.safeInstantiate(c).getNodeType()
            if t is not None:
                out["type"], out["namespace"] = t.getElement().getName(), t.getTargetNamespace()
        except (Exception, Throwable), e:
            out["error"] = str(e)
    return out


models = []
for pkg in session().findByClass(Package):
    if not pkg.getStatus().isModifiable() or not pkg.isStereotyped("ToscaDesigner", "ToscaModel"):
        continue
    topologies = []
    for c in pkg.getOwnedElement():
        if isinstance(c, Class) and c.isStereotyped("ToscaDesigner", "TTopologyTemplate"):
            topologies.append({"name": c.getName(), "path": browser_path(c), "diagrams": diagrams(c),
                               "nodes": [node(n) for n in c.getOwnedElement()
                                         if n.isStereotyped("ToscaDesigner", "TNodeTemplate")]})
    models.append({"name": pkg.getName(), "path": browser_path(pkg), "diagrams": diagrams(pkg),
                   "topologies": topologies})

result({"project": gproject.getName(), "root_path": browser_path(root_package()), "models": models,
        "dirty": bool(project_service().isDirty())})
