package fr.softeam.toscadesigner.export.util;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.modelio.metamodel.uml.infrastructure.ModelElement;
import org.modelio.metamodel.uml.statik.Association;
import org.modelio.metamodel.uml.statik.AssociationEnd;
import org.modelio.metamodel.uml.statik.Class;
import org.modelio.metamodel.uml.statik.Classifier;
import org.modelio.metamodel.uml.statik.Generalization;
import org.modelio.metamodel.uml.statik.NameSpace;
import org.modelio.vcore.smkernel.mapi.MObject;

import fr.softeam.toscadesigner.api.tosca.standard.class_.TNodeTemplate;
import fr.softeam.toscadesigner.api.tosca.standard.class_.TNodeType;

/**
 * The requirement assignments of a node template that come from the relationship templates drawn from it in a
 * topology diagram (palette tool "RelationshipTemplate", from the source node template to the target one).
 * <p>
 * In TOSCA a relationship template only takes effect through a requirement of its source node template:
 * {@code requirements: - host: {node: edge_node, relationship: app_host}}. Without these entries the CSAR lost
 * which node templates a relationship connects. The requirement is named after the source node type's requirement
 * definition with the same relationship type (searched up the derived_from chain), else {@code host} for a
 * HostedOn relationship (the TOSCA normative requirement that uses it), else {@code dependency}, the requirement
 * every node type has from tosca.nodes.Root.
 */
public final class RelationshipRequirements {

    private static final String MODULE = "ToscaDesigner";

    /** The requirement every node type inherits from tosca.nodes.Root. */
    public static final String DEFAULT_REQUIREMENT = "dependency";

    /**
     * The requirement for a HostedOn relationship when the node type declares none: in TOSCA it is always
     * {@code host} (SoftwareComponent, WebServer, DBMS...). Named so, a HostedOn link drawn to a new node shows as
     * a second host, which the export reports, instead of a "dependency" that hides the move.
     */
    private static final String HOSTED_ON = "tosca.relationships.HostedOn";

    private RelationshipRequirements() {
    }

    /**
     * One entry per relationship template drawn from {@code nodeTemplate}: {@code name} (requirement name),
     * {@code node} (target node template) and, when known, {@code relationship} (the relationship template's
     * name, or its type when it has no name). A relationship template that a modelled requirement of the node
     * template already references (TRequirement with that relationship and target) is left out: it is exported
     * by that requirement, and writing it twice would connect the two node templates twice.
     */
    public static List<Map<String, String>> of(ModelElement nodeTemplate) {
        List<Map<String, String>> out = new ArrayList<>();
        if (!(nodeTemplate instanceof Classifier)) {
            return out;
        }
        Set<String> modelled = modelledRequirements(nodeTemplate);
        for (AssociationEnd end : ((Classifier) nodeTemplate).getOwnedEnd()) {
            Association association = end.getAssociation();
            Classifier target = end.getTarget();
            if (association == null || target == null || target.equals(nodeTemplate)
                    || !association.isStereotyped(MODULE, "TRelationshipTemplate")
                    || modelled.contains(key(target.getName(), association.getName()))) {
                continue;
            }
            String type = PropertyResolver.resolveProperty(association, "type");
            Map<String, String> requirement = new LinkedHashMap<>();
            requirement.put("name", requirementName(nodeTemplate, type));
            requirement.put("node", target.getName());
            String name = association.getName();
            String relationship = name != null && !name.isEmpty() ? name : type;
            if (relationship != null && !relationship.isEmpty()) {
                requirement.put("relationship", relationship);
            }
            out.add(requirement);
        }
        return out;
    }

    /**
     * The named relationship templates between the node templates of a topology template, each once: the entries
     * of its {@code relationship_templates}. An unnamed one is exported as its type in the requirement only.
     */
    public static List<Association> namedTemplates(ModelElement topologyTemplate) {
        Set<Association> out = new java.util.LinkedHashSet<>();
        for (MObject child : topologyTemplate.getCompositionChildren()) {
            if (!(child instanceof Classifier)) {
                continue;
            }
            for (AssociationEnd end : ((Classifier) child).getOwnedEnd()) {
                Association association = end.getAssociation();
                if (association != null && association.isStereotyped(MODULE, "TRelationshipTemplate")
                        && association.getName() != null && !association.getName().isEmpty()) {
                    out.add(association);
                }
            }
        }
        return new ArrayList<>(out);
    }

    /** "node|relationship" of each modelled requirement (TRequirement) of the node template. */
    private static Set<String> modelledRequirements(ModelElement nodeTemplate) {
        Set<String> keys = new HashSet<>();
        for (MObject holder : nodeTemplate.getCompositionChildren()) {
            if (!(holder instanceof ModelElement) || !((ModelElement) holder).isStereotyped(MODULE, "RequirementsType")) {
                continue;
            }
            for (MObject child : holder.getCompositionChildren()) {
                if (child instanceof ModelElement && ((ModelElement) child).isStereotyped(MODULE, "TRequirement")) {
                    keys.add(key(PropertyResolver.resolveProperty((ModelElement) child, "node"),
                            PropertyResolver.resolveProperty((ModelElement) child, "relationship")));
                }
            }
        }
        return keys;
    }

    private static String key(String node, String relationship) {
        return (node == null ? "" : node) + "|" + (relationship == null ? "" : relationship);
    }

    /** Whether the node template has requirements to export: modelled ones or drawn relationship templates. */
    public static boolean hasRequirements(ModelElement nodeTemplate) {
        if (!of(nodeTemplate).isEmpty()) {
            return true;
        }
        for (MObject child : nodeTemplate.getCompositionChildren()) {
            if (child instanceof ModelElement && ((ModelElement) child).isStereotyped(MODULE, "RequirementsType")) {
                return true;
            }
        }
        return false;
    }

    private static String requirementName(ModelElement nodeTemplate, String relationshipType) {
        if (relationshipType == null || !(nodeTemplate instanceof Class)) {
            return DEFAULT_REQUIREMENT;
        }
        TNodeType nodeType = TNodeTemplate.safeInstantiate((Class) nodeTemplate).getNodeType();
        if (nodeType == null) {
            return DEFAULT_REQUIREMENT;
        }
        Deque<NameSpace> todo = new ArrayDeque<>();
        Set<NameSpace> seen = new HashSet<>();
        todo.add(nodeType.getElement());
        while (!todo.isEmpty()) {
            NameSpace type = todo.poll();
            if (!seen.add(type)) {
                continue;
            }
            for (MObject holder : type.getCompositionChildren()) {
                if (!(holder instanceof ModelElement)
                        || !((ModelElement) holder).isStereotyped(MODULE, "TRequirementDefinitionType")) {
                    continue;
                }
                for (MObject child : holder.getCompositionChildren()) {
                    if (!(child instanceof ModelElement)) {
                        continue;
                    }
                    ModelElement definition = (ModelElement) child;
                    if (definition.isStereotyped(MODULE, "TRequirementDefinition") && relationshipType
                            .equals(PropertyResolver.resolveProperty(definition, "relationshipType"))) {
                        return definition.getName();
                    }
                }
            }
            for (Generalization generalization : type.getParent()) {
                if (generalization.getSuperType() != null) {
                    todo.add(generalization.getSuperType());
                }
            }
        }
        return HOSTED_ON.equals(relationshipType) ? "host" : DEFAULT_REQUIREMENT;
    }
}
