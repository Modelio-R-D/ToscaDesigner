# Read a CSAR and list, per definitions file, the node types it declares and the node templates with their type.
# Parses with the SnakeYAML that TOSCA Designer ships (0.6.00+: lib/snakeyaml-2.2.jar), so the test needs no YAML
# parser of its own. Read-only. Runs through ModelioAutoTest's ScriptServer client (its prelude gives PARAMS, result).
# PARAMS: csar (absolute path)
# Result: {"files": {"<entry>": {"node_types": [...], "node_templates": {"<name>": "<type>"},
#          "properties": {"<node>": {"<name>": "<value>"}}, "requirements": {"<node>": [{"<name>": {...}}]},
#          "relationship_templates": {"<name>": "<type>"}, "error": None}}}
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
        entry = {"node_types": [], "node_templates": {}, "properties": {}, "requirements": {},
                 "relationship_templates": {}, "error": None}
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
                        props = t.get("properties") if t is not None else None
                        if props is not None:
                            entry["properties"][str(k)] = dict((str(p), None if props.get(p) is None
                                                                else str(props.get(p))) for p in props.keySet())
                        reqs = t.get("requirements") if t is not None else None
                        if reqs is not None:
                            entry["requirements"][str(k)] = [
                                dict((str(rn), dict((str(a), str(r.get(rn).get(a))) for a in r.get(rn).keySet())
                                      if hasattr(r.get(rn), "keySet") else str(r.get(rn))) for rn in r.keySet())
                                for r in reqs]
                rels = topology.get("relationship_templates") if topology is not None else None
                if rels is not None:
                    for k in rels.keySet():
                        r = rels.get(k)
                        value = r.get("type") if r is not None else None
                        entry["relationship_templates"][str(k)] = str(value) if value is not None else None
        except (Exception, Throwable), ex:
            entry["error"] = str(ex)
        files[name] = entry
finally:
    z.close()
result({"files": files})
