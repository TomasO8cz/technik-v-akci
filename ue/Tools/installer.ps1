# Vyrobí z nainstalované (vyzkoušené) hry jeden instalační soubor pro jiné počítače.
param([string]$GameDir = 'T:\Claude\TechnikVAkci-hra', [string]$Out = 'T:\Claude\TechnikVAkci-instalator.exe')
$ErrorActionPreference = 'Stop'
$ue = Split-Path $PSScriptRoot -Parent
$tmp = "$ue\Build\Installer"
if (-not (Test-Path "$GameDir\TechnikVAkci.exe")) { throw "V $GameDir není zabalená hra." }
New-Item -ItemType Directory -Force $tmp | Out-Null
Remove-Item "$tmp\stub.exe", "$tmp\hra.zip" -ErrorAction SilentlyContinue

& C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /codepage:65001 /target:winexe /platform:x64 /optimize+ `
    /r:System.IO.Compression.dll /r:System.Windows.Forms.dll /r:System.Drawing.dll "/out:$tmp\stub.exe" "$PSScriptRoot\installer\Instalator.cs"
if ($LASTEXITCODE -ne 0) { throw 'překlad instalátoru selhal' }

# knihovny Visual C++ vedle hry: na čistém školním počítači pak není potřeba nic dalšího ani správce
$crt = 'T:\Epic Games\UE_5.1\Engine\Binaries\ThirdParty\AppLocalDependencies\Win64'
$stage = "$tmp\hra"
if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }
Copy-Item -Recurse $GameDir $stage
$bin = Get-ChildItem $stage -Recurse -Filter 'TechnikVAkci-Win64-Shipping.exe' | Select-Object -First 1
if (Test-Path $crt) {
    Get-ChildItem $crt -Recurse -Filter *.dll | ForEach-Object {
        Copy-Item $_.FullName $bin.DirectoryName -Force
        Copy-Item $_.FullName $stage -Force
    }
}

Add-Type -AssemblyName System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::CreateFromDirectory($stage, "$tmp\hra.zip", [IO.Compression.CompressionLevel]::Optimal, $false)

$to = [IO.File]::Create($Out)
try {
    foreach ($part in "$tmp\stub.exe", "$tmp\hra.zip") {
        $from = [IO.File]::OpenRead($part)
        $from.CopyTo($to, 1MB)
        $from.Dispose()
    }
    $start = (Get-Item "$tmp\stub.exe").Length
    $to.Write([BitConverter]::GetBytes([long]$start), 0, 8)
    $to.Write([Text.Encoding]::ASCII.GetBytes('TVAINST1'), 0, 8)
} finally { $to.Dispose() }
Remove-Item -Recurse -Force $stage, "$tmp\hra.zip"
"{0}  {1:N0} MB" -f $Out, ((Get-Item $Out).Length / 1MB)
