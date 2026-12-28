// A host CLI for the Windows qualification: it writes the arguments it was started with, one JSON
// line per start, to the file STUB_HOST_LOG names, and ends. It holds a start to what Claude Code
// needs of it: a session id that is a UUID, a prompt file and plugin folders that exist when the
// session starts, and for `plugin validate`, which a launch asks before it starts a session, a
// folder with a manifest and agent files that open with front matter. Where STUB_HOST_STDIN is set
// the line also holds what the start read from its input, and where STUB_HOST_EXIT is set a start
// that is accepted ends with that status.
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
            line.Append("]");
            if (!String.IsNullOrEmpty(Environment.GetEnvironmentVariable("STUB_HOST_STDIN")))
                line.Append(",\"stdin\":").Append(Json(Console.In.ReadToEnd()));
            File.AppendAllText(log, line.Append("}\n").ToString(), new UTF8Encoding(false));
        }
        if (args.Length >= 2 && args[0] == "plugin" && args[1] == "validate")
        {
            string plugin = args[args.Length - 1];
            bool valid = File.Exists(Path.Combine(plugin, ".claude-plugin", "plugin.json"))
                && Directory.Exists(Path.Combine(plugin, "agents"))
                && Directory.GetFiles(Path.Combine(plugin, "agents"), "*.md").Length > 0;
            if (valid)
                foreach (string agent in Directory.GetFiles(Path.Combine(plugin, "agents"), "*.md"))
                    valid = valid && File.ReadAllText(agent, Encoding.UTF8).StartsWith("---\n");
            Console.WriteLine(valid
                ? "{\"success\":true,\"manifest\":{\"errors\":[],\"warnings\":[]}}"
                : "{\"success\":false,\"manifest\":{\"errors\":[{\"message\":\"not a plugin folder\"}],\"warnings\":[]}}");
            return valid ? 0 : 1;
        }
        if (Array.IndexOf(args, "--version") >= 0)
        {
            Console.WriteLine("0.0.0 (stub host)");
            return 0;
        }
        for (int i = 0; i < args.Length && args[i] != "--"; i++)
        {
            bool last = i + 1 >= args.Length;
            Guid id;
            if (args[i] == "--session-id" && (last || !Guid.TryParseExact(args[i + 1], "D", out id)))
                return Refuse("--session-id takes a UUID");
            if (args[i] == "--append-system-prompt-file" && (last || !File.Exists(args[i + 1])))
                return Refuse("--append-system-prompt-file names no file");
            if (args[i] == "--plugin-dir" && (last || !Directory.Exists(args[i + 1])))
                return Refuse("--plugin-dir names no folder");
        }
        int status;
        return Int32.TryParse(Environment.GetEnvironmentVariable("STUB_HOST_EXIT"), out status) ? status : 0;
    }

    static int Refuse(string reason)
    {
        Console.Error.WriteLine("stub host: " + reason);
        return 64;
    }
}
