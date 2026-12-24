# Copies LyriTTY to the user's programs folder and adds a Start menu shortcut. No administrator rights.
# Remove it with:  install.ps1 -Uninstall
param(
    [string]$Target = "$env:LOCALAPPDATA\Programs\LyriTTY",
    [string]$StartMenu = [Environment]::GetFolderPath('Programs'),
    [switch]$Uninstall
)
$ErrorActionPreference = 'Stop'
$marker = Join-Path $Target 'LyriTTY Studio.exe'
$link = Join-Path $StartMenu 'LyriTTY Studio.lnk'

if ((Test-Path $Target) -and -not (Test-Path $marker) -and (Get-ChildItem $Target -Force | Select-Object -First 1)) {
    throw "$Target is not a LyriTTY folder. Nothing was changed."
}
if ($Uninstall) {
    if (Test-Path $link) { Remove-Item $link }
    if (Test-Path $marker) { Remove-Item $Target -Recurse -Force }
    'LyriTTY was removed. Your projects and settings were kept.'
    return
}
if (-not (Test-Path (Join-Path $PSScriptRoot 'LyriTTY Studio.exe'))) { throw 'Run this from the unpacked LyriTTY folder.' }
$staging = "$Target.new"
if (Test-Path $staging) { throw "$staging is left from an interrupted installation. Look inside, delete it, and try again." }
Copy-Item $PSScriptRoot $staging -Recurse
if (Test-Path $Target) { Remove-Item $Target -Recurse -Force }
Move-Item $staging $Target
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
$shortcut.TargetPath = $marker
$shortcut.WorkingDirectory = $Target
$shortcut.Save()
"LyriTTY was installed in $Target"
