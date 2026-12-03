package fr.softeam.toscadesigner.audit;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

import org.yaml.snakeyaml.LoaderOptions;
import org.yaml.snakeyaml.Yaml;
import org.yaml.snakeyaml.constructor.SafeConstructor;
import org.yaml.snakeyaml.error.YAMLException;

/** Runs {@link ToscaAudit} on every topology of a CSAR (or of a list of TOSCA files). */
public final class CsarAudit {

    /** The audit of one file holding a {@code topology_template}. */
    public static final class TopologyResult {
        public final String fileName;
        public final Map<String, Object> metadata;
        public final String toscaVersion;
        public final List<ToscaAudit.Finding> findings;

        TopologyResult(String fileName, Map<String, Object> metadata, String toscaVersion,
                List<ToscaAudit.Finding> findings) {
            this.fileName = fileName;
            this.metadata = metadata;
            this.toscaVersion = toscaVersion;
            this.findings = findings;
        }

        /** The template name from the metadata (TOSCA 1.3 {@code template_name}, or {@code name}), else the file name. */
        public String title() {
            for (String key : new String[] { "template_name", "name" }) {
                String v = ToscaAudit.str(this.metadata.get(key));
                if (!v.isEmpty()) {
                    return v;
                }
            }
            String n = this.fileName.substring(this.fileName.lastIndexOf('/') + 1);
            int dot = n.lastIndexOf('.');
            return dot > 0 ? n.substring(0, dot) : n;
        }

        public int count(ToscaAudit.Severity severity) {
            int n = 0;
            for (ToscaAudit.Finding f : this.findings) {
                n += f.severity == severity ? 1 : 0;
            }
            return n;
        }
    }

    private CsarAudit() {
    }

    /** Audits every topology of a CSAR file. Files that are not valid YAML are skipped. */
    public static List<TopologyResult> auditCsar(String csarPath) throws IOException {
        Map<String, String> files = new LinkedHashMap<>();
        try (ZipFile zip = new ZipFile(csarPath, StandardCharsets.UTF_8)) {
            for (ZipEntry entry : Collections.list(zip.entries())) {
                String name = entry.getName();
                if (!entry.isDirectory() && (name.endsWith(".tosca") || name.endsWith(".yaml")
                        || name.endsWith(".yml"))) {
                    try (InputStream in = zip.getInputStream(entry)) {
                        files.put(name, readUtf8(in));
                    }
                }
            }
        }
        return audit(files);
    }

    /**
     * Audits TOSCA files given as text.
     * @param files file name to YAML text; node types of every file are used to resolve derived types
     */
    public static List<TopologyResult> audit(Map<String, String> files) {
        Map<String, Map<String, Object>> parsed = new LinkedHashMap<>();
        Map<String, Object> nodeTypes = new LinkedHashMap<>();
        Yaml yaml = new Yaml(new SafeConstructor(new LoaderOptions()));
        for (Map.Entry<String, String> f : files.entrySet()) {
            try {
                Map<String, Object> doc = ToscaAudit.map(yaml.load(f.getValue()));
                parsed.put(f.getKey(), doc);
                nodeTypes.putAll(ToscaAudit.map(doc.get("node_types")));
            } catch (YAMLException ex) {
                // An invalid file is reported by the export's own YAML check; nothing to audit here.
            }
        }
        List<TopologyResult> results = new ArrayList<>();
        for (Map.Entry<String, Map<String, Object>> f : parsed.entrySet()) {
            Map<String, Object> doc = f.getValue();
            if (doc.get("topology_template") instanceof Map) {
                results.add(new TopologyResult(f.getKey(), ToscaAudit.map(doc.get("metadata")),
                        ToscaAudit.str(doc.get("tosca_definitions_version")), ToscaAudit.audit(doc, nodeTypes)));
            }
        }
        return results;
    }

    /**
     * Command line, for tests and CI: prints the findings of each .csar or TOSCA file given, one per line
     * ({@code SEVERITY RULE target: title}), after a {@code == file} line per topology.
     */
    public static void main(String[] args) throws IOException {
        java.io.PrintStream out = new java.io.PrintStream(System.out, true, "UTF-8");
        for (String path : args) {
            List<TopologyResult> results;
            if (path.endsWith(".csar")) {
                results = auditCsar(path);
            } else {
                try (InputStream in = new java.io.FileInputStream(path)) {
                    results = audit(Collections.singletonMap(new java.io.File(path).getName(), readUtf8(in)));
                }
            }
            for (TopologyResult r : results) {
                out.println("== " + r.fileName);
                for (ToscaAudit.Finding f : r.findings) {
                    out.println(f);
                }
            }
        }
    }

    private static String readUtf8(InputStream in) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        for (int n; (n = in.read(buf)) > 0;) {
            out.write(buf, 0, n);
        }
        return new String(out.toByteArray(), StandardCharsets.UTF_8);
    }
}
