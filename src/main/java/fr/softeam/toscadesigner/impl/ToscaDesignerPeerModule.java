package fr.softeam.toscadesigner.impl;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import com.modeliosoft.modelio.javadesigner.annotations.objid;
import org.modelio.api.module.context.configuration.IModuleAPIConfiguration;
import org.modelio.vbasic.version.Version;
import org.modelio.vcore.smkernel.mapi.MObject;

import fr.softeam.toscadesigner.api.IToscaDesignerPeerModule;
import fr.softeam.toscadesigner.audit.CsarAudit;
import fr.softeam.toscadesigner.audit.ToscaAudit;
import fr.softeam.toscadesigner.audit.TopologyAuditor;
import fr.softeam.toscadesigner.export.CsarFileGenerator;
import fr.softeam.toscadesigner.export.checker.TServiceTemplateChecker;
import fr.softeam.toscadesigner.export.checker.ToscaModelChecker;

@objid ("483febc5-912f-4855-87ab-978908d6e762")
public class ToscaDesignerPeerModule implements IToscaDesignerPeerModule {
    @objid ("523199a1-6406-4802-b3c1-4844597e8b3e")
    private IModuleAPIConfiguration peerConfiguration;

    @objid ("cd208989-cd06-44fe-a4d5-6525cec196f3")
    private ToscaDesignerModule module = null;

    @objid ("66bbce75-6ed9-4b6c-9942-5d563d773b94")
    public  ToscaDesignerPeerModule(final ToscaDesignerModule module, final IModuleAPIConfiguration peerConfiguration) {
        this.module = module;
        this.peerConfiguration = peerConfiguration;
    }

    @objid ("0d69d19f-dc8e-4651-aa8a-edab3ad5cc3e")
    public IModuleAPIConfiguration getConfiguration() {
        return this.peerConfiguration;
    }

    @objid ("31d25c75-ec7c-4667-bc2d-57c1f83f62f1")
    public String getDescription() {
        return this.module.getDescription();
    }

    @objid ("aec01f1b-9749-4c2f-ae39-ea4afdd8f7c8")
    public String getName() {
        return this.module.getName();
    }

    @objid ("8a27d4ef-ff55-42cd-9929-1c163e695ef9")
    public Version getVersion() {
        return this.module.getVersion();
    }

    @Override
    public List<String> exportCsar(MObject toscaModel, String filePath) throws IOException {
        CsarFileGenerator generator = newCsarGenerator(toscaModel, filePath);
        return generator.writeCsar(toscaModel, filePath);
    }

    @Override
    public Map<String, List<String>> exportCsarReport(MObject toscaModel, String filePath) throws IOException {
        CsarFileGenerator generator = newCsarGenerator(toscaModel, filePath);
        Map<String, List<String>> report = new LinkedHashMap<>();
        report.put("problems", generator.writeCsar(toscaModel, filePath));
        report.put("toComplete", generator.getToComplete());
        return report;
    }

    /** A generator for exporting {@code toscaModel} to {@code filePath}, once both are checked. */
    private CsarFileGenerator newCsarGenerator(MObject toscaModel, String filePath) throws IOException {
        if (toscaModel == null || !(new ToscaModelChecker().isTypeOf(toscaModel)
                || new TServiceTemplateChecker().isTypeOf(toscaModel))) {
            throw new IllegalArgumentException("not a <<ToscaModel>> or <<TServiceTemplate>> package: "
                    + CsarFileGenerator.describeObjectStatic(toscaModel));
        }
        if (filePath == null || filePath.isEmpty()) {
            throw new IllegalArgumentException("no file path given");
        }
        File parent = new File(filePath).getAbsoluteFile().getParentFile();
        if (parent != null && !parent.isDirectory() && !parent.mkdirs()) {
            throw new IOException("cannot create folder " + parent);
        }
        return new CsarFileGenerator(this.module.getModuleContext().getLogService());
    }

    @Override
    public List<String> auditTopology(MObject toscaModel, String htmlPath) throws IOException {
        if (toscaModel == null || !(new ToscaModelChecker().isTypeOf(toscaModel)
                || new TServiceTemplateChecker().isTypeOf(toscaModel))) {
            throw new IllegalArgumentException("not a <<ToscaModel>> or <<TServiceTemplate>> package: "
                    + CsarFileGenerator.describeObjectStatic(toscaModel));
        }
        List<String> lines = new ArrayList<>();
        for (CsarAudit.TopologyResult r : TopologyAuditor.audit(toscaModel, htmlPath,
                this.module.getModuleContext().getLogService())) {
            for (ToscaAudit.Finding f : r.findings) {
                lines.add(f.toString());
            }
        }
        return lines;
    }

    @objid ("5c2b8879-737f-432d-8551-83e6dfe2b29b")
    void init() {
        
    }

}
