package fr.softeam.toscadesigner.handlers.tools;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.eclipse.draw2d.geometry.Rectangle;
import org.modelio.api.modelio.diagram.IDiagramGraphic;
import org.modelio.api.modelio.diagram.IDiagramHandle;
import org.modelio.api.modelio.diagram.tools.standard.GenericBoxTool;
import org.modelio.metamodel.uml.infrastructure.ModelElement;
import org.modelio.vcore.smkernel.mapi.MObject;

/**
 * Palette tool for the TOSCA containers (Requirements, Capabilities, Deployment Artifacts, Constraints, Policies...)
 * and their entries: Modelio's generic box tool, then the new symbol lists its content.
 * <p>
 * The TOSCA style shows the embedded elements of every class as a diagram, which node templates and node types need
 * to show their containers as nested boxes. In a container it leaves the box empty: its entries (e.g. "+host" in a
 * Requirements box) only appear once each is placed in it by hand. Here the symbol shows them as a list, with their
 * stereotype as an icon, as in the hand-made models (Symbol view, embedded elements zone). The rest of the symbol's
 * look comes from the TOSCA style.
 */
public class ListBoxTool extends GenericBoxTool {

    /** Symbol properties of a container (style keys of a class symbol). */
    public static final Map<String, String> LIST_DISPLAY = new LinkedHashMap<>();
    static {
        LIST_DISPLAY.put("CLASS_INNERVIEWMODE", "LIST");
        LIST_DISPLAY.put("CLASS_INNER_SHOWSTEREOTYPES", "ICON");
    }

    @Override
    protected void postConfigure(IDiagramHandle diagramHandle, IDiagramGraphic parent, Rectangle rect,
            ModelElement element, MObject owner, List<IDiagramGraphic> graphics) {
        super.postConfigure(diagramHandle, parent, rect, element, owner, graphics);
        if (graphics == null) {
            return;
        }
        for (IDiagramGraphic graphic : graphics) {
            for (Map.Entry<String, String> e : LIST_DISPLAY.entrySet()) {
                graphic.setProperty(e.getKey(), e.getValue());
            }
        }
    }
}
