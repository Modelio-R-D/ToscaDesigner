# Read a CSAR and list, per definitions file, the node types it declares and the node templates with their type.
# Parses with the SnakeYAML that TOSCA Designer ships (0.6.00+: lib/snakeyaml-2.2.jar), so the test needs no YAML
# parser of its own. Read-only. Runs through ModelioAutoTest's ScriptServer client (its prelude gives PARAMS, result).
# PARAMS: csar (absolute path)
# Result: {"files": {"<entry>": {"node_types": [...], "node_templates": {"<name>": "<type>"}, "error": None}}}
from java.util.zip import ZipFile
from java.io import InputStreamReader
from java.lang import Throwable

loader = Modelio.getInstance().getModuleService().getPeerModule("ToscaDesigner").getClass().getClassLoader()
Yaml = loader.loadClass("org.yaml.snakeyaml.Yaml")

files = {}
z = ZipFile(PARAMS["csar"])
try:
    for e in list(z.entries()):
        name = e.getName()
        if not name.endswith((".tosca", ".yaml", ".yml")):
            continue
        entry = {"node_types": [], "node_templates": {}, "error": None}
        try:
            reader = InputStreamReader(z.getInputStream(e), "UTF-8")
            data = Yaml().load(reader)
            reader.close()
            if data is not None:
                types = data.get("node_types")
                if types is not None:
                    entry["node_types"] = [str(k) for k in types.keySet()]
                topology = data.get("topology_template")
                templates = topology.get("node_templates") if topology is not None else None
                if templates is not None:
                    for k in templates.keySet():
                        t = templates.get(k)
                        value = t.get("type") if t is not None else None
                        entry["node_templates"][str(k)] = str(value) if value is not None else None
        except (Exception, Throwable), ex:
            entry["error"] = str(ex)
        files[name] = entry
finally:
    z.close()
result({"files": files})
