$ErrorActionPreference = 'Stop'
$folder = $PSScriptRoot
$launcher = Join-Path $folder 'RUN_WINDOWS.bat'
if (-not (Test-Path -LiteralPath $launcher)) {
    throw "RUN_WINDOWS.bat was not found in $folder"
}
$desktop = [Environment]::GetFolderPath('Desktop')
$shortcutPath = Join-Path $desktop 'SILENT V2.lnk'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = Join-Path $env:WINDIR 'System32\cmd.exe'
$shortcut.Arguments = '/c "' + $launcher + '"'
$shortcut.WorkingDirectory = $folder
$shortcut.Description = 'Launch SILENT V2 assistant'
$icon = Join-Path $folder 'config\silent.ico'
if (Test-Path -LiteralPath $icon) { $shortcut.IconLocation = $icon }
$shortcut.Save()
Write-Host "Desktop shortcut created: $shortcutPath" -ForegroundColor Green
