param([string]$Compiler = 'ISCC.exe')
$ErrorActionPreference='Stop'
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    $zip = Join-Path $PWD 'dist\python.zip'
    $runtime = Join-Path $PWD 'dist\embedded'
    New-Item -ItemType Directory -Force -Path dist | Out-Null
    if (!(Test-Path -LiteralPath $zip)) {
        Invoke-WebRequest -UseBasicParsing -Uri 'https://www.python.org/ftp/python/3.11.9/python-3.11.9-embed-amd64.zip' -OutFile $zip
    }
    if ((Get-FileHash $zip).Hash -ne '009D6BF7E3B2DDCA3D784FA09F90FE54336D5B60F0E0F305C37F400BF83CFD3B') {
        throw 'Unexpected embedded Python archive'
    }
    if (Test-Path $runtime) {throw 'Use an empty build directory. dist\embedded already exists.'}
    Expand-Archive -LiteralPath $zip -DestinationPath $runtime
    & .\preview\build.ps1
    & $Compiler /Qp .\installer\setup.iss
    if ($LASTEXITCODE) {throw 'Installer build failed'}
    $exe = Get-Item 'dist\ChatRoute-3.0.0-windows-x64-setup.exe'
    "$((Get-FileHash $exe).Hash.ToLowerInvariant())  $($exe.Name)" | Set-Content dist\SHA256SUMS.txt -Encoding ascii
} finally { Pop-Location }
