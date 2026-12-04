# Give a node template a modelled requirement (TRequirement in a RequirementsType it owns) naming a target node
# template and a relationship template, as in models imported from Winery or written by hand. Used to check that a
# relationship template drawn in the diagram and also referenced by such a requirement is exported once.
# Runs through ModelioAutoTest's ScriptServer client (its prelude gives PARAMS, result).
# PARAMS: source, target (node template names), relationship (relationship template name), requirement (its name)
# Result: {"requirement": "<name>", "holder": "<RequirementsType name>"}
from org.modelio.metamodel.uml.statik import Class, Association

loader = Modelio.getInstance().getModuleService().getPeerModule("ToscaDesigner").getClass().getClassLoader()
PKG = "fr.softeam.toscadesigner.api.tosca.standard."
TNodeTemplate = loader.loadClass(PKG + "class_.TNodeTemplate")
TRequirement = loader.loadClass(PKG + "class_.TRequirement")
RequirementsType = loader.loadClass(PKG + "class_.RequirementsType")
TRelationshipTemplate = loader.loadClass(PKG + "association.TRelationshipTemplate")


def node_template(name):
    for c in modelingSession.findByClass(Class):
        if c.getName() == name and c.isStereotyped("ToscaDesigner", "TNodeTemplate"):
            return c
    raise Exception("no node template " + name)


def relationship_template(name):
    for a in modelingSession.findByClass(Association):
        if a.getName() == name and a.isStereotyped("ToscaDesigner", "TRelationshipTemplate"):
            return a
    raise Exception("no relationship template " + name)


source = node_template(PARAMS["source"])
target = node_template(PARAMS["target"])
relationship = relationship_template(PARAMS["relationship"])

t = modelingSession.createTransaction("Add a modelled requirement")
try:
    model = modelingSession.getModel()
    holder = None
    for child in source.getOwnedElement():
        if child.isStereotyped("ToscaDesigner", "RequirementsType"):
            holder = child
    if holder is None:
        holder = model.createClass("Requirements", source, "ToscaDesigner", "RequirementsType")
        TNodeTemplate.safeInstantiate(source).setRequirements(RequirementsType.safeInstantiate(holder))
    req = model.createClass(PARAMS["requirement"], holder, "ToscaDesigner", "TRequirement")
    proxy = TRequirement.safeInstantiate(req)
    proxy.setNode(TNodeTemplate.safeInstantiate(target))
    proxy.setRelationship(TRelationshipTemplate.safeInstantiate(relationship))
    RequirementsType.safeInstantiate(holder).addRequirements(proxy)
    t.commit()
except:
    t.rollback()
    raise
result({"requirement": req.getName(), "holder": holder.getName()})
