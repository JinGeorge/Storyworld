param([ValidateSet('api','web','build','test')][string]$Task = 'test')
$ErrorActionPreference = 'Stop'
$node = (Get-Command node).Source
if ([int](& $node -p "process.versions.node.split('.')[0]") -lt 22) {
    $node = Join-Path $HOME '.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe'
    if (-not (Test-Path -LiteralPath $node)) { throw 'Install Node 22 or newer.' }
}
$python = Join-Path $PSScriptRoot 'apps\api\.venv\Scripts\python.exe'
$env:NEXT_TELEMETRY_DISABLED = '1'
Push-Location $PSScriptRoot
try {
    switch ($Task) {
        'api' { & $python -m uvicorn storyworld.main:app --app-dir apps/api --host 127.0.0.1 --port 8000 }
        'web' { Set-Location apps/web; & $node node_modules/next/dist/bin/next dev --webpack -H 127.0.0.1 }
        'build' { Set-Location apps/web; & $node node_modules/next/dist/bin/next build --webpack }
        'test' {
            & $node test.js
            if ($LASTEXITCODE) { throw 'Legacy checks failed.' }
            & $python -m pytest apps/api -q
            if ($LASTEXITCODE) { throw 'API checks failed.' }
            Set-Location apps/web
            & $node node_modules/typescript/bin/tsc --noEmit
        }
    }
    if ($LASTEXITCODE) { throw "$Task failed." }
} finally { Pop-Location }
