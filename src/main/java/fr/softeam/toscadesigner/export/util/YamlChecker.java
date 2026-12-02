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

    private static String firstLine(String text) {
        if (text == null) {
            return "invalid YAML";
        }
        int newline = text.indexOf('\n');
        return (newline >= 0 ? text.substring(0, newline) : text).trim();
    }
}
