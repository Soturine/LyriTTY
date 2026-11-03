# LyriTTY static-only Derivanta Engine evidence runner.
# Does not install dependencies, run project code, or run Assertiva.
# It preserves stdout/stderr as UTF-8 text and captures the underlying process exit code.
param(
    [Parameter(Mandatory=$false)][string]$Project = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path,
    [Parameter(Mandatory=$false)][string]$Output = "",
    [Parameter(Mandatory=$false)][string]$EngineCommand = "derivanta-engine"
)
$ErrorActionPreference = "Stop"
$env:PYTHONIOENCODING = "utf-8"
if (-not (Test-Path -LiteralPath $Project -PathType Container)) { throw "Project path not found" }
if (-not $Output) { $Output = Join-Path $Project ".local\assurance\static" }
[void](New-Item -ItemType Directory -Force -Path $Output)
$command = Get-Command $EngineCommand -ErrorAction Stop
$stdout = Join-Path $Output "derivanta-inspect.stdout.json"
$stderr = Join-Path $Output "derivanta-inspect.stderr.txt"
# Keep a single spawned process and its real exit status; no pipe masks failure.
$proc = Start-Process -FilePath $command.Source -ArgumentList @("inspect", "`"$Project`"", "--format", "json") -PassThru -Wait -NoNewWindow -RedirectStandardOutput $stdout -RedirectStandardError $stderr
$exit = $proc.ExitCode
$meta = [ordered]@{
  project = $Project
  command = "$EngineCommand inspect <project> --format json"
  exit_code = $exit
  stdout_file = $stdout
  stderr_file = $stderr
  status = if ($exit -eq 0) { "REPORT_PRODUCED_NOT_VERIFIED" } else { "NONZERO_OR_BLOCKED" }
}
$meta | ConvertTo-Json -Depth 4 | Set-Content -Encoding UTF8 -Path (Join-Path $Output "run-context.json")
Write-Output "Static report: $stdout; exit code: $exit"
exit $exit
