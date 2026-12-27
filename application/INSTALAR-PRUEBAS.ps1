param(\n    [string]$BridgeFolder,\n    [string]$U2ModLoaderFolder\n)\n\n$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$sourceExtension = Join-Path $root 'extension'
$sourceAddon = Join-Path $root 'u2-modloader-addon\nfsu2-engineering-spatial.js'

function Select-Folder([string]$description, [string]$initialPath) {
    $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
    $dialog.Description = $description
    $dialog.ShowNewFolderButton = $false
    if (Test-Path -LiteralPath $initialPath) { $dialog.SelectedPath = $initialPath }
    if ($dialog.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) {
        throw 'Instalacion cancelada por el usuario.'
    }
    return $dialog.SelectedPath
}

function Read-Manifest([string]$folder) {
    $path = Join-Path $folder 'manifest.json'
    if (-not (Test-Path -LiteralPath $path)) { throw "No existe manifest.json en: $folder" }
    return (Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json)
}

try {
    Write-Host ''
    Write-Host 'NFSU2 ENGINEERING 0.7.0-ALPHA - INSTALADOR UNIFICADO' -ForegroundColor Cyan
    Write-Host 'Se actualizaran las dos extensiones sin desinstalarlas ni borrar sus datos.'
    Write-Host ''

    if (-not (Test-Path -LiteralPath $sourceExtension)) { throw 'El paquete no contiene la carpeta extension.' }
    if (-not (Test-Path -LiteralPath $sourceAddon)) { throw 'El paquete no contiene el complemento espacial.' }

    $sourceManifest = Read-Manifest $sourceExtension
    if ($sourceManifest.name -ne 'NFSU2 Engineering Local Bridge') {
        throw 'El manifest incluido no corresponde a NFSU2 Engineering Local Bridge.'
    }

    $bridgeFolder = $BridgeFolder\n    if ([string]::IsNullOrWhiteSpace($bridgeFolder)) {\n        $bridgeFolder = Select-Folder 'Selecciona la carpeta REAL de la extension NFSU2 Engineering Local Bridge que esta cargada en Brave/Chrome.' $sourceExtension\n    }
    $bridgeManifest = Read-Manifest $bridgeFolder
    if ($bridgeManifest.name -ne 'NFSU2 Engineering Local Bridge') {
        throw 'La carpeta seleccionada no es NFSU2 Engineering Local Bridge.'
    }
    if ([string]::IsNullOrWhiteSpace([string]$sourceManifest.key) -or $sourceManifest.key -ne $bridgeManifest.key) {
        throw 'La clave de extension no coincide. Se detuvo para no cambiar el ID ni perder el almacenamiento local.'
    }

    $u2Default = Join-Path $env:USERPROFILE 'Downloads\nfsu2\nfsu2.xyz-modloader-main\nfsu2.xyz-modloader-main'
    $u2Folder = $U2ModLoaderFolder\n    if ([string]::IsNullOrWhiteSpace($u2Folder)) {\n        $u2Folder = Select-Folder 'Selecciona la carpeta de U2 Mod Loader (la que contiene su manifest.json).' $u2Default\n    }
    $u2ManifestPath = Join-Path $u2Folder 'manifest.json'
    $u2Manifest = Read-Manifest $u2Folder
    if ($u2Manifest.name -ne 'U2 Mod Loader') {
        throw 'La carpeta seleccionada no pertenece a U2 Mod Loader. No se modifico.'
    }

    $targetScript = $null
    foreach ($entry in @($u2Manifest.content_scripts)) {
        $matchesGame = @($entry.matches) | Where-Object { $_ -like '*nfsu2.xyz*' }
        $hasLoader = @($entry.js) -contains 'loader.js'
        if ($matchesGame.Count -gt 0 -and $hasLoader) { $targetScript = $entry; break }
    }
    if ($null -eq $targetScript) {
        throw 'El manifest de U2 Mod Loader no contiene un bloque compatible con nfsu2.xyz y loader.js. No se modifico.'
    }

    Write-Host ''
    Write-Host 'Validaciones correctas:' -ForegroundColor Green
    Write-Host "Bridge: $bridgeFolder"
    Write-Host "U2 Mod Loader: $u2Folder"
    Write-Host ''

    $samePath = [System.IO.Path]::GetFullPath($sourceExtension).TrimEnd('\') -ieq [System.IO.Path]::GetFullPath($bridgeFolder).TrimEnd('\')
    if (-not $samePath) {
        Get-ChildItem -LiteralPath $sourceExtension -Force | ForEach-Object {
            Copy-Item -LiteralPath $_.FullName -Destination $bridgeFolder -Recurse -Force
        }
    }

    $modsFolder = Join-Path $u2Folder 'mods'
    New-Item -ItemType Directory -Path $modsFolder -Force | Out-Null
    Copy-Item -LiteralPath $sourceAddon -Destination (Join-Path $modsFolder 'nfsu2-engineering-spatial.js') -Force

    $jsList = New-Object 'System.Collections.Generic.List[string]'
    foreach ($item in @($targetScript.js)) { [void]$jsList.Add([string]$item) }
    if (-not $jsList.Contains('mods/nfsu2-engineering-spatial.js')) {
        $loaderIndex = $jsList.IndexOf('loader.js')
        if ($loaderIndex -lt 0) { throw 'No se encontro loader.js en el bloque validado.' }
        $jsList.Insert($loaderIndex + 1, 'mods/nfsu2-engineering-spatial.js')
        $targetScript.js = [string[]]$jsList.ToArray()
        $backup = "$u2ManifestPath.backup-0.7.0-alpha-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
        Copy-Item -LiteralPath $u2ManifestPath -Destination $backup
        $json = $u2Manifest | ConvertTo-Json -Depth 100
        [System.IO.File]::WriteAllText($u2ManifestPath, $json + [Environment]::NewLine, (New-Object System.Text.UTF8Encoding($false)))
        Write-Host "Manifest actualizado. Copia de seguridad: $backup" -ForegroundColor Green
    } else {
        Write-Host 'El complemento ya estaba registrado en U2 Mod Loader; no se duplico.' -ForegroundColor Yellow
    }

    Write-Host ''
    Write-Host 'INSTALACION COMPLETADA.' -ForegroundColor Green
    Write-Host 'No se desinstalo ninguna extension y no se borraron datos del navegador.'
    Write-Host 'Ahora puedes cerrar esta ventana y ejecutar INICIAR-PRUEBAS.bat.'
    exit 0
}
catch {
    Write-Host ''
    Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host 'No se elimino ninguna base de datos ni se desinstalo ninguna extension.'
    exit 1
}