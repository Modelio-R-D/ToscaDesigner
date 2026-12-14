package fr.softeam.toscadesigner.export.util;

import org.yaml.snakeyaml.LoaderOptions;
import org.yaml.snakeyaml.Yaml;
import org.yaml.snakeyaml.constructor.SafeConstructor;
import org.yaml.snakeyaml.error.Mark;
import org.yaml.snakeyaml.error.MarkedYAMLException;
import org.yaml.snakeyaml.error.YAMLException;

/**
 * Checks that a generated file is valid YAML, as an orchestrator will read it. Duplicate mapping keys are
 * errors: YAML requires unique keys, and parsers that accept them keep only one entry, silently dropping the
 * others (for example two relationship templates of the same name).
 */
public final class YamlChecker {

    private YamlChecker() {
        // Utility class
    }

    /**
     * @param fileName the file's name, used in the message
     * @param content the generated YAML text
     * @return {@code null} if the content is valid YAML, else a one-line message such as
     *         {@code "TrafficApplication.tosca, line 162: found duplicate key con_AttachesTo_2"}
     */
    public static String check(String fileName, String content) {
        LoaderOptions options = new LoaderOptions();
        options.setAllowDuplicateKeys(false);
        options.setAllowRecursiveKeys(false);
        Yaml yaml = new Yaml(new SafeConstructor(options));
        try {
            int documents = 0;
            for (Object document : yaml.loadAll(content)) {     // loading every document is the check
                documents += document == null ? 0 : 1;
            }
            return null;
        } catch (MarkedYAMLException ex) {
            Mark mark = ex.getProblemMark() != null ? ex.getProblemMark() : ex.getContextMark();
            String where = mark != null ? ", line " + (mark.getLine() + 1) : "";
            String problem = ex.getProblem() != null ? ex.getProblem() : ex.getContext();
            return fileName + where + ": " + firstLine(problem);
        } catch (YAMLException ex) {
            return fileName + ": " + firstLine(ex.getMessage());
        }
    }

    /**
     * Problems of the node templates in a valid generated file that the modeller does not see in the diagram:
     * a node template hosted on more than one node (a HostedOn link drawn to a new node while a requirement
     * still names the old one), and property or metadata values that start or end with a space (exported as
     * typed). Call it only on content {@link #check} accepts.
     * @return one line per problem, empty if none
     */
    public static java.util.List<String> nodeTemplateProblems(String fileName, String content) {
        java.util.List<String> problems = new java.util.ArrayList<>();
        Yaml yaml = new Yaml(new SafeConstructor(new LoaderOptions()));
        try {
            for (Object document : yaml.loadAll(content)) {
                Object topology = get(document, "topology_template");
                if (topology == null) {
                    topology = get(document, "service_template");     // TOSCA 2.0
                }
                Object templates = get(topology, "node_templates");
                if (!(templates instanceof java.util.Map)) {
                    continue;
                }
                for (java.util.Map.Entry<?, ?> template : ((java.util.Map<?, ?>) templates).entrySet()) {
                    checkNodeTemplate(fileName, String.valueOf(template.getKey()), template.getValue(), problems);
                }
            }
        } catch (YAMLException ex) {
            // reported by check()
        }
        return problems;
    }

    private static void checkNodeTemplate(String fileName, String name, Object template,
            java.util.List<String> problems) {
        java.util.List<String> hosts = new java.util.ArrayList<>();
        Object requirements = get(template, "requirements");
        if (requirements instanceof java.util.List) {
            for (Object requirement : (java.util.List<?>) requirements) {
                Object host = get(requirement, "host");
                Object node = host instanceof java.util.Map ? get(host, "node") : host;
                if (node != null && !hosts.contains(String.valueOf(node))) {
                    hosts.add(String.valueOf(node));
                }
            }
        }
        if (hosts.size() > 1) {
            problems.add(fileName + ": node template '" + name + "' is hosted on " + hosts.size() + " nodes ("
                    + String.join(", ", hosts) + "), and a node template has one host. To move it, delete the "
                    + "HostedOn link to the old host, and set the Node and Relationship of its host requirement "
                    + "(if it has one) to the new host and link");
        }
        for (String section : new String[] { "properties", "metadata" }) {
            Object values = get(template, section);
            if (!(values instanceof java.util.Map)) {
                continue;
            }
            for (java.util.Map.Entry<?, ?> value : ((java.util.Map<?, ?>) values).entrySet()) {
                if (value.getValue() instanceof String) {
                    String text = (String) value.getValue();
                    if (!text.isEmpty() && !text.equals(text.trim())) {
                        problems.add(fileName + ": node template '" + name + "', " + section + " '"
                                + value.getKey() + "': the value '" + text + "' starts or ends with a space, "
                                + "and is exported as typed: remove the space");
                    }
                }
            }
        }
    }

    private static Object get(Object map, String key) {
        return map instanceof java.util.Map ? ((java.util.Map<?, ?>) map).get(key) : null;
    }

    private static String firstLine(String text) {
        if (text == null) {
            return "invalid YAML";
        }
        int newline = text.indexOf('\n');
        return (newline >= 0 ? text.substring(0, newline) : text).trim();
    }
}
