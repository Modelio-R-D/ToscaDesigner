package fr.softeam.toscadesigner.handlers.commands;

import java.io.File;
import java.util.List;

import org.eclipse.jface.dialogs.MessageDialog;
import org.eclipse.swt.custom.BusyIndicator;
import org.eclipse.swt.program.Program;
import org.eclipse.swt.widgets.Display;
import org.eclipse.swt.widgets.Shell;
import org.modelio.api.module.IModule;
import org.modelio.api.module.command.DefaultModuleCommandHandler;
import org.modelio.api.module.context.log.ILogService;
import org.modelio.vcore.smkernel.mapi.MObject;

import fr.softeam.toscadesigner.audit.CsarAudit;
import fr.softeam.toscadesigner.audit.ToscaAudit;
import fr.softeam.toscadesigner.audit.TopologyAuditor;

/**
 * "Audit topology": checks the model's topologies for architectural risks and opens the HTML report in the
 * browser. Nothing to configure, and the model is only read.
 */
public class AuditTopologyCommand extends DefaultModuleCommandHandler {

    @Override
    public void actionPerformed(List<MObject> selectedObjects, IModule module) {
        ILogService logger = module.getModuleContext().getLogService();
        Shell shell = Display.getCurrent().getActiveShell();
        if (selectedObjects == null || selectedObjects.size() != 1) {
            MessageDialog.openError(shell, "Audit topology", "Select one TOSCA model.");
            return;
        }
        MObject model = selectedObjects.get(0);
        File report = TopologyAuditor.defaultReportFile(model);
        Exception[] failure = new Exception[1];
        @SuppressWarnings("unchecked")
        List<CsarAudit.TopologyResult>[] results = new List[1];
        BusyIndicator.showWhile(Display.getCurrent(), () -> {
            try {
                results[0] = TopologyAuditor.audit(model, report.getPath(), logger);
            } catch (Exception ex) {
                failure[0] = ex;
            }
        });
        if (failure[0] != null) {
            logger.error(failure[0]);
            MessageDialog.openError(shell, "Audit topology", "The audit failed: " + failure[0].getMessage());
            return;
        }
        int critical = 0;
        int warning = 0;
        int info = 0;
        for (CsarAudit.TopologyResult r : results[0]) {
            critical += r.count(ToscaAudit.Severity.CRITICAL);
            warning += r.count(ToscaAudit.Severity.WARNING);
            info += r.count(ToscaAudit.Severity.INFO);
        }
        logger.info(String.format("TOSCA audit: %d critical, %d warning, %d info. Report: %s", critical, warning, info,
                report));
        if (!Program.launch(report.getAbsolutePath())) {
            MessageDialog.openInformation(shell, "Audit topology", String.format(
                    "%d critical, %d warning, %d info.%n%nReport: %s", critical, warning, info, report));
        }
    }
}
