# Read-only: render the CSAR _definitions content of the open project, like TOSCA Designer's
# CsarFileGenerator.addDefinitions: one <name>.tosca per TNodeType / TTopologyTemplate class directly under each
# modifiable <<ToscaModel>> package. Works with TOSCA Designer 0.5.02 and 0.6.00 (internal API, by reflection).
# Runs through ModelioAutoTest's ScriptServer client (its prelude gives PARAMS, result, session, project_service).
# PARAMS: out_dir (folder Modelio can write; created if missing);
#         tosca_version (optional, "1.3" or "2.0"): force the generator's TOSCA version (0.6.00+, setToscaVersion);
#         without it, the generator decides (module parameter ToscaVersion, else 1.3).
# Result: {"files": [{"package", "name", "file", "error"}], "project", "dirty", "module_version", "tosca_version"}
import os
from java.lang import Class as JClass, Object as JObject, Throwable
from org.modelio.metamodel.uml.statik import Package

out_dir = PARAMS["out_dir"]
peers = [p for p in Modelio.getInstance().getModuleService().getAllPeerModules()
         if p is not None and "ToscaDesigner" in repr(p)]
if not peers:
    raise Exception("the ToscaDesigner module is not started in this project")
CL = JObject.getClass(peers[0]).getClassLoader()


def _jcls(name):
    return JClass.forName(name, True, CL)


Gen = _jcls("fr.softeam.toscadesigner.export.CsarFileGenerator")
Abs = _jcls("fr.softeam.toscadesigner.export.AbstractToscaFileGenerator")
ctor = Gen.getConstructor([_jcls("org.modelio.api.module.context.log.ILogService")])
ctor.setAccessible(True)
gen = ctor.newInstance([Modelio.getInstance().getLogService()])
hb_field = Abs.getDeclaredField("handlebars")
hb_field.setAccessible(True)
requested = PARAMS.get("tosca_version")
if requested:   # rebuilds the generator's handlebars for that version's templates
    TV = _jcls("fr.softeam.toscadesigner.export.ToscaVersion")
    version = TV.getMethod("valueOf", [JClass.forName("java.lang.String")]).invoke(
        None, ["V" + requested.replace(".", "_")])
    Gen.getMethod("setToscaVersion", [TV]).invoke(gen, [version])
if hb_field.get(gen) is None:
    setup = Abs.getDeclaredMethod("setupHandlebars", [])
    setup.setAccessible(True)
    setup.invoke(gen, [])
render = Abs.getDeclaredMethod("renderTemplate", [_jcls("com.github.jknack.handlebars.Handlebars"),
                                                  _jcls("java.lang.Object")])
render.setAccessible(True)

module_version = None
for part in project_service().getOpenedProject().getParts():
    if part.getId() == "ToscaDesigner" and part.getClass().getSimpleName() == "GModule":
        module_version = str(part.getVersion())

if not os.path.isdir(out_dir):
    os.makedirs(out_dir)
files = []
for pkg in session().findByClass(Package):
    if not pkg.getStatus().isModifiable() or not pkg.isStereotyped("ToscaDesigner", "ToscaModel"):
        continue
    for e in pkg.getCompositionChildren():
        if e.getMClass().getName() != "Class":
            continue
        if not (e.isStereotyped("ToscaDesigner", "TNodeType") or e.isStereotyped("ToscaDesigner", "TTopologyTemplate")):
            continue
        error = None
        try:
            content = render.invoke(gen, [hb_field.get(gen), e])
        except (Exception, Throwable), ex:   # InvocationTargetException: report the template's own error
            cause = getattr(ex, "getCause", lambda: None)()
            error = str(cause if cause is not None else ex)
        name = e.getName() + ".tosca"
        f = open(os.path.join(out_dir, name), "wb")
        f.write((u"RENDER ERROR: " + error if error else content).encode("utf-8"))
        f.close()
        files.append({"package": pkg.getName(), "name": e.getName(), "file": name, "error": error})

tosca_version = None
for holder in (Gen, Abs):   # 0.6.00+: the version the generator actually used
    try:
        m = holder.getMethod("getToscaVersion", [])
        tosca_version = str(m.invoke(gen, []))
        break
    except (Exception, Throwable):
        pass

result({"files": files, "project": project_service().getOpenedProject().getName(),
        "dirty": bool(project_service().isDirty()), "module_version": module_version,
        "tosca_version": tosca_version})
