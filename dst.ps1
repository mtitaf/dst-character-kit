$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$config = Join-Path $root 'local.json'
$pythonExe = 'python'
if (Test-Path -LiteralPath $config) {
    $settings = Get-Content -LiteralPath $config -Raw -Encoding utf8 | ConvertFrom-Json
    if ($settings.python) {
        $pythonExe = $settings.python
        if (-not [IO.Path]::IsPathRooted($pythonExe)) {
            $pythonExe = Join-Path $root $pythonExe
        }
    }
} elseif (Test-Path -LiteralPath (Join-Path $root '.venv/Scripts/python.exe')) {
    $pythonExe = Join-Path $root '.venv/Scripts/python.exe'
}
& $pythonExe -X utf8 (Join-Path $root 'dst.py') @args
exit $LASTEXITCODE
