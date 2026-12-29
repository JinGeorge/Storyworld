param([ValidateSet('api','web','build','test','seed','verify','rehearse','manual','brief')][string]$Task = 'test', [string]$RunId, [string]$InputValue)
$ErrorActionPreference = 'Stop'
$node = (Get-Command node).Source
if ([int](& $node -p "process.versions.node.split('.')[0]") -lt 22) {
    $node = Join-Path $HOME '.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe'
    if (-not (Test-Path -LiteralPath $node)) { throw 'Install Node 22 or newer.' }
}
$python = Join-Path $PSScriptRoot 'apps\api\.venv\Scripts\python.exe'
$env:NEXT_TELEMETRY_DISABLED = '1'
$oldPath = $env:Path
$oldDatabase = $env:STORYWORLD_DATABASE_URL
Push-Location $PSScriptRoot
try {
    $env:Path = "$(Split-Path $node);$oldPath"
    switch ($Task) {
        { $_ -in 'seed','verify','rehearse','manual','brief','api' } {
            if (!$env:STORYWORLD_DATABASE_URL -and ($Task -ne 'api' -or (Test-Path .env))) {
                $password = (Get-Content .env | Where-Object { $_ -match '^POSTGRES_PASSWORD=' }) -replace '^POSTGRES_PASSWORD=', ''
                if (!$password) { throw 'Set POSTGRES_PASSWORD in .env first.' }
                $env:STORYWORLD_DATABASE_URL = "postgresql://storyworld:$([Uri]::EscapeDataString($password))@127.0.0.1:5433/storyworld"
            }
            $options = @()
            if ($Task -eq 'seed' -and $RunId) { $options = @('--story', $RunId) }
            if ($Task -eq 'verify') {
                if (!$RunId) { throw 'Specify a run UUID.' }
                $options = @('--verify', $RunId)
            }
            if ($Task -eq 'manual') { $InputValue = (Resolve-Path -LiteralPath $InputValue -ErrorAction Stop).Path }
            Set-Location apps/api
            if ($Task -eq 'api') {
                & $python -m uvicorn storyworld.main:app --host 127.0.0.1 --port 8000
            } elseif ($Task -in 'manual','brief') {
                & $python -m storyworld.manual $Task $RunId $InputValue
            } elseif ($Task -eq 'rehearse') {
                if (!$RunId) { throw 'Specify a run UUID.' }
                & $python -m storyworld.rehearse $RunId
            } else {
                & $python -m storyworld.runs @options
            }
        }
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
} finally {
    $env:Path = $oldPath
    $env:STORYWORLD_DATABASE_URL = $oldDatabase
    Pop-Location
}
