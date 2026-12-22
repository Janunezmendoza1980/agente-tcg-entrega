# Instalación opcional por usuario. El programador nunca recibe el secreto de Neon.
[CmdletBinding()]
param(
    [string]$Python = (Join-Path $PSScriptRoot '..\.venv311\Scripts\pythonw.exe'),
    [string]$Informe = (Join-Path $PSScriptRoot '..\..\swu-fase7\ultima-ejecucion.json'),
    [switch]$Aplicar
)
$ErrorActionPreference = 'Stop'
$nombre = 'AsistenteTCG-SWU-Semanal'
$raiz = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$ejecutable = (Resolve-Path -LiteralPath $Python).Path
$destino = [System.IO.Path]::GetFullPath($Informe)
if (-not (Test-Path -LiteralPath (Join-Path $raiz '.env') -PathType Leaf)) {
    throw 'Falta el entorno local de la aplicación.'
}
if (Get-ScheduledTask -TaskName $nombre -ErrorAction SilentlyContinue) {
    throw 'Ya existe una tarea con ese nombre. Se conserva sin modificar.'
}
$argumentos = '-B -X utf8 scripts/actualizar_swu.py --informe "' + $destino + '"'
if ($Aplicar) { $argumentos += ' --aplicar' }
$accion = New-ScheduledTaskAction -Execute $ejecutable -Argument $argumentos -WorkingDirectory $raiz
$cuando = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At '09:00'
$cuenta = New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
$ajustes = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 60) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $nombre -Action $accion -Trigger $cuando -Principal $cuenta -Settings $ajustes -Description 'Actualiza el catálogo SWU publicado y registra los casos que requieren revisión.' | Out-Null
Get-ScheduledTaskInfo -TaskName $nombre | Select-Object TaskName, NextRunTime
