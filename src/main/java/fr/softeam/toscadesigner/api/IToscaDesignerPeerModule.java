package fr.softeam.toscadesigner.api;

import java.io.IOException;
import java.util.List;
import java.util.Map;

import com.modeliosoft.modelio.javadesigner.annotations.objid;
import org.modelio.api.module.IPeerModule;
import org.modelio.vcore.smkernel.mapi.MObject;

@objid ("0b3043c0-695b-42e5-a69a-8298dc63b89c")
public interface IToscaDesignerPeerModule extends IPeerModule {
    @objid ("40e56225-331d-4513-ba49-a71b06c20f83")
    public static final String MODULE_NAME = "ToscaDesigner";

    @objid ("c4c43a05-9347-486a-856d-1adce593d9d7")
    public static final String TOSCA_STYLE = "ToscaStyle";

    /**
     * Export a TOSCA model as a CSAR file, like the "Generate CSAR" command but without any dialog, so that
     * scripts (ScriptServer, CI) can call it. The TOSCA version is the project's (module parameter ToscaVersion,
     * 1.3 by default). The model is only read.
     * @param toscaModel the package the command runs on: stereotyped {@code <<ToscaModel>>} or {@code <<TServiceTemplate>>}
     * @param filePath the .csar file to write; missing parent folders are created, an existing file is replaced
     * @return the problems found in the generated files, one line each, e.g.
     *         {@code "TrafficApplication.tosca, line 162: found duplicate key con_AttachesTo_2"}; empty if every
     *         definitions file is valid YAML without duplicate keys. The file is written either way: callers
     *         decide whether a problem is fatal (the menu command shows them in a warning).
     * @throws IllegalArgumentException if {@code toscaModel} is not such a package
     * @throws IOException if the file cannot be written; a partly written file is deleted
     */
    List<String> exportCsar(MObject toscaModel, String filePath) throws IOException;

    /**
     * Export a TOSCA model as a CSAR file like {@link #exportCsar}, and also say what whoever deploys it must
     * complete. The model names the files of its deployment artifacts (configuration files, certificates...)
     * but does not hold them: each one that belongs in the CSAR is written as an empty placeholder, the others
     * are files the target host provides. This is deployment information left for later, not a problem.
     * @param toscaModel the package the command runs on: stereotyped {@code <<ToscaModel>>} or {@code <<TServiceTemplate>>}
     * @param filePath the .csar file to write; missing parent folders are created, an existing file is replaced
     * @return two lists of lines: {@code "problems"}, as returned by {@link #exportCsar}, and {@code "toComplete"},
     *         e.g. {@code "Replace the empty placeholder servicetemplates/.../nginx.conf with the real file
     *         (artifact 'nginx.conf' of node template 'MyrtusProxy_0')"}; empty lists if there is nothing to report
     * @throws IllegalArgumentException if {@code toscaModel} is not such a package
     * @throws IOException if the file cannot be written; a partly written file is deleted
     */
    Map<String, List<String>> exportCsarReport(MObject toscaModel, String filePath) throws IOException;

    /**
     * Audit the topologies of a TOSCA model for architectural risks (CPU architectures, memory, accelerators,
     * orchestration, redundancy, scaling), like the "Audit topology" command but without opening a browser.
     * @param toscaModel a {@code <<ToscaModel>>} or {@code <<TServiceTemplate>>} package
     * @param htmlPath the HTML report to write
     * @return the findings, one line each, e.g. {@code "CRITICAL ARCH-001 rpi: ARMv7 32-bit — no 64-bit Docker support"}
     * @throws IllegalArgumentException if {@code toscaModel} is not such a package
     */
    List<String> auditTopology(MObject toscaModel, String htmlPath) throws IOException;
}

