param(
    [string]$Tags = "@TestRailId:C3960",
    [string]$TelemetryApiUrl = "http://127.0.0.1:8787",
    [ValidateRange(30, 3600)]
    [int]$TimeoutSeconds = 300
)

$ErrorActionPreference = "Stop"

function Assert-ListeningPort {
    param(
        [int]$Port,
        [string]$Purpose
    )

    $listener = Get-NetTCPConnection `
        -LocalAddress 127.0.0.1 `
        -LocalPort $Port `
        -State Listen `
        -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if (-not $listener) {
        throw "$Purpose is unavailable on localhost:$Port. Start .\telemetry_port_forwards.ps1 in another terminal first."
    }
}

function Show-LatestReplayTrace {
    $healthUrl = "$($TelemetryApiUrl.TrimEnd('/'))/healthz"
    try {
        Invoke-RestMethod -Uri $healthUrl -TimeoutSec 3 | Out-Null
    } catch {
        Write-Host ""
        Write-Host "Telemetry server is not running; find the trace later with:"
        Write-Host "python telemetry_api_client.py traces --since 10m --service fineract-replay-2390 --limit 5"
        return
    }

    $python = Join-Path $PSScriptRoot ".venv-python313\Scripts\python.exe"
    $client = Join-Path $PSScriptRoot "telemetry_api_client.py"
    $json = & $python $client traces `
        --api-url $TelemetryApiUrl `
        --since 10m `
        --service fineract-replay-2390 `
        --limit 5 `
        --format json
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "Could not query the latest failure trace."
        return
    }

    $result = $json | ConvertFrom-Json
    $latest = $result.results | Select-Object -First 1
    if ($latest) {
        Write-Host ""
        Write-Host "Latest completed replay trace ID: $($latest.trace_id)"
        Write-Host "Inspect source frames with:"
        Write-Host "python telemetry_api_client.py source $($latest.trace_id)"
    } else {
        Write-Host "No completed replay trace was found in the last 10 minutes."
    }
}

$replayExitCode = 1

Assert-ListeningPort 10443 "Fineract"
Assert-ListeningPort 65432 "PostgreSQL"

# FINERACT-2390 replay application and dedicated PostgreSQL connections.
$env:BASE_URL = "https://localhost:10443"
$env:INITIALIZATION_ENABLED = "true"
$env:TESTDB_HOSTNAME = "localhost"
$env:TESTDB_PORT = "65432"
$env:TESTDB_NAME = "fineract_default"
$env:TESTDB_USERNAME = "root"
$env:TESTDB_PASSWORD = "postgres"

Write-Host "Cleaning the E2E runner..."
& .\gradlew.bat :fineract-e2e-tests-runner:clean
if ($LASTEXITCODE -ne 0) {
    $replayExitCode = $LASTEXITCODE
} else {
    Write-Host "Running Cucumber scenario(s): $Tags"
    $gradle = Start-Process `
        -FilePath (Join-Path $PSScriptRoot "gradlew.bat") `
        -ArgumentList @(
            "-Duser.language=en",
            "-Duser.country=US",
            ":fineract-e2e-tests-runner:cucumber",
            "--tags=$Tags"
        ) `
        -WorkingDirectory $PSScriptRoot `
        -NoNewWindow `
        -PassThru
    if ($gradle.WaitForExit($TimeoutSeconds * 1000)) {
        $replayExitCode = $gradle.ExitCode
    } else {
        Write-Warning "The replay runner exceeded $TimeoutSeconds seconds. This is the expected FINERACT-2390 hanging-request symptom."
        & taskkill.exe /PID $gradle.Id /T /F 2>$null | Out-Null
        $replayExitCode = 124
    }
    Show-LatestReplayTrace
}

# On the buggy FINERACT-2390 image, C3960 is expected to hang in progressive
# EMI recalculation and may end through the runner timeout or a server error.
exit $replayExitCode
