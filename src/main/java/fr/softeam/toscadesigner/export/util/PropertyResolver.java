package fr.softeam.toscadesigner.export.util;

import org.modelio.metamodel.uml.infrastructure.ModelElement;
import org.modelio.metamodel.uml.infrastructure.Stereotype;
import org.modelio.metamodel.uml.statik.Association;
import org.modelio.metamodel.uml.statik.Class;

import fr.softeam.toscadesigner.api.tosca.standard.class_.CapabilityStereotype;
import fr.softeam.toscadesigner.api.tosca.standard.class_.TCapabilityDefinition;
import fr.softeam.toscadesigner.api.tosca.standard.class_.TCapabilityType;
import fr.softeam.toscadesigner.api.tosca.standard.class_.TNodeTemplate;
import fr.softeam.toscadesigner.api.tosca.standard.class_.TNodeType;
import fr.softeam.toscadesigner.api.tosca.standard.class_.TPolicy;
import fr.softeam.toscadesigner.api.tosca.standard.class_.TRelationshipType;
import fr.softeam.toscadesigner.api.tosca.standard.class_.TRequirement;
import fr.softeam.toscadesigner.api.tosca.standard.class_.TRequirementDefinition;

/**
 * Resolves TOSCA property values from stereotyped model elements.
 * Handles special property resolution logic for different stereotype types.
 */
public final class PropertyResolver {

    private PropertyResolver() {
        // Utility class
    }

    /**
     * Resolve a property value from a model element with TOSCA stereotypes.
     * 
     * @param context The model element to resolve the property from
     * @param propertyName The name of the property to resolve
     * @return The resolved property value, or null if not found
     */
    public static String resolveProperty(ModelElement context, String propertyName) {
        for (Stereotype stereotype : context.getExtension()) {
            try {
                String propertyValue = context.getProperty(stereotype, propertyName);

                // Handle special stereotype-specific property resolution
                propertyValue = resolveStereotypeSpecificProperty(context, propertyName, stereotype, propertyValue);

                // If property not found with this stereotype, look for parent stereotypes
                while (propertyValue == null && stereotype.getParent() != null) {
                    stereotype = stereotype.getParent();
                    propertyValue = context.getProperty(stereotype, propertyName);
                }

                if (propertyValue != null) {
                    return propertyValue;
                }
            } catch (Exception e) {
                // Property not defined in this stereotype, continue searching
            }
        }
        return null;
    }

    /**
     * Resolve stereotype-specific properties that require special handling.
     */
    private static String resolveStereotypeSpecificProperty(ModelElement context, String propertyName,
            Stereotype stereotype, String currentValue) {
        String stereotypeName = stereotype.getName();

        String resolved;
        switch (stereotypeName) {
            case "TRequirement":
                resolved = resolveTRequirementProperty(context, propertyName);
                break;
            case "TRequirementDefinition":
                resolved = resolveTRequirementDefinitionProperty(context, propertyName);
                break;
            case "TRelationshipTemplate":
                resolved = resolveTRelationshipTemplateProperty(context, propertyName);
                break;
            case "TNodeTemplate":
                resolved = resolveTNodeTemplateProperty(context, propertyName);
                break;
            case "TCapabilityDefinition":
                resolved = resolveTCapabilityDefinitionProperty(context, propertyName);
                break;
            case "TPolicy":
                resolved = resolveTPolicyProperty(context, propertyName);
                break;
            default:
                return currentValue;
        }
        return resolved != null ? resolved : currentValue;
    }

    private static String resolveTRequirementProperty(ModelElement context, String propertyName) {
        TRequirement tRequirement = TRequirement.safeInstantiate((Class) context);
        switch (propertyName) {
            case "node":
                TNodeTemplate node = tRequirement.getNode();
                return node != null ? node.getElement().getName() : null;
            case "capability":
                CapabilityStereotype capability = tRequirement.getCapability();
                return capability != null ? capability.getElement().getName() : "";
            case "relationship":
                fr.softeam.toscadesigner.api.tosca.standard.association.TRelationshipTemplate relationship = 
                    tRequirement.getRelationship();
                return relationship != null ? relationship.getElement().getName() : "";
            default:
                return null;
        }
    }

    private static String resolveTRequirementDefinitionProperty(ModelElement context, String propertyName) {
        TRequirementDefinition tRequirementDefinition = TRequirementDefinition.safeInstantiate((Class) context);
        switch (propertyName) {
            // links read with ModelLinks, not the proxy getters: node types deployed from a model component
            // (MyrtusNodeTypes) lost the role tag the getters require, and their requirements came out empty
            case "node":
                return ToscaNames.typeName(ModelLinks.target(context, "nodeType", TNodeType::canInstantiate));
            case "capability":
                return ToscaNames.typeName(ModelLinks.target(context, "capability", TCapabilityType::canInstantiate));
            case "relationshipType":
                return ToscaNames.typeName(
                        ModelLinks.target(context, "relationshipType", TRelationshipType::canInstantiate));
            case "lowerBound":
                return tRequirementDefinition.getLowerBound();
            case "upperBound":
                return tRequirementDefinition.getUpperBound();
            default:
                return null;
        }
    }

    private static String resolveTRelationshipTemplateProperty(ModelElement context, String propertyName) {
        if ("type".equals(propertyName)) {
            TRelationshipType relationshipType = fr.softeam.toscadesigner.api.tosca.standard.association.TRelationshipTemplate
                    .safeInstantiate((Association) context).getRelationshipType();
            return relationshipType != null ? ToscaNames.typeName(relationshipType.getElement()) : null;
        }
        return null;
    }

    private static String resolveTNodeTemplateProperty(ModelElement context, String propertyName) {
        if ("nodeType".equals(propertyName)) {
            // the name under which the type is declared (TNodeType.hbs), not targetNamespace + name: the
            // normative types of ToscaLibrary have no targetNamespace and came out as ".Compute"
            TNodeType nodeType = TNodeTemplate.safeInstantiate((Class) context).getNodeType();
            return nodeType != null ? ToscaNames.typeName(nodeType.getElement()) : null;
        }
        return null;
    }

    private static String resolveTCapabilityDefinitionProperty(ModelElement context, String propertyName) {
        if ("capabilityType".equals(propertyName)) {
            return ToscaNames.typeName(ModelLinks.target(context, "capabilityType", TCapabilityType::canInstantiate));
        }
        return null;
    }

    private static String resolveTPolicyProperty(ModelElement context, String propertyName) {
        TPolicy tPolicy = TPolicy.safeInstantiate((Class) context);
        switch (propertyName) {
            case "type":
                fr.softeam.toscadesigner.api.tosca.standard.class_.TPolicyType type = tPolicy.getType();
                return type != null ? ToscaNames.typeName(type.getElement()) : null;
            case "policyTargets":
                java.util.List<TNodeTemplate> targets = tPolicy.getTargets();
                return targets.stream()
                        .map(t -> ToscaNames.yamlKey(t.getElement().getName()))
                        .collect(java.util.stream.Collectors.joining(", "));
            default:
                return null;
        }
    }
}
