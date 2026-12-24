# Zabalí hru (Windows, 64 bit) a nainstaluje ji na tento počítač se zástupcem na ploše.
param([string]$Config = 'Shipping', [string]$InstallDir = 'T:\Claude\TechnikVAkci-hra', [switch]$NoShortcut)
$ue = Split-Path $PSScriptRoot -Parent
$env:DOTNET_ROLL_FORWARD = 'LatestMajor'
$out = "$ue\Build\Package"
& 'T:\Epic Games\UE_5.1\Engine\Build\BatchFiles\RunUAT.bat' BuildCookRun "-project=$ue\TechnikVAkci.uproject" `
    -platform=Win64 "-clientconfig=$Config" -build -cook -stage -pak -archive "-archivedirectory=$out" `
    -nop4 -nodebuginfo -utf8output *> "$ue\_raw\package.log"
if ($LASTEXITCODE -ne 0) {
    "balení selhalo (exit=$LASTEXITCODE)"
    Get-Content "$ue\_raw\package.log" | Where-Object { $_ -match 'error|Error:|AutomationException' } | Select-Object -Unique -First 30
    exit 1
}
$bezi = Get-Process 'TechnikVAkci*' -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$InstallDir\*" }
if ($bezi) { "nainstalovaná hra běží, nepřepisuji ji (zavři ji a spusť znovu)"; exit 1 }
if (Test-Path $InstallDir) { Remove-Item -Recurse -Force $InstallDir }
Copy-Item -Recurse "$out\Windows" $InstallDir
if (Test-Path "$ue\.venv\Scripts\python.exe") {
    & "$ue\.venv\Scripts\python.exe" -I "$ue\Tools\teacher.py" (Join-Path $InstallDir 'Pro učitele.html')
}
$exe = Join-Path $InstallDir 'TechnikVAkci.exe'
if ($NoShortcut) { "nainstalováno bez zástupce: $exe"; exit 0 }
$lnk = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Technik v akci.lnk'))
$lnk.TargetPath = $exe
$lnk.WorkingDirectory = $InstallDir
$lnk.Description = 'Technik v akci'
$lnk.Save()
"nainstalováno: $exe"
