# How the symbols of a TOSCA container (e.g. the Requirements box of a node template) show their content.
# Runs through ModelioAutoTest's ScriptServer client (its prelude gives PARAMS, result, session).
# PARAMS: owner (name of the container's owner, e.g. a node template), stereotype (the container's, e.g.
#         "RequirementsType")
# Result: {"boxes": [{"diagram", "CLASS_INNERVIEWMODE", "CLASS_INNER_SHOWSTEREOTYPES", "listed": names of the
#         container's elements drawn in the box}]}
from org.modelio.metamodel.uml.statik import Class
from org.modelio.metamodel.diagrams import AbstractDiagram

KEYS = ("CLASS_INNERVIEWMODE", "CLASS_INNER_SHOWSTEREOTYPES")
containers = [c for c in session().findByClass(Class)
              if c.isStereotyped("ToscaDesigner", PARAMS["stereotype"]) and c.getOwner() is not None
              and c.getOwner().getName() == PARAMS["owner"]]


def read():
    out = []
    ds = Modelio.getInstance().getDiagramService()
    for d in session().findByClass(AbstractDiagram):
        h = ds.getDiagramHandle(d)
        try:
            for c in containers:
                for g in h.getDiagramGraphics(c):
                    box = dict((k, str(g.getProperty(k))) for k in KEYS)
                    box["diagram"] = d.getName()
                    box["listed"] = [e.getName() for e in c.getOwnedElement() if h.getDiagramGraphics(e)]
                    out.append(box)
        finally:
            h.close()
    return out

result({"boxes": on_ui(read)})
