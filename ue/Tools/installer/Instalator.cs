// Instalátor hry Technik v akci. Jeden soubor: tento program + ZIP s hrou připojený na konec.
// Instaluje pro přihlášeného uživatele (bez práv správce), udělá zástupce a zápis pro odinstalaci.
// Parametry pro správce sítě: /S (bez oken), /D=složka, /bezzastupcu, /uninstall
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("Technik v akci – instalace")]
[assembly: AssemblyProduct("Technik v akci")]
[assembly: AssemblyVersion("1.0.0.0")]

static class Instalator
{
    const string Name = "Technik v akci";
    const string Key = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\TechnikVAkci";
    const string Manifest = "instalace.txt";
    const string Uninstaller = "Odinstalovat.exe";
    const string Game = "TechnikVAkci.exe";
    static readonly byte[] Magic = Encoding.ASCII.GetBytes("TVAINST1");

    static string Self { get { return Assembly.GetExecutingAssembly().Location; } }
    static string DefaultDir
    {
        get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", Name); }
    }

    [STAThread]
    static int Main(string[] args)
    {
        bool silent = args.Any(a => a.Equals("/S", StringComparison.OrdinalIgnoreCase));
        bool shortcuts = !args.Any(a => a.Equals("/bezzastupcu", StringComparison.OrdinalIgnoreCase));
        string dir = args.Where(a => a.StartsWith("/D=", StringComparison.OrdinalIgnoreCase)).Select(a => a.Substring(3)).FirstOrDefault();
        try
        {
            if (args.Any(a => a.Equals("/uninstall", StringComparison.OrdinalIgnoreCase)))
            {
                return Uninstall(silent);
            }
            if (silent)
            {
                Install(dir ?? DefaultDir, shortcuts, shortcuts, p => { });
                return 0;
            }
            Application.EnableVisualStyles();
            Application.Run(new Window(dir ?? DefaultDir));
            return 0;
        }
        catch (Exception e)
        {
            if (silent) { Console.Error.WriteLine(e.Message); }
            else { MessageBox.Show(e.Message, Name, MessageBoxButtons.OK, MessageBoxIcon.Error); }
            return 1;
        }
    }

    // ------------------------------------------------------------ data
    class Part : Stream
    {
        readonly Stream s;
        readonly long start, length;
        long pos;
        public Part(Stream s, long start, long length) { this.s = s; this.start = start; this.length = length; }
        public override bool CanRead { get { return true; } }
        public override bool CanSeek { get { return true; } }
        public override bool CanWrite { get { return false; } }
        public override long Length { get { return length; } }
        public override long Position { get { return pos; } set { pos = value; } }
        public override int Read(byte[] b, int o, int n)
        {
            if (pos >= length) { return 0; }
            s.Position = start + pos;
            int got = s.Read(b, o, (int)Math.Min(n, length - pos));
            pos += got;
            return got;
        }
        public override long Seek(long o, SeekOrigin from)
        {
            pos = from == SeekOrigin.Begin ? o : from == SeekOrigin.Current ? pos + o : length + o;
            return pos;
        }
        public override void Flush() { }
        public override void SetLength(long v) { throw new NotSupportedException(); }
        public override void Write(byte[] b, int o, int n) { throw new NotSupportedException(); }
    }

    /// Kde v tomto souboru začíná ZIP (konec souboru: 8 bajtů pozice + značka).
    static long PayloadStart(FileStream f)
    {
        if (f.Length < 16) { return -1; }
        var tail = new byte[16];
        f.Position = f.Length - 16;
        f.Read(tail, 0, 16);
        for (int i = 0; i < 8; i++) { if (tail[8 + i] != Magic[i]) { return -1; } }
        return BitConverter.ToInt64(tail, 0);
    }

    // ------------------------------------------------------------ instalace
    static void Install(string dir, bool desktop, bool menu, Action<int> progress)
    {
        dir = Path.GetFullPath(dir);
        if (Path.GetPathRoot(dir).TrimEnd('\\') == dir.TrimEnd('\\'))
        {
            throw new Exception("Vyber složku, ne celý disk.");
        }
        if (Running(dir)) { throw new Exception("Hra právě běží. Zavři ji a spusť instalaci znovu."); }
        using (var file = new FileStream(Self, FileMode.Open, FileAccess.Read, FileShare.Read))
        {
            long start = PayloadStart(file);
            if (start < 0) { throw new Exception("Instalační soubor je neúplný. Stáhni nebo zkopíruj ho znovu."); }
            using (var zip = new ZipArchive(new Part(file, start, file.Length - 16 - start), ZipArchiveMode.Read))
            {
                long total = zip.Entries.Sum(e => e.Length), done = 0;
                var drive = new DriveInfo(Path.GetPathRoot(dir));
                if (drive.DriveType == DriveType.Fixed && drive.AvailableFreeSpace < total + (200L << 20))
                {
                    throw new Exception(string.Format("Na disku {0} není dost místa. Je potřeba {1:0.0} GB.", drive.Name, total / 1073741824.0));
                }
                Directory.CreateDirectory(dir);
                var files = new List<string>();
                var buffer = new byte[1 << 20];
                foreach (var entry in zip.Entries)
                {
                    string rel = entry.FullName.Replace('/', '\\');
                    if (rel.EndsWith("\\")) { continue; }
                    string target = Path.GetFullPath(Path.Combine(dir, rel));
                    if (!target.StartsWith(dir + "\\", StringComparison.OrdinalIgnoreCase)) { throw new Exception("Poškozený instalační soubor."); }
                    Directory.CreateDirectory(Path.GetDirectoryName(target));
                    using (var from = entry.Open())
                    using (var to = new FileStream(target, FileMode.Create, FileAccess.Write))
                    {
                        int n;
                        while ((n = from.Read(buffer, 0, buffer.Length)) > 0)
                        {
                            to.Write(buffer, 0, n);
                            done += n;
                            progress((int)(done * 100 / Math.Max(1, total)));
                        }
                    }
                    files.Add(rel);
                }
                // odinstalátor = tento program bez připojených dat
                using (var to = new FileStream(Path.Combine(dir, Uninstaller), FileMode.Create, FileAccess.Write))
                {
                    file.Position = 0;
                    for (long left = start; left > 0;)
                    {
                        int n = file.Read(buffer, 0, (int)Math.Min(left, buffer.Length));
                        if (n <= 0) { break; }
                        to.Write(buffer, 0, n);
                        left -= n;
                    }
                }
                files.Add(Uninstaller);
                File.WriteAllLines(Path.Combine(dir, Manifest), files, Encoding.UTF8);
                Register(dir, total);
            }
        }
        var failed = new List<string>();
        if (desktop && !Shortcut(Environment.SpecialFolder.DesktopDirectory, dir)) { failed.Add("na ploše"); }
        if (menu && !Shortcut(Environment.SpecialFolder.Programs, dir)) { failed.Add("v nabídce Start"); }
        LastWarning = failed.Count == 0 ? null
            : "Zástupce " + string.Join(" a ", failed.ToArray()) + " se nepodařilo vytvořit (Windows zápis zablokoval). Hru spustíš ze složky " + dir + ".";
    }

    static string LastWarning;

    static bool Running(string dir)
    {
        foreach (var p in Process.GetProcesses())
        {
            try
            {
                if (p.ProcessName.StartsWith("TechnikVAkci", StringComparison.OrdinalIgnoreCase) && p.Id != Process.GetCurrentProcess().Id &&
                    p.MainModule.FileName.StartsWith(dir + "\\", StringComparison.OrdinalIgnoreCase))
                {
                    return true;
                }
            }
            catch (Exception) { }
        }
        return false;
    }

    static void Register(string dir, long bytes)
    {
        using (var k = Registry.CurrentUser.CreateSubKey(Key))
        {
            string un = Path.Combine(dir, Uninstaller);
            k.SetValue("DisplayName", Name);
            k.SetValue("DisplayVersion", "1.0");
            k.SetValue("InstallLocation", dir);
            k.SetValue("DisplayIcon", Path.Combine(dir, Game));
            k.SetValue("UninstallString", "\"" + un + "\" /uninstall");
            k.SetValue("QuietUninstallString", "\"" + un + "\" /uninstall /S");
            k.SetValue("NoModify", 1, RegistryValueKind.DWord);
            k.SetValue("NoRepair", 1, RegistryValueKind.DWord);
            k.SetValue("EstimatedSize", (int)(bytes / 1024), RegistryValueKind.DWord);
        }
    }

    static string LinkPath(Environment.SpecialFolder folder)
    {
        return Path.Combine(Environment.GetFolderPath(folder), Name + ".lnk");
    }

    static bool Shortcut(Environment.SpecialFolder folder, string dir)
    {
        try
        {
            object shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
            object link = shell.GetType().InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, shell, new object[] { LinkPath(folder) });
            var t = link.GetType();
            t.InvokeMember("TargetPath", BindingFlags.SetProperty, null, link, new object[] { Path.Combine(dir, Game) });
            t.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, link, new object[] { dir });
            t.InvokeMember("Description", BindingFlags.SetProperty, null, link, new object[] { Name });
            t.InvokeMember("Save", BindingFlags.InvokeMethod, null, link, null);
            return true;
        }
        catch (Exception) { return false; }
    }

    static void RemoveLink(Environment.SpecialFolder folder, string dir)
    {
        try
        {
            string path = LinkPath(folder);
            if (!File.Exists(path)) { return; }
            object shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
            object link = shell.GetType().InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, shell, new object[] { path });
            var target = (string)link.GetType().InvokeMember("TargetPath", BindingFlags.GetProperty, null, link, null);
            // zástupce, který ukazuje jinam, patří jiné instalaci
            if (target.StartsWith(dir + "\\", StringComparison.OrdinalIgnoreCase)) { File.Delete(path); }
        }
        catch (Exception) { }
    }

    // ------------------------------------------------------------ odinstalace
    static int Uninstall(bool silent)
    {
        string dir = Path.GetDirectoryName(Self);
        string list = Path.Combine(dir, Manifest);
        if (!File.Exists(list)) { throw new Exception("Tady není nainstalovaná hra (chybí " + Manifest + ")."); }
        if (Running(dir)) { throw new Exception("Hra právě běží. Nejdřív ji zavři."); }
        if (!silent && MessageBox.Show("Odinstalovat " + Name + "?\n\nUložený postup žáků zůstane zachovaný.", Name,
                                       MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes)
        {
            return 0;
        }
        var folders = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var rel in File.ReadAllLines(list, Encoding.UTF8))
        {
            string path = Path.GetFullPath(Path.Combine(dir, rel));
            if (rel.Length == 0 || !path.StartsWith(dir + "\\", StringComparison.OrdinalIgnoreCase)) { continue; }
            for (string p = Path.GetDirectoryName(path); p.Length > dir.Length; p = Path.GetDirectoryName(p)) { folders.Add(p); }
            if (!path.Equals(Self, StringComparison.OrdinalIgnoreCase) && File.Exists(path)) { File.Delete(path); }
        }
        File.Delete(list);
        foreach (var folder in folders.OrderByDescending(p => p.Length))
        {
            if (Directory.Exists(folder) && !Directory.EnumerateFileSystemEntries(folder).Any()) { Directory.Delete(folder); }
        }
        RemoveLink(Environment.SpecialFolder.DesktopDirectory, dir);
        RemoveLink(Environment.SpecialFolder.Programs, dir);
        using (var k = Registry.CurrentUser.OpenSubKey(Key))
        {
            if (k != null && dir.Equals(k.GetValue("InstallLocation") as string, StringComparison.OrdinalIgnoreCase))
            {
                Registry.CurrentUser.DeleteSubKey(Key);
            }
        }
        if (!silent) { MessageBox.Show("Hra je odinstalovaná.", Name, MessageBoxButtons.OK, MessageBoxIcon.Information); }
        // sám sebe smaže až po skončení; prázdnou složku s ním
        Process.Start(new ProcessStartInfo("cmd.exe", "/c ping -n 3 127.0.0.1 >nul & del /f /q \"" + Self + "\" & rmdir \"" + dir + "\"")
        {
            CreateNoWindow = true,
            UseShellExecute = false,
            WorkingDirectory = Path.GetTempPath()
        });
        return 0;
    }

    // ------------------------------------------------------------ okno
    class Window : Form
    {
        readonly TextBox path = new TextBox();
        readonly CheckBox desktop = new CheckBox();
        readonly CheckBox run = new CheckBox();
        readonly ProgressBar bar = new ProgressBar();
        readonly Button go = new Button();
        readonly Button browse = new Button();
        readonly Label info = new Label();
        bool busy, done;

        public Window(string dir)
        {
            Text = Name + " – instalace";
            ClientSize = new Size(560, 250);
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            Font = new Font("Segoe UI", 10f);
            AutoScaleMode = AutoScaleMode.Dpi;

            Controls.Add(new Label { Text = Name, Font = new Font("Segoe UI", 17f, FontStyle.Bold), Location = new Point(18, 12), AutoSize = true });
            Controls.Add(new Label { Text = "Kam hru nainstalovat:", Location = new Point(20, 58), AutoSize = true });
            path.Text = dir;
            path.SetBounds(22, 82, 418, 28);
            browse.Text = "Změnit…";
            browse.SetBounds(448, 80, 92, 30);
            browse.Click += (s, e) =>
            {
                using (var d = new FolderBrowserDialog())
                {
                    if (d.ShowDialog(this) == DialogResult.OK) { path.Text = Path.Combine(d.SelectedPath, Name); }
                }
            };
            desktop.Text = "Zástupce na ploše";
            desktop.Checked = true;
            desktop.SetBounds(22, 118, 250, 26);
            run.Text = "Po instalaci spustit";
            run.Checked = true;
            run.SetBounds(290, 118, 250, 26);
            bar.SetBounds(22, 154, 518, 20);
            info.SetBounds(20, 180, 380, 60);
            go.Text = "Nainstalovat";
            go.SetBounds(408, 200, 132, 34);
            go.Click += Go;
            AcceptButton = go;
            Controls.AddRange(new Control[] { path, browse, desktop, run, bar, info, go });
            FormClosing += (s, e) => { if (busy) { e.Cancel = true; } };
        }

        void Go(object sender, EventArgs e)
        {
            if (done) { Close(); return; }
            busy = true;
            go.Enabled = browse.Enabled = path.Enabled = desktop.Enabled = false;
            info.Text = "Instaluji…";
            string dir = path.Text.Trim();
            bool link = desktop.Checked;
            var worker = new Thread(() =>
            {
                Exception error = null;
                int shown = -1;
                try
                {
                    Install(dir, link, true, p => { if (p != shown) { shown = p; BeginInvoke((Action)(() => bar.Value = Math.Min(100, p))); } });
                }
                catch (Exception ex) { error = ex; }
                BeginInvoke((Action)(() => Finish(dir, error)));
            });
            worker.SetApartmentState(ApartmentState.STA);
            worker.Start();
        }

        void Finish(string dir, Exception error)
        {
            busy = false;
            go.Enabled = true;
            if (error != null)
            {
                browse.Enabled = path.Enabled = desktop.Enabled = true;
                info.Text = "Instalace se nepovedla.";
                MessageBox.Show(this, error.Message, Name, MessageBoxButtons.OK, MessageBoxIcon.Error);
                return;
            }
            done = true;
            bar.Value = 100;
            go.Text = "Hotovo";
            info.Text = "Nainstalováno.";
            if (LastWarning != null) { MessageBox.Show(this, LastWarning, Name, MessageBoxButtons.OK, MessageBoxIcon.Warning); }
            if (run.Checked)
            {
                Process.Start(new ProcessStartInfo(Path.Combine(dir, Game)) { WorkingDirectory = dir, UseShellExecute = true });
                Close();
            }
        }
    }
}
