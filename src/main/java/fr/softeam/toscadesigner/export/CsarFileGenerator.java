package fr.softeam.toscadesigner.export;

import java.io.FileOutputStream;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;
import com.github.jknack.handlebars.HandlebarsException;
import com.modeliosoft.modelio.javadesigner.annotations.objid;
import org.eclipse.jface.dialogs.MessageDialog;
import org.eclipse.swt.widgets.Display;
import org.modelio.api.module.context.log.ILogService;
import org.modelio.metamodel.uml.infrastructure.ModelTree;
import org.modelio.vcore.smkernel.mapi.MObject;

import fr.softeam.toscadesigner.export.util.ExportErrorHandler;
import fr.softeam.toscadesigner.export.util.ExportFiles;
import fr.softeam.toscadesigner.export.util.NodeTypeResolver;
import fr.softeam.toscadesigner.export.util.YamlChecker;
import fr.softeam.toscadesigner.export.checker.NodeTypeChecker;
import fr.softeam.toscadesigner.export.checker.TopologyTemplateChecker;

@objid ("a5b394f4-d77e-46cc-b636-a67931ee5fe8")
public class CsarFileGenerator extends AbstractToscaFileGenerator {
    @objid ("1262333c-b8c6-478a-afca-ad376e525aa6")
    private static final String[] CSAR_FILE_EXTENSIONS = { "*.csar" };

    @objid ("85b1c04d-d7bb-4a3e-870a-ad39c5803f85")
    public  CsarFileGenerator(ILogService logger) {
        setLogger(logger);
    }

    @objid ("01ec2a85-d9ae-4feb-8820-0041e8b9f90b")
    @Override
    protected String[] getFileExtensions() {
        return CSAR_FILE_EXTENSIONS;
    }

    @objid ("68c5dbf7-48b7-42a6-bf67-eaab2e2c9c6d")
    @Override
    public void generateContent(MObject toscaModel) throws IOException {
        try {
            String filePath = saveToFile(CSAR_FILE_EXTENSIONS, "CSAR file");

            if (filePath != null) {
                List<String> problems = writeCsar(toscaModel, filePath);
                if (problems.isEmpty()) {
                    MessageDialog.openInformation(Display.getCurrent().getActiveShell(), "Success",
                            "CSAR file generated successfully");
                } else {
                    MessageDialog.openWarning(Display.getCurrent().getActiveShell(), PROBLEMS_TITLE,
                            problemsMessage(problems));
                }
        } else {
        // user cancelled save dialog
        logInfo("CSAR generation cancelled by user (no file path selected)");
            }
        } catch (IOException e) {
        ExportErrorHandler.handleIoException(getLogger(), e, getFileType(), null, toscaModel, this.getClass());
        throw e;
        } catch (HandlebarsException ex) {
           ExportErrorHandler.handleHandlebarsException(getLogger(), ex, getFileType(), toscaModel, this.getClass());
           } catch (NullPointerException ex) {
           ExportErrorHandler.handleNullPointerException(getLogger(), ex, getFileType(), toscaModel, this.getClass());
           }
    }

    /** Title of the warning shown instead of "Success" when generated files are not valid YAML. */
    public static final String PROBLEMS_TITLE = "CSAR file generated with problems";

    /** Problems found in the generated files of the CSAR being written (see {@link #writeCsar}). */
    private final List<String> problems = new ArrayList<>();

    /**
     * Write the CSAR of {@code toscaModel} to {@code filePath}, without any dialog: the part of
     * {@link #generateContent} that scripts and the peer API use. Errors are not reported in a dialog but
     * thrown; a partly written file is deleted.
     * @return the problems found in the generated files (each definitions file must be valid YAML, without
     *         duplicate keys), one line each; empty if none. The file is written either way.
     */
    public List<String> writeCsar(MObject toscaModel, String filePath) throws IOException {
        this.problems.clear();
        java.io.File file = new java.io.File(filePath);
        try (FileOutputStream fos = new FileOutputStream(file);
                ZipOutputStream zos = new ZipOutputStream(fos)) {
            for (String directory : new String[] { "_definitions/", "nodetypes/", "servicetemplates/",
                    "TOSCA-Metadata/" }) {
                zos.putNextEntry(new ZipEntry(directory));
                zos.closeEntry();
            }
            addToscaMetadata(zos, toscaModel);
            addDefinitions(zos, toscaModel);
            addNodeTypes(zos, toscaModel);
            addServiceTemplates(zos, toscaModel);
        } catch (IOException | RuntimeException e) {
            file.delete();
            throw e;
        }
        logInfo("CSAR file written: " + filePath);
        for (String problem : this.problems) {
            logWarning("CSAR " + filePath + ": " + problem);
        }
        return new ArrayList<>(this.problems);
    }

    /** The warning text for {@code problems}: what is wrong, and what to do. */
    public static String problemsMessage(List<String> problems) {
        StringBuilder message = new StringBuilder("The CSAR file was written, but an orchestrator may reject it "
                + "or silently drop elements: these generated files are not valid YAML.\n\n");
        for (String problem : problems) {
            message.append("- ").append(problem).append("\n");
        }
        return message.append("\nA duplicate key usually means two elements with the same name in one "
                + "topology (node templates, relationship templates, policies...): rename one and export again.")
                .toString();
    }

    private void addChecked(ZipOutputStream zos, String fileName, String content) throws IOException {
        String problem = YamlChecker.check(fileName, content);
        if (problem != null) {
            this.problems.add(problem);
        }
        zos.putNextEntry(new ZipEntry("_definitions/" + fileName));
        zos.write(ExportFiles.utf8(content));
        zos.closeEntry();
    }

    @objid ("c3e89048-1631-400c-8072-b5a40aa8d57c")
    private void addToscaMetadata(ZipOutputStream zos, MObject toscaModel) throws IOException {
        ZipEntry entry = new ZipEntry("TOSCA-Metadata/TOSCA.meta");
        zos.putNextEntry(entry);
        String metadataContent;
        if (getToscaVersion() == ToscaVersion.V2_0) {
            // TOSCA 2.0 (17.2): block_0 starts with CSAR-Version 2.0, TOSCA-Meta-File-Version is gone, and
            // Entry-Definitions names a definitions file, not a directory.
            metadataContent = "CSAR-Version: 2.0\n" + "Created-By: Modelio MYRTUS TOSCA Designer\n";
            String entryDefinitions = findEntryDefinitions(toscaModel);
            if (entryDefinitions != null) {
                metadataContent += "Entry-Definitions: " + entryDefinitions + "\n";
            }
        } else {
            metadataContent = "TOSCA-Meta-File-Version: 1.0\n" + "CSAR-Version: 1.1\n"
                    + "Created-By: Modelio MYRTUS TOSCA Designer\n" + "Entry-Definitions: _definitions/\n";
        }
        zos.write(ExportFiles.utf8(metadataContent));
        zos.closeEntry();
    }

    /**
     * Path of the file a TOSCA 2.0 orchestrator should start from: the first topology template of the model,
     * else its first node type, else {@code null}. Must match the names written by {@link #addDefinitions}.
     */
    private String findEntryDefinitions(MObject toscaModel) {
        if (!(toscaModel instanceof ModelTree)) {
            return null;
        }
        String firstNodeType = null;
        for (MObject element : ((ModelTree) toscaModel).getCompositionChildren()) {
            if (new TopologyTemplateChecker().isTypeOf(element)) {
                return "_definitions/" + element.getName() + ".tosca";
            }
            if (firstNodeType == null && new NodeTypeChecker().isTypeOf(element)) {
                firstNodeType = "_definitions/" + element.getName() + ".tosca";
            }
        }
        return firstNodeType;
    }

    @objid ("7897a1e1-90ae-4d93-8b7b-da0fcc8e7b70")
    private void addDefinitions(ZipOutputStream zos, MObject toscaModel) throws IOException {
        if (!(toscaModel instanceof ModelTree)) {
            logInfo("toscaModel is not an instance of ModelTree");
            return;
        }

        ModelTree modelPackage = (ModelTree) toscaModel;

        for (MObject element : modelPackage.getCompositionChildren()) {
            if (new NodeTypeChecker().isTypeOf(element) ||
                    new TopologyTemplateChecker().isTypeOf(element)) {
                addChecked(zos, element.getName() + ".tosca", renderTemplate(handlebars, element));
            }
        }

        // Node types used by this model but defined elsewhere (e.g. in the MyrtusNodeTypes model
        // component): package them too, so that every import of the CSAR resolves.
        for (org.modelio.metamodel.uml.statik.Class external : NodeTypeResolver.externalDependencies(modelPackage)) {
            addChecked(zos, external.getName() + ".tosca", renderTemplate(handlebars, external));
        }
    }

    @objid ("759a4a79-33e7-4f6b-9521-52228b3ffac7")
    private void addNodeTypes(ZipOutputStream zos, MObject toscaModel) throws IOException {
        // Implement logic to add node type files
        // @Juan in the TNO example there are only icons in this part of the file
    }

    @objid ("5e0e1c48-6c65-49af-9875-0e5783a99827")
    private void addServiceTemplates(ZipOutputStream zos, MObject toscaModel) throws IOException {
        // Implement logic to add service template files
        // @Juan in the TNO example there is only an NGIX configuration file
    }

    @objid ("d6d1608f-8735-4683-a506-bd7a3e09b5fb")
    @Override
    protected String getFileType() {
        return "CSAR file";
    }

}
