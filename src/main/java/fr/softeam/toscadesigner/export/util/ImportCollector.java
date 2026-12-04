package fr.softeam.toscadesigner.export.util;

import java.util.LinkedHashSet;
import java.util.Objects;
import java.util.Set;

import org.modelio.metamodel.uml.infrastructure.ModelElement;
import org.modelio.metamodel.uml.statik.Class;

import fr.softeam.toscadesigner.api.tosca.standard.class_.TNodeTemplate;
import fr.softeam.toscadesigner.api.tosca.standard.class_.TNodeType;
import fr.softeam.toscadesigner.api.tosca.standard.class_.TTopologyTemplate;

/**
 * Collects and manages import statements for TOSCA files.
 * Generates proper import directives with namespace URIs and prefixes.
 */
public final class ImportCollector {
    
    private ImportCollector() {
        // Utility class - no instances
    }

    /**
     * Collect all imports from a model element context.
     */
    public static Set<Import> collectImports(ModelElement context) {
        Set<Import> imports = new LinkedHashSet<>();
        if (context == null) {
            return imports;
        }

        if (new NodeTypeChecker().isTypeOf(context)) {
            // Use the qualified 'derivedFrom' text (what derived_from exports), not the linked element:
            // the link may be missing (e.g. a type deployed from a RAMC), and its short name cannot tell
            // normative tosca.* parents (no import needed) from custom ones. The import uses the
            // parent's namespace, which may differ from this type's (e.g. eu.myrtus from a RAMC).
            String derivedFromValue = PropertyResolver.resolveProperty(context, "derivedFrom");
            if (!NodeTypeResolver.isNormative(derivedFromValue)) {
                imports.add(importOf(derivedFromValue.trim()));
            }
            // node types named by requirement definitions (node:), except this type itself
            String self = NodeTypeResolver.qualifiedName((Class) context);
            for (String node : NodeTypeResolver.requirementNodeTypes((Class) context)) {
                if (!node.equals(self)) {
                    imports.add(importOf(node));
                }
            }
        } else if (new TopologyTemplateChecker().isTypeOf(context)) {
            // node templates of the topology and of its groups; normative types (tosca.*) need no import
            for (TNodeTemplate nodeTemplate : NodeTypeResolver.nodeTemplates(context)) {
                TNodeType nodeType = nodeTemplate.getNodeType();
                if (nodeType != null && !ToscaNames.isNormativeType(nodeType.getElement())) {
                    imports.add(new Import(ToscaNames.fileName(nodeType.getElement()),
                            Objects.toString(nodeType.getTargetNamespace(), ""), "MYRTUS-"));
                }
            }
        }

        return imports;
    }

    /** Import of the node type with this qualified name, from the file it is packaged in. */
    private static Import importOf(String qualifiedName) {
        // the file the type is packaged in (CsarFileGenerator names it after the element)
        Class type = NodeTypeResolver.allNodeTypes().get(qualifiedName);
        String file = type != null ? ToscaNames.fileName(type)
                : ToscaNames.fileName(NodeTypeResolver.localNameOf(qualifiedName));
        return new Import(file, NodeTypeResolver.namespaceOf(qualifiedName), "MYRTUS-");
    }

    /**
     * Generate import string from a set of imports.
     */
    public static String generateImportString(Set<Import> imports, boolean includeHeader, String indent) {
        if (imports.isEmpty()) {
            return "";
        }
        StringBuilder importString = new StringBuilder();
        if (includeHeader) {
            importString.append("imports:\n");
        }
        for (Import anImport : imports) {
            importString.append(indent).append("- file: ").append(anImport.getFile()).append("\n")
                    .append(indent).append("  namespace_uri: ").append(anImport.getNamespaceUri()).append("\n")
                    .append(indent).append("  namespace_prefix: ").append(anImport.getNamespacePrefix()).append("\n");
        }

        return importString.toString();
    }

    /**
     * Represents a single TOSCA import statement with file, namespace URI, and prefix.
     */
    public static final class Import {
        private final String file;
        private final String namespaceUri;
        private final String namespacePrefix;

        Import(String file, String namespaceUri, String namespacePrefix) {
            this.file = file;
            this.namespaceUri = namespaceUri;
            this.namespacePrefix = namespacePrefix;
        }

        public String getFile() {
            return file;
        }

        public String getNamespaceUri() {
            return namespaceUri;
        }

        public String getNamespacePrefix() {
            return namespacePrefix;
        }

        @Override
        public boolean equals(Object o) {
            if (this == o)
                return true;
            if (o == null || getClass() != o.getClass())
                return false;
            Import anImport = (Import) o;

            return file.equals(anImport.file) && namespaceUri.equals(anImport.namespaceUri)
                    && namespacePrefix.equals(anImport.namespacePrefix);
        }

        @Override
        public int hashCode() {
            return Objects.hash(file, namespaceUri, namespacePrefix);
        }
    }

    /**
     * Helper class to check if an element is a NodeType.
     */
    private static final class NodeTypeChecker {
        boolean isTypeOf(ModelElement element) {
            return element instanceof Class && TNodeType.canInstantiate((Class) element);
        }
    }

    /**
     * Helper class to check if an element is a TopologyTemplate.
     */
    private static final class TopologyTemplateChecker {
        boolean isTypeOf(ModelElement element) {
            return element instanceof Class && TTopologyTemplate.canInstantiate((Class) element);
        }
    }
}
