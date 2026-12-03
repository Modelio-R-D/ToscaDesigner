package fr.softeam.toscadesigner.export.util;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardCopyOption;

/**
 * Writing exported files. Exports are UTF-8 (YAML and TOSCA require it), never the platform charset, which is
 * windows-1252 on Windows: there, characters such as "é" came out as invalid UTF-8 and "東" as "?".
 */
public final class ExportFiles {

    private ExportFiles() {
        // Utility class
    }

    /** {@code text} encoded as UTF-8. */
    public static byte[] utf8(String text) {
        return text.getBytes(StandardCharsets.UTF_8);
    }

    /**
     * Write {@code content} to {@code filePath} as UTF-8, all or nothing: the text goes to a temporary file next
     * to the target, which then replaces the target. If writing fails, the target is left as it was (an existing
     * file is not truncated) and the temporary file is deleted.
     */
    public static void writeUtf8(String filePath, String content) throws IOException {
        Path target = Paths.get(filePath).toAbsolutePath();
        Path dir = target.getParent();
        Path tmp = Files.createTempFile(dir, "." + target.getFileName().toString(), ".tmp");
        try {
            Files.write(tmp, utf8(content));
            try {
                Files.move(tmp, target, StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
            } catch (AtomicMoveNotSupportedException ex) {
                Files.move(tmp, target, StandardCopyOption.REPLACE_EXISTING);
            }
        } finally {
            Files.deleteIfExists(tmp);
        }
    }
}
