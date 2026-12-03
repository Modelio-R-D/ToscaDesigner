# Type a node template: set its 'nodeType' role (the <<MDAAssocDep>> dependency the TOSCA Designer proxy API
# writes, TNodeTemplate.setNodeType), commit and save. The node type is looked up by name among the <<TNodeType>>
# classes of the project and its model components (e.g. ToscaLibrary's "Compute").
# Runs through ModelioAutoTest's ScriptServer client (its prelude gives PARAMS, result, session, project_service).
# PARAMS: node (node template name), node_type (node type name), topology (optional: topology template name)
# Result: {"node", "node_type", "namespace", "owner", "type_of_node"} or an error
from org.modelio.metamodel.uml.statik import Class

peer = Modelio.getInstance().getModuleService().getPeerModule("ToscaDesigner")
loader = peer.getClass().getClassLoader()
TNodeTemplate = loader.loadClass("fr.softeam.toscadesigner.api.tosca.standard.class_.TNodeTemplate")
TNodeType = loader.loadClass("fr.softeam.toscadesigner.api.tosca.standard.class_.TNodeType")


def stereotyped(name):
    return [c for c in session().findByClass(Class) if c.isStereotyped("ToscaDesigner", name)]


nodes = [c for c in stereotyped("TNodeTemplate") if c.getName() == PARAMS["node"]
         and (not PARAMS.get("topology") or c.getOwner().getName() == PARAMS["topology"])]
types = [c for c in stereotyped("TNodeType") if c.getName() == PARAMS["node_type"]]
if len(nodes) != 1 or len(types) != 1:
    raise Exception("expected one node template %r and one node type %r, found %d and %d"
                    % (PARAMS["node"], PARAMS["node_type"], len(nodes), len(types)))

t = session().createTransaction("Set the node type of " + PARAMS["node"])
try:
    TNodeTemplate.safeInstantiate(nodes[0]).setNodeType(TNodeType.safeInstantiate(types[0]))
    t.commit()
finally:
    t.close()
on_ui(lambda: project_service().saveProject(null_monitor()))

node_type = TNodeTemplate.safeInstantiate(nodes[0]).getNodeType()
result({"node": nodes[0].getName(), "node_type": types[0].getName(), "owner": types[0].getOwner().getName(),
        "namespace": node_type.getTargetNamespace() if node_type is not None else None,
        "type_of_node": node_type.getElement().getName() if node_type is not None else None})
