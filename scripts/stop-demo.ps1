[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$runtime = Join-Path $env:LOCALAPPDATA 'ViralStock\Demo'
if (!(Test-Path -LiteralPath (Join-Path $runtime 'active.txt') -PathType Leaf)) {
    Write-Output 'No hay una demostración activa.'
    return
}
$stop = Join-Path $runtime 'stop.txt'
Set-Content -LiteralPath $stop -Value 'stop'
Write-Output 'Detención solicitada. La terminal de inicio confirma el cierre.'
