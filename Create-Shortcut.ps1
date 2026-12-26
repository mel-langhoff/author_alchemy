$ErrorActionPreference = 'Stop'
$project = $PSScriptRoot
$python = Join-Path $project '.venv\Scripts\pythonw.exe'
if (!(Test-Path $python)) { throw 'Install the Author Alchemy virtual environment first.' }
$desktop = [Environment]::GetFolderPath('Desktop')
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut((Join-Path $desktop 'Author Alchemy.lnk'))
$shortcut.TargetPath = $python
$shortcut.Arguments = '-m author_alchemy'
$shortcut.WorkingDirectory = $project
$shortcut.IconLocation = (Join-Path $project 'author_alchemy\assets\app_icon.ico') + ',0'
$shortcut.Description = 'Author Alchemy - Transform words into gold'
$shortcut.Save()
Write-Host 'Author Alchemy desktop shortcut updated.'
