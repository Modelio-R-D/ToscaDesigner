# Deploy a model component (.ramc) into the open project, as Modelio's "Deploy a model component" does, then save.
# Runs through ModelioAutoTest's ScriptServer client (its prelude gives PARAMS, result, on_ui, project_service).
# PARAMS: ramc (absolute path)
# Result: {"components": ["<name> <version>", ...]}
from java.io import File

svc = Modelio.getInstance().getModelComponentService()
on_ui(lambda: svc.deployModelComponent(File(PARAMS["ramc"]), null_monitor()))
on_ui(lambda: project_service().saveProject(null_monitor()))
result({"components": ["%s %s" % (d.getName(), d.getVersion()) for d in svc.getModelComponents()]})
