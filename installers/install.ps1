param(
    [ValidateSet("antigravity", "codex", "claude", "all")]
    [string]$Platform = "all",

    [ValidateSet("project", "user")]
    [string]$Scope = "project",

    [string]$Target = ".",

    [ValidateSet("copy", "symlink")]
    [string]$Mode = "copy",

    [switch]$Uninstall,
    [switch]$VerifyOnly,
    [switch]$InstallHooks,
    [switch]$Json
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$InstallerPy = Join-Path $ScriptDir "install.py"

$PythonCmd = $null
if (Get-Command python -ErrorAction SilentlyContinue) {
    $PythonCmd = "python"
} elseif (Get-Command py -ErrorAction SilentlyContinue) {
    $PythonCmd = "py"
} else {
    Write-Error "Python 3.10+ is required to run the QualityBoard AI installer."
    exit 1
}

$ArgsList = @($InstallerPy, "--platform", $Platform, "--scope", $Scope, "--target", $Target, "--mode", $Mode)
if ($Uninstall) { $ArgsList += "--uninstall" }
if ($VerifyOnly) { $ArgsList += "--verify-only" }
if ($InstallHooks) { $ArgsList += "--install-hooks" }
if ($Json) { $ArgsList += "--json" }

if ($PythonCmd -eq "py") {
    & py -3 @ArgsList
} else {
    & python @ArgsList
}
exit $LASTEXITCODE
