package fr.softeam.toscadesigner.export.util;

import java.util.function.Predicate;

import org.modelio.metamodel.uml.infrastructure.Dependency;
import org.modelio.metamodel.uml.infrastructure.ModelElement;
import org.modelio.metamodel.uml.infrastructure.Stereotype;
import org.modelio.metamodel.uml.infrastructure.TagParameter;
import org.modelio.metamodel.uml.infrastructure.TaggedValue;

/**
 * Reads TOSCA links (node type, capability, relationship type...) the way the proxies do, but also from model
 * components. A link is a {@code <<ModelerModule::MDAAssocDep>>} dependency whose {@code MDAAssocDepRole}
 * tagged value names its role; the proxies require that tag. Model components (RAMC) packaged before 0.6.01
 * lost it: their dependencies keep only their name, which the proxies' setters make equal to the role. So a
 * dependency with no role tag is read as having its name for role.
 */
public final class ModelLinks {

    static final String MDA_ASSOC_DEP = "MDAAssocDep";

    static final String ROLE_TAG = "MDAAssocDepRole";

    private ModelLinks() {
        // Utility class
    }

    /**
     * The target of the first {@code role} link of {@code source} that {@code accepts}, {@code null} if none.
     */
    public static ModelElement target(ModelElement source, String role, Predicate<ModelElement> accepts) {
        if (source == null) {
            return null;
        }
        for (Dependency dependency : source.getDependsOnDependency()) {
            ModelElement target = dependency.getDependsOn();
            if (target != null && isLink(dependency) && role.equals(roleOf(dependency))
                    && (accepts == null || accepts.test(target))) {
                return target;
            }
        }
        return null;
    }

    private static boolean isLink(Dependency dependency) {
        for (Stereotype stereotype : dependency.getExtension()) {
            if (MDA_ASSOC_DEP.equals(stereotype.getName())) {
                return true;
            }
        }
        return false;
    }

    /** The role tag's value, else (a dependency from a model component that lost it) the dependency's name. */
    private static String roleOf(Dependency dependency) {
        for (TaggedValue tag : dependency.getTag()) {
            if (tag.getDefinition() != null && ROLE_TAG.equals(tag.getDefinition().getName())) {
                for (TagParameter parameter : tag.getActual()) {
                    return parameter.getValue();
                }
                return "";
            }
        }
        return dependency.getName();
    }
}
