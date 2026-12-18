param([string]$PythonPath = 'python')
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force .tools | Out-Null

if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    & $PythonPath -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Virtual environment creation failed. Use a standard Python 3.11 or 3.12 installation.' }
}
$projectPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $projectPython -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }

$javaFolders = @(Get-ChildItem -LiteralPath .tools -Directory -Filter 'jdk*')
if (-not $env:JAVA_HOME -and $javaFolders.Count -eq 0) {
    Write-Host 'Downloading portable Java 17 from Eclipse Adoptium...'
    Invoke-WebRequest -Uri 'https://api.adoptium.net/v3/binary/latest/17/ga/windows/x64/jdk/hotspot/normal/eclipse' -OutFile .tools\jdk.zip
    Expand-Archive -LiteralPath .tools\jdk.zip -DestinationPath .tools -Force
}

$adapterPath = Join-Path $PSScriptRoot '.tools\hadoop-bare-naked-local-fs-0.1.0.jar'
if (-not (Test-Path -LiteralPath $adapterPath)) {
    Invoke-WebRequest -Uri 'https://repo.maven.apache.org/maven2/com/globalmentor/hadoop-bare-naked-local-fs/0.1.0/hadoop-bare-naked-local-fs-0.1.0.jar' -OutFile $adapterPath
}
$expectedHash = 'E0CC30FB0531EB0B59468DC0ABF5B257533D2365B5E9F45E795EDD707AA78C62'
if ((Get-FileHash -LiteralPath $adapterPath -Algorithm SHA256).Hash -ne $expectedHash) {
    throw 'Filesystem adapter checksum mismatch.'
}
Write-Host 'Ready. Run ./run.ps1 demo, then ./run.ps1 dashboard.'
