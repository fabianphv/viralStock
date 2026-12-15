[CmdletBinding()]
param([switch]$ChileCompra)

$ErrorActionPreference = 'Stop'
$name = 'ViralStock - Google Trends RSS'
$job = 'refresh_google_rss'
$description = 'Actualiza cada hora el RSS oficial de Google Trends Chile.'
if ($ChileCompra) {
    $name = 'ViralStock - Avisos ChileCompra'
    $job = 'refresh_active_chilecompra'
    $description = 'Verifica cada hora los avisos públicos de ChileCompra.'
}
$project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$python = (Resolve-Path -LiteralPath (Join-Path $project '.venv/Scripts/python.exe')).Path
if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
    throw "La tarea $name ya está registrada."
}
$python = $python.Replace("'", "''")
$command = "& '$python' -c `"import os; from django.core.management.utils import get_random_secret_key; os.environ.setdefault('VIRALSTOCK_SECRET_KEY', get_random_secret_key()); from manage import main; main()`" $job`nexit `$LASTEXITCODE"
if ($ChileCompra) {
    $readTicket = @'
$ErrorActionPreference = 'Stop'
$encrypted = [Environment]::GetEnvironmentVariable('VIRALSTOCK_CHILECOMPRA_TICKET_DPAPI', 'User')
if ($encrypted) {
    $secure = ConvertTo-SecureString -String $encrypted
    $env:VIRALSTOCK_CHILECOMPRA_TICKET = [pscredential]::new('ChileCompra', $secure).GetNetworkCredential().Password
} else {
    $env:VIRALSTOCK_CHILECOMPRA_TICKET = [Environment]::GetEnvironmentVariable('VIRALSTOCK_CHILECOMPRA_TICKET', 'User')
}
'@
    $command = $readTicket + [Environment]::NewLine + $command
}
$encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($command))
$powerShell = (Get-Command powershell.exe -CommandType Application).Source
$action = New-ScheduledTaskAction -Execute $powerShell -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -EncodedCommand $encoded" -WorkingDirectory $project
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(5) -RepetitionInterval (New-TimeSpan -Hours 1)
$executionMinutes = if ($ChileCompra) { 15 } else { 5 }
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes $executionMinutes)
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description $description

