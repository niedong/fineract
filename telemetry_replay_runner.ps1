param(
    [Parameter(Mandatory)]
    [ValidateSet("2390", "2665", "2668", "2111", "2081", "1678", "1724", "1981", "2234", "1926", "1495", "1909", "2559", "2348", "2181", "2455", "all")]
    [string]$Scenario,
    [string]$ReplayScope = "fineract-replay-unified",
    [string]$TelemetryService,
    [string]$TelemetryApiUrl = "http://127.0.0.1:8787",
    [string]$BaseUrl = "https://localhost:10443",
    [bool]$InitializationEnabled = $true,
    [string]$TestDbHostname = "localhost",
    [int]$TestDbPort = 65432,
    [string]$TestDbName = "fineract_default",
    [string]$TestDbUsername = "root",
    [string]$TestDbPassword = "postgres",
    [bool]$ManageKubernetesReplayMode = $true,
    [string]$KubernetesNamespace = "fineract-replay-unified",
    [ValidateRange(30, 3600)]
    [int]$ClientReadTimeoutSeconds = 3600,
    [ValidateRange(30, 3600)]
    [int]$TimeoutSeconds = 3600,
    [string]$ResultFile = "replay-session-results.json",
    [switch]$SkipTelemetryLookup,
    [switch]$SkipClean
)

$ErrorActionPreference = "Stop"

$Scenarios = [ordered]@{
    "2390" = [pscustomobject]@{ Tags = "@TestRailId:C3960"; Description = "CPU saturation / hanging request" }
    "2665" = [pscustomobject]@{ Tags = "@TestRailId:C4698"; Description = "loan override NullPointerException" }
    "2668" = [pscustomobject]@{ Tags = "@FINERACT-2668"; Description = "repayment-template memory amplification" }
    "2111" = [pscustomobject]@{ Tags = "@FINERACT-2111"; Description = "loan transaction N+1 queries" }
    "2081" = [pscustomobject]@{ Tags = $null; Description = "calendar-instance missing composite index" }
    "1678" = [pscustomobject]@{ Tags = $null; Description = "tenant-wide overdue COB query amplification" }
    "1724" = [pscustomobject]@{ Tags = $null; Description = "JMS producer session/resource leak" }
    "1981" = [pscustomobject]@{ Tags = $null; Description = "progressive EMI recomputation amplification" }
    "2234" = [pscustomobject]@{ Tags = $null; Description = "loan transaction materialization" }
    "1926" = [pscustomobject]@{ Tags = $null; Description = "trial-balance UNION query amplification" }
    "1495" = [pscustomobject]@{ Tags = $null; Description = "entity-based savings-interest persistence" }
    "1909" = [pscustomobject]@{ Tags = $null; Description = "command deadlock without retry" }
    "2559" = [pscustomobject]@{ Tags = $null; Description = "redundant classification mapping query" }
    "2348" = [pscustomobject]@{ Tags = $null; Description = "missing amortization-allocation indexes" }
    "2181" = [pscustomobject]@{ Tags = $null; Description = "pgjdbc metadata regression" }
    "2455" = [pscustomobject]@{ Tags = $null; Description = "external-event generic-plan bloat" }
}

function Assert-ListeningPort {
    param([int]$Port, [string]$Purpose)

    $listener = Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($listener) { return }

    $client = [System.Net.Sockets.TcpClient]::new()
    try {
        $connection = $client.ConnectAsync("127.0.0.1", $Port)
        if (-not $connection.Wait(3000) -or -not $client.Connected) {
            throw "connection failed"
        }
    } catch {
        throw "$Purpose is unavailable on localhost:$Port. Start .\telemetry_port_forwards.ps1 in another terminal first."
    } finally {
        $client.Dispose()
    }
}

function Show-ReplayTelemetry {
    param([string]$CorrelationId)

    try {
        Invoke-RestMethod -Uri "$($TelemetryApiUrl.TrimEnd('/'))/healthz" -TimeoutSec 3 | Out-Null
    } catch {
        Write-Host "Telemetry API is unavailable. Retrieve this replay later with:"
        Write-Host "python telemetry_api_client.py replay $CorrelationId --scope $ReplayScope --service $TelemetryService --since 1h --rows all"
        return
    }

    $python = Join-Path $PSScriptRoot ".venv-python313\Scripts\python.exe"
    $client = Join-Path $PSScriptRoot "telemetry_api_client.py"
    for ($attempt = 1; $attempt -le 6; $attempt++) {
        $json = & $python $client traces --api-url $TelemetryApiUrl --since 1h --service $TelemetryService `
            --scope $ReplayScope --correlation-id $CorrelationId --limit 1000 --rows all --format json
        if ($LASTEXITCODE -eq 0) {
            $result = $json | ConvertFrom-Json
            if ($result.count -gt 0) {
                Write-Host "Exact traces for correlation ID $CorrelationId`:"
                foreach ($trace in $result.results) {
                    Write-Host "  $($trace.trace_id)  $($trace.root_operation)  $($trace.duration_ms) ms"
                }
                break
            }
        }
        if ($attempt -lt 6) { Start-Sleep -Seconds 5 }
    }
    Write-Host "Correlated evidence command:"
    Write-Host "python telemetry_api_client.py replay $CorrelationId --scope $ReplayScope --service $TelemetryService --since 1h --rows all"
}

function Set-ReplayMode {
    param([string]$ScenarioId)

    if (-not $ManageKubernetesReplayMode) { return }

    Write-Host "Selecting unified-image replay mode: $ScenarioId" -ForegroundColor Cyan
    & kubectl -n $KubernetesNamespace set env deployment/fineract "FINERACT_REPLAY_SCENARIO=$ScenarioId" | Out-Host
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to select replay mode $ScenarioId in namespace $KubernetesNamespace."
    }
    & kubectl -n $KubernetesNamespace rollout status deployment/fineract --timeout=10m | Out-Host
    if ($LASTEXITCODE -ne 0) {
        throw "Fineract did not become ready after selecting replay mode $ScenarioId."
    }
}

function Invoke-ReplayScenario {
    param([string]$ScenarioId)

    $definition = $Scenarios[$ScenarioId]
    $correlationId = "replay-$ScenarioId-$([guid]::NewGuid().ToString())"
    $started = Get-Date
    Write-Host ""
    Write-Host "FINERACT-$ScenarioId replay started at $($started.ToString('o'))" -ForegroundColor Cyan
    Write-Host "Description: $($definition.Description)"
    Write-Host "Correlation ID: $correlationId" -ForegroundColor Cyan

    Set-ReplayMode -ScenarioId $ScenarioId

    if ($definition.Tags -and -not $SkipClean) {
        & .\gradlew.bat :fineract-e2e-tests-runner:clean | Out-Host
        if ($LASTEXITCODE -ne 0) {
            throw "Unable to clean the E2E runner before FINERACT-$ScenarioId."
        }
    }

    $env:REPLAY_CORRELATION_ID = $correlationId
    $python = Join-Path $PSScriptRoot ".venv-python313\Scripts\python.exe"
    if (-not (Test-Path -LiteralPath $python)) { $python = "python" }
    $dbDsn = "postgresql://$TestDbUsername`:$TestDbPassword@$TestDbHostname`:$TestDbPort/$TestDbName"
    if ($ScenarioId -eq "2081") {
        $runner = Join-Path $PSScriptRoot "replay_calendar_index.py"
        $process = Start-Process -FilePath $python -ArgumentList @(
            $runner,
            "--base-url=$BaseUrl",
            "--database-host=$TestDbHostname",
            "--database-port=$TestDbPort",
            "--database-name=$TestDbName",
            "--database-user=$TestDbUsername",
            "--database-password=$TestDbPassword",
            "--correlation-id=$correlationId"
        ) -WorkingDirectory $PSScriptRoot -NoNewWindow -PassThru
    } elseif ($definition.Tags) {
        $process = Start-Process -FilePath (Join-Path $PSScriptRoot "gradlew.bat") -ArgumentList @(
            "-Duser.language=en",
            "-Duser.country=US",
            ":fineract-e2e-tests-runner:cucumber",
            "--tags=$($definition.Tags)",
            "-x",
            ":fineract-e2e-tests-runner:allureReport"
        ) -WorkingDirectory $PSScriptRoot -NoNewWindow -PassThru
    } else {
        $runner = $null
        $arguments = @()
        switch ($ScenarioId) {
            "1678" { $runner = "replay_overdue_cob.py"; $arguments = @("--phase=regression", "--loan-id=1", "--iterations=100") }
            "1724" { $runner = "replay_jms_session_leak.py"; $arguments = @("--phase=regression", "--batches=200", "--events-per-batch=4", "--payload-bytes=1024") }
            "1981" { $runner = "replay_emi_recomputation.py"; $arguments = @("--phase=regression", "--installments=12", "--repeats=3") }
            "2234" { $runner = "replay_transaction_materialization.py"; $arguments = @("--phase=regression", "--loan-id=1", "--iterations=100") }
            "1926" { $runner = "replay_trial_balance.py"; $arguments = @("--phase=regression", "--db-dsn=$dbDsn", "--prepare-fixture=50000", "--cleanup-after") }
            "1495" { $runner = "replay_savings_interest_persistence.py"; $arguments = @("--phase=regression", "--db-dsn=$dbDsn", "--accounts=20", "--thread-pool-size=2", "--batch-size=10") }
            "1909" { $runner = "replay_command_deadlock.py"; $arguments = @("--phase=regression", "--db-dsn=$dbDsn", "--pairs=5") }
            "2559" { $runner = "replay_redundant_classification_query.py"; $arguments = @("--loan-product-id=1", "--iterations=200") }
            "2348" { $runner = "replay_amortization_indexes.py"; $arguments = @("--db-dsn=$dbDsn", "--rows=250000", "--iterations=3") }
            "2181" { $runner = "replay_jdbc_metadata.py"; $arguments = @("--phase=regression", "--max-relations=100") }
            "2455" { $runner = "replay_external_event_plan_bloat.py"; $arguments = @("--phase=regression", "--db-dsn=$dbDsn", "--batch-sizes=1,10,50,100,250") }
        }
        $arguments += @("--base-url=$BaseUrl", "--correlation-id=$correlationId")
        $process = Start-Process -FilePath $python -ArgumentList (@((Join-Path $PSScriptRoot $runner)) + $arguments) `
            -WorkingDirectory $PSScriptRoot -NoNewWindow -PassThru
    }
    # Materialize the native process handle before it exits so Windows PowerShell
    # can reliably expose ExitCode after WaitForExit().
    $null = $process.Handle

    if ($process.WaitForExit($TimeoutSeconds * 1000)) {
        $process.WaitForExit()
        $process.Refresh()
        $exitCode = $process.ExitCode
    } else {
        Write-Warning "FINERACT-$ScenarioId exceeded the configured $TimeoutSeconds-second limit."
        & taskkill.exe /PID $process.Id /T /F 2>$null | Out-Null
        $exitCode = 124
    }

    $ended = Get-Date
    if (-not $SkipTelemetryLookup) {
        if ($ScenarioId -in @("2081", "2348")) {
            Show-ReplayTelemetry -CorrelationId "$correlationId-regression"
            Show-ReplayTelemetry -CorrelationId "$correlationId-fixed"
        } else {
            Show-ReplayTelemetry -CorrelationId $correlationId
        }
    }
    return [pscustomobject]@{
        Scenario = "FINERACT-$ScenarioId"
        Started = $started.ToString("o")
        Ended = $ended.ToString("o")
        CorrelationId = $correlationId
        RegressionCorrelationId = if ($ScenarioId -in @("2081", "2348")) { "$correlationId-regression" } else { $null }
        FixedCorrelationId = if ($ScenarioId -in @("2081", "2348")) { "$correlationId-fixed" } else { $null }
        ExitCode = $exitCode
    }
}

if (-not $TelemetryService) { $TelemetryService = $ReplayScope }
Assert-ListeningPort ([uri]$BaseUrl).Port "Fineract"
Assert-ListeningPort $TestDbPort "PostgreSQL"

$env:BASE_URL = $BaseUrl
$env:INITIALIZATION_ENABLED = $InitializationEnabled.ToString().ToLowerInvariant()
$env:TESTDB_HOSTNAME = $TestDbHostname
$env:TESTDB_PORT = $TestDbPort.ToString()
$env:TESTDB_NAME = $TestDbName
$env:TESTDB_USERNAME = $TestDbUsername
$env:TESTDB_PASSWORD = $TestDbPassword
$env:CLIENT_READ_TIMEOUT = $ClientReadTimeoutSeconds.ToString()

Write-Host "Effective replay HTTP client read timeout: $ClientReadTimeoutSeconds seconds"
Write-Host "Effective replay process timeout: $TimeoutSeconds seconds"

$requested = if ($Scenario -eq "all") {
    @("2390", "2665", "2668", "2111", "1678", "1724", "1981", "2234", "1926", "1495", "1909", "2559", "2348", "2181", "2455", "2081")
} else { @($Scenario) }
$results = try {
    foreach ($scenarioId in $requested) { Invoke-ReplayScenario -ScenarioId $scenarioId }
} finally {
    Set-ReplayMode -ScenarioId "none"
}

Write-Host ""
Write-Host "Replay session summary" -ForegroundColor Cyan
$results | Format-Table Scenario, Started, Ended, CorrelationId, ExitCode -AutoSize
$results | ConvertTo-Json | Set-Content -LiteralPath $ResultFile -Encoding utf8
Write-Host "Session results: $((Resolve-Path -LiteralPath $ResultFile).Path)"
exit 0
