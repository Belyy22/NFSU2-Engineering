$ErrorActionPreference = 'Stop'
$startup = [Environment]::GetFolderPath('Startup')
$shortcutPath = Join-Path $startup 'NFSU2 Engineering Local.lnk'
$scriptPath = Join-Path $PSScriptRoot 'service\start_hidden.vbs'
$wsh = New-Object -ComObject WScript.Shell
$shortcut = $wsh.CreateShortcut($shortcutPath)
$shortcut.TargetPath = Join-Path $env:WINDIR 'System32\wscript.exe'
$shortcut.Arguments = '"' + $scriptPath + '"'
$shortcut.WorkingDirectory = Join-Path $PSScriptRoot 'service'
$shortcut.Description = 'Inicia NFSU2 Engineering Local en segundo plano'
$shortcut.Save()
Write-Host "Inicio automatico instalado: $shortcutPath"
