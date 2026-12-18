param([ValidateSet('demo','dashboard','test')][string]$Task = 'dashboard')
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$projectPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $projectPython)) {
    throw 'Create .venv and install requirements first. See README.md.'
}
if ($Task -eq 'demo') {
    & $projectPython -m smartcity.data demo
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $projectPython -m smartcity.pipeline --overwrite
} elseif ($Task -eq 'test') {
    & $projectPython -m pytest -q
} else {
    & $projectPython -m streamlit run app.py
}
exit $LASTEXITCODE
