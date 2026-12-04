package fr.softeam.toscadesigner.export.util;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.modelio.api.modelio.model.IModelingSession;
import org.modelio.metamodel.uml.infrastructure.ModelElement;
import org.modelio.metamodel.uml.infrastructure.ModelTree;
import org.modelio.metamodel.uml.statik.Class;
import org.modelio.vcore.smkernel.mapi.MObject;

import fr.softeam.toscadesigner.api.tosca.standard.class_.TGroup;
import fr.softeam.toscadesigner.api.tosca.standard.class_.TNodeTemplate;
import fr.softeam.toscadesigner.api.tosca.standard.class_.TNodeType;
import fr.softeam.toscadesigner.export.checker.NodeTypeChecker;
import fr.softeam.toscadesigner.export.checker.TopologyTemplateChecker;
import fr.softeam.toscadesigner.impl.ToscaDesignerModule;

/**
 * Resolves TOSCA node types by their qualified name ({@code <package>.<type>}, as exported), wherever they
 * live: in the project or in a deployed model component (e.g. the MyrtusNodeTypes RAMC).
 */
public final class NodeTypeResolver {

    private NodeTypeResolver() {
        // Utility class - no instances
    }

    /** Qualified TOSCA name of a node type, as declared by TNodeType.hbs ({@link ToscaNames#typeName}). */
    public static String qualifiedName(Class nodeType) {
        return ToscaNames.typeName(nodeType);
    }

    /**
     * Node templates of a topology template: its own, and those of its groups (TGroup.hbs writes them too),
     * in model order.
     */
    public static List<TNodeTemplate> nodeTemplates(MObject topology) {
        List<TNodeTemplate> result = new ArrayList<>();
        for (MObject element : topology.getCompositionChildren()) {
            if (element instanceof Class && TNodeTemplate.canInstantiate(element)) {
                result.add(TNodeTemplate.safeInstantiate((Class) element));
            } else if (element instanceof Class && TGroup.canInstantiate(element)) {
                result.addAll(nodeTemplates(element));
            }
        }
        return result;
    }

    /** Namespace part of a qualified name ("eu.myrtus.MyrtusCompute" -> "eu.myrtus"). */
    public static String namespaceOf(String qualifiedName) {
        int dot = qualifiedName.lastIndexOf('.');
        return dot > 0 ? qualifiedName.substring(0, dot) : "";
    }

    /** Local name part of a qualified name ("eu.myrtus.MyrtusCompute" -> "MyrtusCompute"). */
    public static String localNameOf(String qualifiedName) {
        return qualifiedName.substring(qualifiedName.lastIndexOf('.') + 1);
    }

    /** True for TOSCA normative types, which never need to be packaged or imported. */
    public static boolean isNormative(String qualifiedName) {
        return qualifiedName == null || qualifiedName.trim().isEmpty() || qualifiedName.startsWith("tosca.");
    }

    /** All node types visible in the session (project and model components), by qualified name. */
    public static Map<String, Class> allNodeTypes() {
        IModelingSession session = ToscaDesignerModule.getInstance().getModuleContext().getModelingSession();
        NodeTypeChecker checker = new NodeTypeChecker();
        Map<String, Class> result = new HashMap<>();
        for (Class c : session.findByClass(Class.class)) {
            if (checker.isTypeOf(c)) {
                result.putIfAbsent(qualifiedName(c), c);
            }
        }
        return result;
    }

    /**
     * Qualified names of the node types that the requirement definitions of {@code nodeType} name in
     * {@code node:} (e.g. eu.myrtus.MyrtusCompute for the host requirement of eu.myrtus.MyrtusSWComponent),
     * normative tosca.* types excluded. The CSAR must import and package them: a parser resolves them.
     */
    public static List<String> requirementNodeTypes(Class nodeType) {
        List<String> result = new ArrayList<>();
        for (MObject holder : nodeType.getCompositionChildren()) {
            if (!(holder instanceof ModelElement)
                    || !((ModelElement) holder).isStereotyped("ToscaDesigner", "TRequirementDefinitionType")) {
                continue;
            }
            for (MObject child : holder.getCompositionChildren()) {
                if (child instanceof ModelElement
                        && ((ModelElement) child).isStereotyped("ToscaDesigner", "TRequirementDefinition")) {
                    String node = PropertyResolver.resolveProperty((ModelElement) child, "node");
                    if (!isNormative(node) && !result.contains(node.trim())) {
                        result.add(node.trim());
                    }
                }
            }
        }
        return result;
    }

    /**
     * Node types that the node types and topology templates directly owned by {@code toscaModel} depend on
     * but that are defined elsewhere (e.g. in a model component): parents ({@code derivedFrom}), node types
     * named by requirement definitions ({@code node:}) and node template types, followed transitively.
     * Normative tosca.* types are excluded.
     */
    public static List<Class> externalDependencies(ModelTree toscaModel) {
        NodeTypeChecker nodeTypeChecker = new NodeTypeChecker();
        TopologyTemplateChecker topologyChecker = new TopologyTemplateChecker();
        Set<String> owned = new HashSet<>();
        Deque<String> pending = new ArrayDeque<>();
        for (MObject child : toscaModel.getCompositionChildren()) {
            if (nodeTypeChecker.isTypeOf(child)) {
                owned.add(qualifiedName((Class) child));
                pending.add(Objects2.nullToEmpty(PropertyResolver.resolveProperty((Class) child, "derivedFrom")));
                pending.addAll(requirementNodeTypes((Class) child));
            } else if (topologyChecker.isTypeOf(child)) {
                for (TNodeTemplate template : nodeTemplates(child)) {
                    TNodeType type = template.getNodeType();
                    if (type != null) {
                        pending.add(qualifiedName(type.getElement()));
                    }
                }
            }
        }
        Map<String, Class> all = allNodeTypes();
        Set<String> seen = new HashSet<>(owned);
        List<Class> result = new ArrayList<>();
        while (!pending.isEmpty()) {
            String name = pending.poll().trim();
            if (isNormative(name) || !seen.add(name)) {
                continue;
            }
            Class type = all.get(name);
            if (type != null) {
                result.add(type);
                pending.add(Objects2.nullToEmpty(PropertyResolver.resolveProperty(type, "derivedFrom")));
                pending.addAll(requirementNodeTypes(type));
            }
        }
        return result;
    }

    private static final class Objects2 {
        static String nullToEmpty(String s) {
            return s == null ? "" : s;
        }
    }
}
