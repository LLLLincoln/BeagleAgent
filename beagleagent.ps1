param(
    [ValidateSet("ui","tui","status")]
    [string] $Mode = "ui",
    [int] $Port = 8794
)
if ($Mode -eq "ui" -and $Port -eq 8794) {
    python -B (Join-Path $PSScriptRoot "start.py")
} else {
    python -B (Join-Path $PSScriptRoot "beagleagent.py") $Mode --port $Port
}
