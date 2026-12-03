package fr.softeam.toscadesigner.export.util;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

import org.modelio.metamodel.uml.infrastructure.ModelElement;
import org.modelio.metamodel.uml.statik.Classifier;
import org.modelio.metamodel.uml.statik.Package;
import org.modelio.vcore.smkernel.mapi.MObject;

/**
 * The names TOSCA Designer writes: TOSCA names of types, names of the files in a CSAR, and YAML keys. Every
 * template and resolver uses these, so a type is referenced by the name under which it is declared.
 */
public final class ToscaNames {

    /** Top-level package of the TOSCA normative types in the ToscaLibrary model component. */
    public static final String NORMATIVE_ROOT = "tosca";

    private ToscaNames() {
        // Utility class
    }

    /**
     * TOSCA name of a type (node, capability, relationship, policy, artifact... type), {@code null} for
     * {@code null}.
     * <ul>
     * <li>A normative type of the ToscaLibrary model component, which keeps them in plain packages
     * {@code tosca > nodes | capabilities | relationships | ...}: {@code tosca.<package path>.<Name>}, with the
     * first letter of the name upper-case as in the TOSCA specification (the library has {@code hostedOn}),
     * e.g. {@code tosca.nodes.Compute}, {@code tosca.relationships.HostedOn}.</li>
     * <li>Any other type: its owner's name, a dot, its name, e.g. {@code eu.myrtus.MyrtusCompute} for a type in
     * the {@code <<ToscaModel>> eu.myrtus} package. That is the key under which TNodeType.hbs declares it.</li>
     * </ul>
     */
    public static String typeName(ModelElement type) {
        if (type == null) {
            return null;
        }
        List<String> path = normativePath(type);
        if (path != null) {
            path.add(capitalize(type.getName()));
            return String.join(".", path);
        }
        MObject owner = type.getCompositionOwner();
        return owner != null ? owner.getName() + "." + type.getName() : type.getName();
    }

    /** True for a type of the ToscaLibrary normative packages ({@code tosca > ...}). */
    public static boolean isNormativeType(ModelElement type) {
        return type != null && normativePath(type) != null;
    }

    /**
     * {@code [tosca, <package>, ...]} for an element of the normative packages (owners up to a top-level
     * {@code tosca} package, through packages and classifiers such as group types), else {@code null}.
     */
    private static List<String> normativePath(ModelElement type) {
        List<String> path = new ArrayList<>();
        MObject owner = type.getCompositionOwner();
        while (owner instanceof Package || owner instanceof Classifier) {
            path.add(0, owner.getName());
            MObject next = owner.getCompositionOwner();
            if (owner instanceof Package && !(next instanceof Package || next instanceof Classifier)) {
                // top-level package of its model fragment
                return NORMATIVE_ROOT.equals(owner.getName()) && path.size() > 1 ? path : null;
            }
            owner = next;
        }
        return null;
    }

    private static String capitalize(String name) {
        if (name == null || name.isEmpty()) {
            return name;
        }
        return name.substring(0, 1).toUpperCase(Locale.ROOT) + name.substring(1);
    }

    private static final Pattern UNSAFE_FILE_CHARS = Pattern.compile("[^A-Za-z0-9._-]+");

    /**
     * Name of the definitions file of {@code element} in a CSAR: its name, with every run of characters other
     * than letters, digits, '.', '_' and '-' replaced by '_' (no spaces, no '/' or ':' that would make folders
     * or invalid names), plus ".tosca".
     */
    public static String fileName(ModelElement element) {
        return fileName(element.getName());
    }

    /** {@link #fileName(ModelElement)} for a name. */
    public static String fileName(String name) {
        String safe = UNSAFE_FILE_CHARS.matcher(name == null ? "" : name.trim()).replaceAll("_");
        if (safe.isEmpty() || safe.matches("[._]+")) {
            safe = "unnamed";
        }
        return safe + ".tosca";
    }

    /** Words YAML 1.1/1.2 parsers read as booleans or null when unquoted. */
    private static final Set<String> YAML_RESERVED = new HashSet<>(Arrays.asList("y", "yes", "n", "no", "true",
            "false", "on", "off", "null", "~"));

    /** A plain YAML scalar that reads back as the same string: identifier-like, dots, dashes, slashes... */
    private static final Pattern PLAIN = Pattern.compile("[A-Za-z_./][A-Za-z0-9_.\\-/@]*(:[A-Za-z0-9_.\\-/@]+)*");

    /**
     * A name as a YAML key (or a name-like value): as is when YAML reads it back unchanged (e.g.
     * {@code web_server}, {@code eu.myrtus.MyrtusCompute}), else double-quoted (e.g. {@code "Edge node: 1"},
     * {@code "#tag"}, {@code "yes"}). Null and empty become {@code ""}.
     */
    public static String yamlKey(Object name) {
        String text = name == null ? "" : name.toString();
        if (PLAIN.matcher(text).matches() && !YAML_RESERVED.contains(text.toLowerCase(Locale.ROOT))) {
            return text;
        }
        return YamlFormatter.formatQuoted(text);
    }
}
