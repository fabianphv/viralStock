[CmdletBinding()]
param(
    [switch]$Publicar,
    [switch]$Wifi,
    [switch]$Verificar,
    [switch]$PermitirFirewall,
    [string]$Interfaz = 'Wi-Fi',
    [ValidateRange(1024,65535)][int]$Puerto = 8765,
    [ValidateSet('auto','http2','quic')][string]$Protocolo = 'auto',
    [ValidateRange(5,120)][int]$Minutos = 45,
    [string]$PythonExe = (Join-Path $env:LOCALAPPDATA 'ViralStock\DemoTools\venv\Scripts\python.exe'),
    [string]$CloudflaredExe = (Join-Path $env:LOCALAPPDATA 'ViralStock\DemoTools\cloudflared.exe')
)

$ErrorActionPreference = 'Stop'
$project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$runtime = Join-Path $env:LOCALAPPDATA 'ViralStock\Demo'
$PythonExe = (Resolve-Path -LiteralPath $PythonExe).Path
$demoArguments = @('-m', 'viralstock.demo', '--runtime', $runtime, '--minutes', $Minutos)
$ruleName = $null
if (($Wifi -and $Publicar) -or ($Publicar -and $Verificar) -or ($PermitirFirewall -and !$Wifi)) {
    throw 'Selecciona un modo de demostración compatible.'
}
if ($Wifi) {
    $adapter = [Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() |
        Where-Object { $_.Name -eq $Interfaz -and $_.OperationalStatus -eq 'Up' -and $_.NetworkInterfaceType -eq 'Wireless80211' }
    if (!$adapter) { throw "No se encontró una interfaz WiFi activa con el nombre $Interfaz." }
    $addresses = @($adapter.GetIPProperties().UnicastAddresses | Where-Object {
        $_.Address.AddressFamily -eq 'InterNetwork' -and $_.Address.ToString() -match '^(10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.)'
    })
    if ($addresses.Count -ne 1) { throw 'La interfaz WiFi requiere una única IPv4 privada.' }
    $ip = $addresses[0].Address.ToString()
    $prefix = ($addresses[0].IPv4Mask.GetAddressBytes() | ForEach-Object {
        [Convert]::ToString($_, 2).Replace('0','').Length
    } | Measure-Object -Sum).Sum
    if ($prefix -lt 16 -or $prefix -gt 30) { throw 'La demostración requiere una subred WiFi entre /16 y /30.' }
    $subnet = for ($i = 0; $i -lt 4; $i++) {
        $addresses[0].Address.GetAddressBytes()[$i] -band $addresses[0].IPv4Mask.GetAddressBytes()[$i]
    }
    $remote = ($subnet -join '.') + "/$prefix"
    $demoArguments += @('--lan', "$ip/$prefix", '--port', $Puerto)
}
if ($Verificar) { $demoArguments += '--verify-only' }
if ($Publicar) {
    $CloudflaredExe = (Resolve-Path -LiteralPath $CloudflaredExe).Path
    $demoArguments += @('--publish-authorized', '--cloudflared', $CloudflaredExe, '--protocol', $Protocolo)
}
Push-Location -LiteralPath $project
try {
    if ($PermitirFirewall) {
        $principal = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
        if (!$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
            throw 'Abre PowerShell como administrador para usar -PermitirFirewall.'
        }
        if ([Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners() |
            Where-Object { $_.Port -eq $Puerto }) { throw "El puerto $Puerto ya está en uso." }
        $program = & $PythonExe -c 'import sys; print(sys._base_executable)'
        if ($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath $program -PathType Leaf)) { throw 'No se pudo identificar Python.' }
        $ruleName = 'ViralStock-Wifi-' + [guid]::NewGuid().ToString('N')
        New-NetFirewallRule -Name $ruleName -DisplayName 'ViralStock WiFi temporal' -Direction Inbound `
            -Action Allow -Protocol TCP -LocalAddress $ip -LocalPort $Puerto -RemoteAddress $remote `
            -InterfaceAlias $Interfaz -Profile Any -Program $program | Out-Null
    }
    & $PythonExe @demoArguments
    if ($LASTEXITCODE -ne 0) { throw "La demostración terminó con código $LASTEXITCODE." }
} finally {
    if ($ruleName) { Remove-NetFirewallRule -Name $ruleName -ErrorAction SilentlyContinue }
    Pop-Location
}
