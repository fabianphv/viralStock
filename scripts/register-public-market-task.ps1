[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$name = 'ViralStock - Mercado abierto'
$project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$python = (Resolve-Path -LiteralPath (Join-Path $project '.venv/Scripts/python.exe')).Path
if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
    throw "La tarea $name ya está registrada."
}
$python = $python.Replace("'", "''")
$command = "& '$python' -c `"import os; from django.core.management.utils import get_random_secret_key; os.environ.setdefault('VIRALSTOCK_SECRET_KEY', get_random_secret_key()); from manage import main; main()`" refresh_public_market`nexit `$LASTEXITCODE"
$encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($command))
$powerShell = (Get-Command powershell.exe -CommandType Application).Source
$action = New-ScheduledTaskAction -Execute $powerShell -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -EncodedCommand $encoded" -WorkingDirectory $project
$trigger = New-ScheduledTaskTrigger -Daily -At '19:10'
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 15)
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description 'Actualiza ODEPA mayorista, ChileCompra masivo y los respaldos locales.'

