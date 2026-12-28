using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;

class ConsoleProgram {
    static int Main() {
        var folder = Path.Combine(Path.GetTempPath(), "Loom-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(folder);
        try {
            using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("program.zip"))
            using (var archive = new ZipArchive(stream, ZipArchiveMode.Read)) {
                archive.ExtractToDirectory(folder);
            }
            var cfg = new ProcessStartInfo(Path.Combine(folder, "python.exe"),
                "-I -B -X utf8 \"" + Path.Combine(folder,"program.py") + "\"");
            cfg.UseShellExecute = false;
            using (var p = Process.Start(cfg)) {
                p.WaitForExit();
                return p.ExitCode;
            }
        } finally {
            try { Directory.Delete(folder,true); } catch (IOException) {}
        }
    }
}
