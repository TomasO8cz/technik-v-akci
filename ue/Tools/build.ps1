# Překlad C++ (editor). -Game přeloží samostatnou hru.
param([string]$Target = 'TechnikVAkciEditor', [string]$Config = 'Development')
$ue = Split-Path $PSScriptRoot -Parent
$env:DOTNET_ROLL_FORWARD = 'LatestMajor'
Get-ChildItem "$ue\Intermediate" -Recurse -Filter *.pch -ErrorAction SilentlyContinue | ForEach-Object {
    $fs = [IO.File]::Open($_.FullName, 'Open', 'Read', 'ReadWrite'); $buf = New-Object byte[] (8MB)
    while ($fs.Read($buf, 0, $buf.Length) -gt 0) {}; $fs.Close()
}
& 'T:\Epic Games\UE_5.1\Engine\Build\BatchFiles\Build.bat' $Target Win64 $Config -Project="$ue\TechnikVAkci.uproject" -WaitMutex *> "$ue\_raw\compile.log"
"exit=$LASTEXITCODE"
Get-Content "$ue\_raw\compile.log" | Where-Object { $_ -match ': (error|fatal)|LNK\d|Error:|warning C4' } | Select-Object -Unique -First 30