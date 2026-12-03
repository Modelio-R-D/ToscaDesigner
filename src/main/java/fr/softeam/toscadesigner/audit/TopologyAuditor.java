package fr.softeam.toscadesigner.audit;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.util.List;

import org.modelio.api.module.context.log.ILogService;
import org.modelio.metamodel.uml.infrastructure.ModelElement;
import org.modelio.vcore.smkernel.mapi.MObject;

import fr.softeam.toscadesigner.export.CsarFileGenerator;
import fr.softeam.toscadesigner.export.util.ExportFiles;

/** Audits a TOSCA model: generates its CSAR in a temporary file, audits every topology, writes the HTML report. */
public final class TopologyAuditor {

    private TopologyAuditor() {
    }

    /**
     * @param toscaModel a {@code <<ToscaModel>>} or {@code <<TServiceTemplate>>} package
     * @param htmlPath the report to write
     * @return the audit of each topology
     */
    public static List<CsarAudit.TopologyResult> audit(MObject toscaModel, String htmlPath, ILogService logger)
            throws IOException {
        File csar = File.createTempFile("tosca-audit-", ".csar");
        try {
            new CsarFileGenerator(logger).writeCsar(toscaModel, csar.getAbsolutePath());
            List<CsarAudit.TopologyResult> results = CsarAudit.auditCsar(csar.getAbsolutePath());
            String name = toscaModel instanceof ModelElement ? ((ModelElement) toscaModel).getName() : "TOSCA model";
            File html = new File(htmlPath).getAbsoluteFile();
            if (html.getParentFile() != null) {
                html.getParentFile().mkdirs();
            }
            ExportFiles.writeUtf8(html.getPath(), AuditHtmlReport.render(name, results));
            return results;
        } finally {
            Files.deleteIfExists(csar.toPath());
        }
    }

    /** Default report location: {@code <temp>/ToscaDesigner/<model>_audit.html}. */
    public static File defaultReportFile(MObject toscaModel) {
        String name = toscaModel instanceof ModelElement ? ((ModelElement) toscaModel).getName() : "tosca";
        String safe = name.replaceAll("[^A-Za-z0-9._-]+", "_");
        return new File(new File(System.getProperty("java.io.tmpdir"), "ToscaDesigner"), safe + "_audit.html");
    }
}
