package fr.softeam.toscadesigner.export.util;

import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

import org.modelio.metamodel.uml.infrastructure.ModelElement;
import org.modelio.metamodel.uml.infrastructure.ModelTree;
import org.modelio.metamodel.uml.infrastructure.Stereotype;
import org.modelio.metamodel.uml.statik.Association;
import org.modelio.metamodel.uml.statik.AssociationEnd;
import org.modelio.metamodel.uml.statik.Class;
import org.modelio.metamodel.uml.statik.Classifier;
import org.modelio.vcore.smkernel.mapi.MObject;

import fr.softeam.toscadesigner.api.tosca.standard.association.TRelationshipTemplate;
import fr.softeam.toscadesigner.api.tosca.standard.class_.TNodeTemplate;
import fr.softeam.toscadesigner.export.checker.NodeTypeChecker;
import fr.softeam.toscadesigner.export.checker.TopologyTemplateChecker;

/**
 * Model problems that make an exported CSAR wrong although every file is valid YAML: an orchestrator would
 * reject it or guess. Reported with the YAML problems (exportCsar's list, the export warning); the CSAR is
 * written anyway.
 */
public final class ExportChecks {

    private ExportChecks() {
        // Utility class
    }

    /**
     * Problems of the node types and topology templates of {@code toscaModel}, and of the node types the CSAR
     * packages from elsewhere (model components), one line each, in model order.
     */
    public static List<String> check(ModelTree toscaModel) {
        List<String> problems = new ArrayList<>();
        TopologyTemplateChecker topologyChecker = new TopologyTemplateChecker();
        NodeTypeChecker nodeTypeChecker = new NodeTypeChecker();
        for (MObject child : toscaModel.getCompositionChildren()) {
            if (topologyChecker.isTypeOf(child)) {
                checkTopology(child, problems);
            } else if (nodeTypeChecker.isTypeOf(child)) {
                checkNodeType((ModelElement) child, problems);
            }
        }
        for (Class external : NodeTypeResolver.externalDependencies(toscaModel)) {
            checkNodeType(external, problems);
        }
        return problems;
    }

    private static void checkNodeType(ModelElement nodeType, List<String> problems) {
        String where = ToscaNames.fileName(nodeType) + ": ";
        for (ModelElement definition : stereotyped(nodeType, "TRequirementDefinitionType",
                "TRequirementDefinition")) {
            if (isEmpty(PropertyResolver.resolveProperty(definition, "capability"))) {
                problems.add(where + "requirement '" + definition.getName() + "' of node type '"
                        + nodeType.getName() + "' has no capability type (exported as 'capability:' with no "
                        + "value): link it to a capability type");
            }
        }
    }

    private static void checkTopology(MObject topology, List<String> problems) {
        String where = ToscaNames.fileName(topology.getName()) + ": ";
        Set<Association> relationships = new LinkedHashSet<>();
        for (TNodeTemplate template : NodeTypeResolver.nodeTemplates(topology)) {
            ModelElement element = template.getElement();
            if (template.getNodeType() == null) {
                problems.add(where + "node template '" + element.getName()
                        + "' has no node type (exported as 'type:' with no value): set its node type");
            }
            for (ModelElement artifact : stereotyped(element, "TDeploymentArtifacts", "TDeploymentArtifact")) {
                if (isEmpty(PropertyResolver.resolveProperty(artifact, "type"))) {
                    problems.add(where + "deployment artifact '" + artifact.getName() + "' of node template '"
                            + element.getName() + "' has no type (exported as 'type:' with no value): set its "
                            + "type, e.g. tosca.artifacts.File for a configuration or certificate file");
                }
            }
            for (AssociationEnd end : ((Classifier) element).getTargetingEnd()) {
                Association association = end.getAssociation();
                if (association != null && TRelationshipTemplate.canInstantiate(association)) {
                    relationships.add(association);
                }
            }
        }
        for (Association association : relationships) {
            if (TRelationshipTemplate.safeInstantiate(association).getRelationshipType() == null) {
                problems.add(where + "relationship template '" + association.getName()
                        + "' has no relationship type (exported as 'type:' with no value): set its type");
            }
        }
    }

    /**
     * Elements stereotyped {@code childStereotype} owned by an element stereotyped {@code containerStereotype}
     * owned by {@code owner}: the nesting the templates walk (e.g. TRequirementDefinitionType >
     * TRequirementDefinition).
     */
    private static List<ModelElement> stereotyped(ModelElement owner, String containerStereotype,
            String childStereotype) {
        List<ModelElement> result = new ArrayList<>();
        for (MObject container : owner.getCompositionChildren()) {
            if (hasStereotype(container, containerStereotype)) {
                for (MObject child : container.getCompositionChildren()) {
                    if (hasStereotype(child, childStereotype)) {
                        result.add((ModelElement) child);
                    }
                }
            }
        }
        return result;
    }

    private static boolean hasStereotype(MObject element, String name) {
        if (element instanceof ModelElement) {
            for (Stereotype stereotype : ((ModelElement) element).getExtension()) {
                if (name.equals(stereotype.getName())) {
                    return true;
                }
            }
        }
        return false;
    }

    private static boolean isEmpty(String value) {
        return value == null || value.trim().isEmpty() || "''".equals(value.trim());
    }
}
