// A host CLI for the Windows qualification: it writes the arguments it was started with, one JSON
// line per start, to the file STUB_HOST_LOG names, and ends. It answers `plugin validate` the way
// Claude Code does for a valid plugin, since a launch asks that before it starts a session.
using System;
using System.IO;
using System.Text;

static class StubHost
{
    static string Json(string value)
    {
        var text = new StringBuilder("\"");
        foreach (char c in value)
        {
            if (c == '"' || c == '\\') text.Append('\\').Append(c);
            else if (c < 32 || c > 126) text.AppendFormat("\\u{0:x4}", (int)c);
            else text.Append(c);
        }
        return text.Append('"').ToString();
    }

    static int Main(string[] args)
    {
        string log = Environment.GetEnvironmentVariable("STUB_HOST_LOG");
        if (!String.IsNullOrEmpty(log))
        {
            var line = new StringBuilder("{\"command_line_length\":" + Environment.CommandLine.Length + ",\"args\":[");
            for (int i = 0; i < args.Length; i++) line.Append(i > 0 ? "," : "").Append(Json(args[i]));
            File.AppendAllText(log, line.Append("]}\n").ToString(), new UTF8Encoding(false));
        }
        if (args.Length >= 2 && args[0] == "plugin" && args[1] == "validate")
            Console.WriteLine("{\"success\":true,\"manifest\":{\"errors\":[],\"warnings\":[]}}");
        else if (Array.IndexOf(args, "--version") >= 0)
            Console.WriteLine("0.0.0 (stub host)");
        return 0;
    }
}
