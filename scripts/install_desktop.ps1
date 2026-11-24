$ErrorActionPreference = 'Stop'
$desktop = [Environment]::GetFolderPath('Desktop')
$source = Split-Path -Parent $PSScriptRoot
$exe = Join-Path $desktop 'PulseClick.exe'
Copy-Item -LiteralPath (Join-Path $source 'dist\PulseClick.exe') -Destination $exe -Force
Copy-Item -LiteralPath (Join-Path $source 'assets\pulseclick.png') -Destination (Join-Path $desktop 'PulseClick.png') -Force
$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut((Join-Path $desktop 'PulseClick.lnk'))
$link.TargetPath = $exe
$link.WorkingDirectory = $desktop
$link.IconLocation = "$exe,0"
$link.Description = 'PulseClick auto-clicker'
$link.Save()
Get-ChildItem -LiteralPath $desktop -Filter 'PulseClick*' | Select-Object Name, Length
