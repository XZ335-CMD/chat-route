param([string]$Compiler = 'ISCC.exe')
$ErrorActionPreference='Stop'
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    $zip = Join-Path $PWD 'dist\python.zip'
    $runtime = Join-Path $PWD 'dist\embedded'
    $setup = 'dist\ChatRoute-3.3.0-windows-x64-setup.exe'
    $mini = 'dist\ChatRoute-3.3.0-Mini-windows-x64.zip'
    New-Item -ItemType Directory -Force -Path dist | Out-Null
    if (Test-Path -LiteralPath $runtime) {throw 'Use an empty build directory. dist\embedded already exists.'}
    foreach ($name in 'context_link.py','local_ml.py','router_weights.py','mini_worker.pyz') {
        if (!(Test-Path -LiteralPath (Join-Path 'preview' $name) -PathType Leaf)) {
            throw "Missing release input: preview\$name"
        }
    }
    if (!(Test-Path -LiteralPath $zip)) {
        Invoke-WebRequest -UseBasicParsing -Uri 'https://www.python.org/ftp/python/3.11.9/python-3.11.9-embed-amd64.zip' -OutFile $zip
    }
    if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne '009D6BF7E3B2DDCA3D784FA09F90FE54336D5B60F0E0F305C37F400BF83CFD3B') {
        throw 'Unexpected embedded Python archive'
    }
    Expand-Archive -LiteralPath $zip -DestinationPath $runtime
    & .\preview\build.ps1
    & (Join-Path $runtime 'python.exe') -I -B -S .\ml_train\package_mini.py
    if ($LASTEXITCODE) {throw 'Mini package build failed'}
    & $Compiler /Qp .\installer\setup.iss
    if ($LASTEXITCODE) {throw 'Installer build failed'}
    $checksums = foreach ($path in $setup, $mini) {
        $file = Get-Item -LiteralPath $path
        $hash = Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256
        "$($hash.Hash.ToLowerInvariant())  $($file.Name)"
    }
    Set-Content -LiteralPath dist\SHA256SUMS.txt -Value $checksums -Encoding ascii
} finally { Pop-Location }
