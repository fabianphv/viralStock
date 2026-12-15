[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskName = 'ViralStock - Actualizar ODEPA'
$project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$python = (Resolve-Path -LiteralPath (Join-Path $project '.venv/Scripts/python.exe')).Path
$manage = (Resolve-Path -LiteralPath (Join-Path $project 'manage.py')).Path
$powerShell = (Get-Command powershell.exe -CommandType Application).Source

if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) {
    throw "Ya existe la tarea $taskName. Puedes ajustar su horario en el Programador de tareas."
}

$pythonLiteral = $python.Replace("'", "''")
$manageLiteral = $manage.Replace("'", "''")
$command = @"
`$env:VIRALSTOCK_DEBUG = '1'
& '$pythonLiteral' '$manageLiteral' import_odepa
exit `$LASTEXITCODE
"@
$encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($command))
$action = New-ScheduledTaskAction -Execute $powerShell -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -EncodedCommand $encoded" -WorkingDirectory $project
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Saturday -At '10:00'
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description 'Actualiza las referencias semanales de precios al consumidor de ODEPA en la base local de ViralStock.'
