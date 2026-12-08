package fr.softeam.toscadesigner.export.util;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import org.modelio.metamodel.uml.infrastructure.ModelElement;
import org.modelio.metamodel.uml.infrastructure.ModelTree;
import org.modelio.vcore.smkernel.mapi.MObject;

import fr.softeam.toscadesigner.api.tosca.standard.class_.TNodeTemplate;
import fr.softeam.toscadesigner.export.checker.TopologyTemplateChecker;

/**
 * The files the deployment artifacts of a model's node templates point to ({@code file:}). The model holds
 * only their path: the files themselves (configuration files, certificates...) are deployment information
 * that whoever deploys the CSAR provides later. The CSAR export writes an empty placeholder for each file
 * that belongs inside the CSAR, so that the CSAR is complete for a parser, and tells the user which files
 * to provide before deployment.
 */
public final class DeploymentFiles {

    /** Top folders of a Winery-style CSAR: "/servicetemplates/..." is a file of the CSAR, not of a host. */
    private static final Set<String> CSAR_FOLDERS = new HashSet<>(Arrays.asList("_definitions",
            "artifacttemplates", "artifacttypes", "nodetypes", "nodetypeimplementations", "policytemplates",
            "policytypes", "relationshiptypes", "relationshiptypeimplementations", "servicetemplates"));

    /** One deployment artifact's file. */
    public static final class DeploymentFile {
        /** Name of the node template that owns the artifact. */
        public final String nodeTemplate;
        /** Name of the artifact. */
        public final String artifact;
        /** The {@code file:} value, as in the model. */
        public final String file;
        /** Entry of the CSAR that holds the file, or {@code null} when the target host provides it. */
        public final String csarEntry;

        DeploymentFile(String nodeTemplate, String artifact, String file, String csarEntry) {
            this.nodeTemplate = nodeTemplate;
            this.artifact = artifact;
            this.file = file;
            this.csarEntry = csarEntry;
        }

        /** "artifact 'nginx.conf' of node template 'MyrtusProxy_0'". */
        public String owner() {
            return "artifact '" + this.artifact + "' of node template '" + this.nodeTemplate + "'";
        }
    }

    private DeploymentFiles() {
        // Utility class
    }

    /**
     * The files of the deployment artifacts of the node templates of {@code toscaModel}'s topology templates,
     * in model order. Artifacts without a file and files given by URL (fetched at deployment) are left out.
     */
    public static List<DeploymentFile> of(ModelTree toscaModel) {
        List<DeploymentFile> files = new ArrayList<>();
        TopologyTemplateChecker topologyChecker = new TopologyTemplateChecker();
        for (MObject child : toscaModel.getCompositionChildren()) {
            if (!topologyChecker.isTypeOf(child)) {
                continue;
            }
            for (TNodeTemplate template : NodeTypeResolver.nodeTemplates(child)) {
                ModelElement element = template.getElement();
                for (ModelElement artifact : ExportChecks.stereotyped(element, "TDeploymentArtifacts",
                        "TDeploymentArtifact")) {
                    String file = PropertyResolver.resolveProperty(artifact, "file");
                    if (file == null) {
                        continue;
                    }
                    file = unquote(file.trim());
                    if (file.isEmpty() || file.contains("://")) {
                        continue;
                    }
                    files.add(new DeploymentFile(element.getName(), artifact.getName(), file, csarEntry(file)));
                }
            }
        }
        return files;
    }

    /**
     * Entry of the CSAR that holds {@code file}, or {@code null} when the file is on the target host.
     * A relative path is relative to the definitions file that names it, all of which
     * are in {@code _definitions/}; an absolute path is in the CSAR when its first folder is one of a
     * Winery-style CSAR (e.g. "/servicetemplates/..."), otherwise it is a path on the host.
     */
    static String csarEntry(String file) {
        String path = file.replace('\\', '/');
        if (path.matches("^[A-Za-z]:/.*")) {
            return null;
        }
        if (path.startsWith("/")) {
            String rest = path.replaceFirst("^/+", "");
            int slash = rest.indexOf('/');
            String first = slash < 0 ? rest : rest.substring(0, slash);
            return CSAR_FOLDERS.contains(first) ? normalize(rest) : null;
        }
        return normalize("_definitions/" + path);
    }

    /** {@code path} without "." and ".." segments, or {@code null} if it leaves the CSAR. */
    private static String normalize(String path) {
        List<String> segments = new ArrayList<>();
        for (String segment : path.split("/")) {
            if (segment.isEmpty() || ".".equals(segment)) {
                continue;
            }
            if ("..".equals(segment)) {
                if (segments.isEmpty()) {
                    return null;
                }
                segments.remove(segments.size() - 1);
            } else {
                segments.add(segment);
            }
        }
        return segments.isEmpty() ? null : String.join("/", segments);
    }

    private static String unquote(String value) {
        if (value.length() >= 2 && (value.startsWith("'") && value.endsWith("'")
                || value.startsWith("\"") && value.endsWith("\""))) {
            return value.substring(1, value.length() - 1).trim();
        }
        return value;
    }
}
