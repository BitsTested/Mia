param(
    [ValidateSet("offload", "threads", "cpu-threads", "cache", "batch", "retention", "profiles", "cpu")]
    [string]$Suite = "offload",
    [string]$Ollama,
    [string]$Models = "$env:USERPROFILE\.ollama\models",
    [string]$Power = "15W manual record",
    [ValidateRange(1,10)][int]$Trials = 3,
    [ValidateSet(4096,8192)][int]$Context = 8192,
    [ValidateRange(0,256)][int]$Layers = 0,
    [ValidateRange(0,1800)][int]$IdleSeconds = 0,
    [switch]$Quality,
    [string[]]$Configuration,
    [string]$Output
)
$ErrorActionPreference = "Stop"
$scriptPath = Join-Path (Split-Path -Parent $PSScriptRoot) "evaluate_gpu.py"
if (-not $Output) {
    $Output = "mia-ally-$Suite-$(Get-Date -Format 'yyyyMMdd-HHmmss').jsonl"
}
$modelDigest = "0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
$benchmarkArgs = @(
    $scriptPath, "--suite", $Suite, "--target", "ally-z2a", "--power", $Power,
    "--models", $Models, "--trials", $Trials, "--context", $Context,
    "--output", $Output, "--expected-digest", $modelDigest, "--idle-seconds", $IdleSeconds
)
if ($Ollama) { $benchmarkArgs += @("--ollama", $Ollama) }
if ($Layers) { $benchmarkArgs += @("--layers", $Layers) }
if ($Quality) { $benchmarkArgs += "--quality" }
foreach ($name in $Configuration) { $benchmarkArgs += @("--config", $name) }

$windowsLauncher = Get-Command py -ErrorAction SilentlyContinue
if ($windowsLauncher) {
    & $windowsLauncher.Source -3.12 @benchmarkArgs
} else {
    & python @benchmarkArgs
}
$code = $LASTEXITCODE
if (Test-Path -LiteralPath $Output) {
    Write-Host "Report saved to $Output (exit $code)."
}
exit $code
