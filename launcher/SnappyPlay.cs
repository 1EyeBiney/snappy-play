// Snappy Play.exe: the program Windows Explorer starts.
//
// If Snappy Play is already running, the files are handed straight to it and
// Python is never started. Otherwise this starts Python with snappy_play.pyw.
//
// Built by "python -m snappy.register" (development) or tools/build_dist.py (installer),
// using the C# compiler that ships with Windows.
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;

[assembly: AssemblyTitle("Snappy Play")]
[assembly: AssemblyProduct("Snappy Play")]
[assembly: AssemblyDescription("A light, fast, keyboard-only audio previewer.")]
[assembly: AssemblyCompany("Brian Clark")]
[assembly: AssemblyCopyright("Copyright (C) 2026 Brian Clark. GNU General Public License version 3 or later.")]
[assembly: AssemblyVersion("1.0.4.0")]
[assembly: AssemblyFileVersion("1.0.4.0")]

static class Launcher
{
    const string WindowClass = "SnappyPlayWindow";   // must match snappy/handoff.py
    const int CopyDataOpen = 0x534E4150;             // must match snappy/handoff.py
    const uint WM_COPYDATA = 0x004A;
    const uint SMTO_ABORTIFHUNG = 0x0002;
    const uint ASFW_ANY = 0xFFFFFFFF;

    [StructLayout(LayoutKind.Sequential)]
    struct COPYDATASTRUCT
    {
        public IntPtr dwData;
        public int cbData;
        public IntPtr lpData;
    }

    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    static extern IntPtr FindWindowW(string className, string windowName);

    [DllImport("user32.dll")]
    static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint processId);

    [DllImport("user32.dll")]
    static extern bool AllowSetForegroundWindow(uint processId);

    [DllImport("user32.dll")]
    static extern IntPtr SendMessageTimeoutW(IntPtr hwnd, uint msg, IntPtr wParam,
        ref COPYDATASTRUCT lParam, uint flags, uint timeout, out IntPtr result);

    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    static extern int MessageBoxW(IntPtr hwnd, string text, string caption, uint type);

    static int Main(string[] args)
    {
        try
        {
            string[] paths = new string[args.Length];
            for (int i = 0; i < args.Length; i++)
                paths[i] = Path.GetFullPath(args[i]);

            IntPtr hwnd = FindWindowW(WindowClass, null);
            if (hwnd != IntPtr.Zero && HandOver(hwnd, paths))
                return 0;

            StartPython(paths);
            return 0;
        }
        catch (Exception e)
        {
            MessageBoxW(IntPtr.Zero, "Snappy Play could not start.\n\n" + e.Message, "Snappy Play", 0x10);
            return 1;
        }
    }

    // Give the files to the running copy and let it take the foreground.
    static bool HandOver(IntPtr hwnd, string[] paths)
    {
        uint processId;
        GetWindowThreadProcessId(hwnd, out processId);
        AllowSetForegroundWindow(processId);

        byte[] data = Encoding.Unicode.GetBytes(string.Join("\n", paths));
        IntPtr buffer = Marshal.AllocHGlobal(Math.Max(data.Length, 1));
        try
        {
            Marshal.Copy(data, 0, buffer, data.Length);
            COPYDATASTRUCT cds = new COPYDATASTRUCT();
            cds.dwData = (IntPtr)CopyDataOpen;
            cds.cbData = data.Length;
            cds.lpData = buffer;
            IntPtr result;
            IntPtr sent = SendMessageTimeoutW(hwnd, WM_COPYDATA, IntPtr.Zero, ref cds,
                SMTO_ABORTIFHUNG, 5000, out result);
            return sent != IntPtr.Zero;
        }
        finally
        {
            Marshal.FreeHGlobal(buffer);
        }
    }

    static void StartPython(string[] paths)
    {
        string folder = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
        string script = Path.Combine(folder, "snappy_play.pyw");
        if (!File.Exists(script))
            throw new FileNotFoundException("Cannot find " + script);

        // Which Python to use, in order:
        // 1. A copy bundled in the "python" folder beside this exe (installed version).
        // 2. The path in launcher.cfg, written by "python -m snappy.register" (development).
        // 3. Whatever pythonw.exe is on the PATH.
        string pythonw = "pythonw.exe";
        string bundled = Path.Combine(folder, "python", "pythonw.exe");
        string config = Path.Combine(folder, "launcher.cfg");
        if (File.Exists(bundled))
        {
            pythonw = bundled;
        }
        else if (File.Exists(config))
        {
            string configured = File.ReadAllText(config).Trim();
            if (File.Exists(configured))
                pythonw = configured;
        }

        StringBuilder arguments = new StringBuilder(Quote(script));
        foreach (string path in paths)
            arguments.Append(' ').Append(Quote(path));

        // We were started by the user, so we may pass on the right to take focus.
        AllowSetForegroundWindow(ASFW_ANY);
        ProcessStartInfo info = new ProcessStartInfo(pythonw, arguments.ToString());
        info.UseShellExecute = false;
        info.WorkingDirectory = folder;
        Process.Start(info);
    }

    // Quote one command-line argument. A trailing backslash must be doubled,
    // or it would escape the closing quote.
    static string Quote(string value)
    {
        int trailing = 0;
        while (trailing < value.Length && value[value.Length - 1 - trailing] == '\\')
            trailing++;
        return "\"" + value + new string('\\', trailing) + "\"";
    }
}
