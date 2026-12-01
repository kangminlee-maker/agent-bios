<#
Runs the installation page's Windows commands the way a user starts them and checks
what each one installed. The install-site workflow runs it twice: before deployment,
against the built site served on 127.0.0.1 the way Pages serves it, and after
deployment, against the public address. Needs Windows, Python on PATH and a checkout.

Each case starts from a process whose execution policy is Restricted, the default on
a machine nobody configured, because that is the case the commands exist to survive.
#>
param(
    [Parameter(Mandatory = $true)][string]$WorkRoot,
    # Serve this built site locally and run the commands against it instead of the
    # public address.
    [string]$ServeDirectory
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
New-Item -ItemType Directory -Force -Path $WorkRoot | Out-Null

function Get-Published([string]$Platform) {
    $value = & python (Join-Path $repo 'packages/windows/publish-install-command.py') --platform $Platform
    if ($LASTEXITCODE -ne 0 -or -not $value) { throw "could not derive '$Platform' from the site builder" }
    return [string]$value
}

$site = Get-Published 'site'
$powershellLine = Get-Published 'windows'
$cmdLine = Get-Published 'windows-cmd'
# What this address published before the first stage existed. Older READMEs, the
# npm 0.20.1 package page among them, still carry it, so it must keep working.
$earlierLine = 'powershell -NoProfile -ExecutionPolicy Bypass -Command "iwr ''' + $site +
    '/install.ps1'' -UseBasicParsing -OutFile (Join-Path ([IO.Path]::GetTempPath()) ''agent-bios-install.ps1'') -ErrorAction Stop; & (Join-Path ([IO.Path]::GetTempPath()) ''agent-bios-install.ps1'') -AcceptUnsignedPreview"'

$server = $null
try {
    if ($ServeDirectory) {
        $port = 8765
        $local = "http://127.0.0.1:$port"
        $serverScript = Join-Path $WorkRoot 'serve.py'
        Set-Content -LiteralPath $serverScript -Encoding ASCII -Value @'
import functools, http.server, sys
class Handler(http.server.SimpleHTTPRequestHandler):
    # GitHub Pages serves .ps1 as application/octet-stream with no charset, and that
    # is what decides how irm hands the text to iex.
    extensions_map = {".ps1": "application/octet-stream"}
handler = functools.partial(Handler, directory=sys.argv[1])
http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[2])), handler).serve_forever()
'@
        $served = (Resolve-Path -LiteralPath $ServeDirectory).Path
        $server = Start-Process -FilePath python -PassThru -WindowStyle Hidden `
            -ArgumentList @(('"' + $serverScript + '"'), ('"' + $served + '"'), $port)
        $ready = $false
        for ($attempt = 0; $attempt -lt 50 -and -not $ready; $attempt++) {
            try { Invoke-WebRequest "$local/bootstrap.json" -UseBasicParsing | Out-Null; $ready = $true }
            catch { Start-Sleep -Milliseconds 200 }
        }
        if (-not $ready) { throw 'the local site did not start' }
        $type = [string](Invoke-WebRequest "$local/install.ps1" -UseBasicParsing).Headers['Content-Type']
        if ($type -ne 'application/octet-stream') { throw "the local site serves install.ps1 as '$type', not as Pages does" }
        $lines = @($powershellLine, $cmdLine, $earlierLine) | ForEach-Object {
            if (-not $_.Contains($site)) { throw "a published command does not name $site" }
            $_.Replace($site, $local)
        }
        $powershellLine, $cmdLine, $earlierLine = $lines
    }

    $scenario = Join-Path $WorkRoot 'paste.ps1'
    Set-Content -LiteralPath $scenario -Encoding ASCII -Value @'
param([string]$Line, [string]$Root)
$ErrorActionPreference = 'Stop'
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Restricted -Force
# Without this refusal the case would pass whether or not the command copes with
# Restricted, so it is shown before the command runs.
$probe = Join-Path ([IO.Path]::GetTempPath()) ('agent-bios-probe-' + [guid]::NewGuid().ToString('N') + '.ps1')
Set-Content -LiteralPath $probe -Value "'ran'" -Encoding ASCII
$refused = $false
try { & $probe | Out-Null } catch { $refused = $true }
Remove-Item -LiteralPath $probe -Force
if (-not $refused) { throw 'Restricted did not refuse a script file, so this case would prove nothing.' }
$env:AGENT_BIOS_INSTALL_ROOT = $Root
$env:AGENT_BIOS_NO_LAUNCH = '1'
Invoke-Expression $Line
$bin = Join-Path $Root 'bin'
$resolved = Get-Command agent-bios -ErrorAction Stop | Select-Object -First 1
if (-not ([string]$resolved.Source).StartsWith($bin + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw "agent-bios resolves to '$($resolved.Source)' in this window, not to a command under $bin"
}
Write-Host "agent-bios resolves to $($resolved.Source) in the window that ran the command."
'@

    # bin\agent-bios.cmd is what PATH reaches in every release this address has served:
    # beside a PowerShell wrapper before 0.21.1, running the bound Python itself after.
    function Assert-Installed([string]$Name, [string]$Root) {
        if (-not (Test-Path -LiteralPath (Join-Path $Root 'bin\agent-bios.cmd') -PathType Leaf)) {
            throw "$($Name): bin\agent-bios.cmd was not installed under $Root"
        }
        Write-Host "$($Name): installed under $Root"
    }

    $editions = [ordered]@{
        'Windows PowerShell 5.1' = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
        'PowerShell 7' = (Get-Command pwsh -CommandType Application | Select-Object -First 1).Source
    }
    $index = 0
    foreach ($name in $editions.Keys) {
        $index++
        $root = Join-Path $WorkRoot "edition-$index"
        $executable = $editions[$name]
        Write-Host "== $name, pasted into an open window: $powershellLine"
        & $executable -NoProfile -ExecutionPolicy Bypass -File $scenario -Line $powershellLine -Root $root
        if ($LASTEXITCODE -ne 0) { throw "$($name): the PowerShell command failed (exit $LASTEXITCODE)" }
        Assert-Installed $name $root
    }

    # cmd.exe parses the line, so it runs from a batch file rather than through
    # PowerShell's own argument quoting. PSExecutionPolicyPreference starts the child
    # PowerShell under Restricted, as on an unconfigured machine.
    $batches = [ordered]@{ 'Command Prompt' = $cmdLine; 'Earlier command' = $earlierLine }
    # The same refusal, shown for the variable the batch cases rely on.
    $probe = Join-Path $WorkRoot 'probe.ps1'
    Set-Content -LiteralPath $probe -Value "'ran'" -Encoding ASCII
    Write-Host '== A script file under PSExecutionPolicyPreference=Restricted (a refusal is expected here)'
    $env:PSExecutionPolicyPreference = 'Restricted'
    $ErrorActionPreference = 'Continue'
    $windowsPowerShell = $editions['Windows PowerShell 5.1']
    try { & $windowsPowerShell -NoProfile -File $probe; $probeExit = $LASTEXITCODE }
    finally { $ErrorActionPreference = 'Stop'; Remove-Item Env:PSExecutionPolicyPreference -ErrorAction SilentlyContinue }
    if ($probeExit -eq 0) { throw 'PSExecutionPolicyPreference=Restricted did not refuse a script file, so the batch cases would prove nothing.' }
    foreach ($name in $batches.Keys) {
        $index++
        $root = Join-Path $WorkRoot "batch-$index"
        $batch = Join-Path $WorkRoot "batch-$index.cmd"
        Set-Content -LiteralPath $batch -Encoding ASCII -Value $batches[$name]
        Write-Host "== $($name): $($batches[$name])"
        $env:AGENT_BIOS_INSTALL_ROOT = $root
        $env:AGENT_BIOS_NO_LAUNCH = '1'
        $env:PSExecutionPolicyPreference = 'Restricted'
        try { & cmd.exe /d /c $batch }
        finally {
            Remove-Item Env:AGENT_BIOS_INSTALL_ROOT, Env:AGENT_BIOS_NO_LAUNCH, Env:PSExecutionPolicyPreference -ErrorAction SilentlyContinue
        }
        if ($LASTEXITCODE -ne 0) { throw "$($name): the command failed (exit $LASTEXITCODE)" }
        Assert-Installed $name $root
    }
    Write-Host 'Every published Windows command installed agent-bios from a Restricted start.'
} finally {
    if ($server) { Stop-Process -Id $server.Id -Force -ErrorAction SilentlyContinue }
}
