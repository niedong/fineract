param(
    [string]$Namespace = "fineract-replay-2348",
    [string]$BaseUrl = "https://127.0.0.1:10443",
    [ValidateRange(10000, 2000000)]
    [int]$Rows = 500000,
    [ValidateRange(1, 20)]
    [int]$Iterations = 3,
    [ValidateRange(0, 120)]
    [int]$ObservationSeconds = 20,
    [string]$CorrelationId
)

$ErrorActionPreference = "Stop"
$IndexNames = @(
    "idx_m_loan_am_all_map_base_loan_id",
    "idx_m_loan_am_all_map_base_loan_txn_id",
    "idx_m_loan_am_all_map_amort_loan_txn_id"
)
$FixtureAmount = "2348.000001"
if (-not $CorrelationId) { $CorrelationId = "replay-2348-$([guid]::NewGuid())" }
if ($CorrelationId -notmatch '^[A-Za-z0-9][A-Za-z0-9._:-]{0,100}$') {
    throw "CorrelationId must contain only safe alphanumeric/punctuation characters."
}
$RegressionCorrelationId = "$CorrelationId-regression"
$FixedCorrelationId = "$CorrelationId-fixed"
$StartedAt = [DateTimeOffset]::Now
$ReportDirectory = Join-Path $PSScriptRoot "build\reports\replay-2348\$CorrelationId"
$null = New-Item -ItemType Directory -Path $ReportDirectory -Force

function Invoke-Psql {
    param([Parameter(Mandatory)][string]$Sql, [switch]$TuplesOnly)
    $arguments = @("exec", "-n", $Namespace, "postgresql-0", "-c", "postgresql", "--",
        "psql", "-U", "root", "-d", "fineract_default", "-v", "ON_ERROR_STOP=1", "-P", "pager=off")
    if ($TuplesOnly) { $arguments += "-At" }
    $arguments += @("-c", $Sql)
    $output = & kubectl @arguments 2>&1
    if ($LASTEXITCODE -ne 0) { throw "PostgreSQL command failed:`n$($output -join [Environment]::NewLine)" }
    return $output
}

function Invoke-ReplayRequest {
    param([string]$Phase, [string]$PhaseCorrelationId, [long]$LoanId, [long]$TransactionId)
    $uri = "$($BaseUrl.TrimEnd('/'))/fineract-provider/api/v1/internal/replay/amortization-allocation?loanId=$LoanId&baseTransactionId=$TransactionId&iterations=$Iterations"
    $responsePath = Join-Path $ReportDirectory "$Phase-response.json"
    $measurement = & curl.exe --silent --show-error --insecure --user "mifos:password" `
        --header "Fineract-Platform-TenantId: default" --header "X-Correlation-ID: $PhaseCorrelationId" `
        --output $responsePath --write-out "%{http_code}|%{time_total}" $uri
    if ($LASTEXITCODE -ne 0) { throw "Replay request failed during $Phase phase." }
    $parts = $measurement -split '\|'
    return [pscustomobject]@{
        phase = $Phase
        http_status = [int]$parts[0]
        duration_ms = [math]::Round(([double]::Parse($parts[1], [Globalization.CultureInfo]::InvariantCulture) * 1000), 3)
        correlation_id = $PhaseCorrelationId
    }
}

function Get-Plan {
    param([long]$LoanId, [long]$TransactionId, [string]$Path)
    $plan = Invoke-Psql -Sql @"
EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)
SELECT COALESCE(SUM(CASE WHEN amortization_type = 'AM' THEN amount WHEN amortization_type = 'AM_ADJ' THEN (0 - amount) ELSE 0 END), 0)
FROM m_loan_amortization_allocation_mapping
WHERE base_loan_transaction_id = $TransactionId AND loan_id = $LoanId;
"@
    $plan | Set-Content -Path $Path -Encoding utf8
    return ($plan -join [Environment]::NewLine)
}

function Get-Stats {
    return ((Invoke-Psql -TuplesOnly -Sql @"
SELECT json_build_object('seq_scan', seq_scan, 'idx_scan', idx_scan, 'seq_tup_read', seq_tup_read,
  'idx_tup_fetch', idx_tup_fetch, 'live_rows', n_live_tup)
FROM pg_stat_user_tables WHERE relname = 'm_loan_amortization_allocation_mapping';
"@) -join "")
}

Write-Host "FINERACT-2348 replay started: $($StartedAt.ToString('o'))" -ForegroundColor Cyan
Write-Host "Replay correlation ID: $CorrelationId" -ForegroundColor Cyan
Write-Host "Regression correlation ID: $RegressionCorrelationId"
Write-Host "Fixed correlation ID: $FixedCorrelationId"

$idRows = @(Invoke-Psql -TuplesOnly -Sql "SELECT loan_id || '|' || id FROM m_loan_transaction ORDER BY id LIMIT 2;")
if ($idRows.Count -lt 2) {
    throw "Two real loan transactions are required. Run the bounded C47 loan E2E scenario until two transactions exist."
}
$targetIds = $idRows[0].Trim() -split '\|'
$noiseIds = $idRows[1].Trim() -split '\|'
$LoanId = [long]$targetIds[0]
$TransactionId = [long]$targetIds[1]
$NoiseLoanId = [long]$noiseIds[0]
$NoiseTransactionId = [long]$noiseIds[1]
$TargetRows = [math]::Min(1000, [math]::Max(100, [math]::Floor($Rows / 100)))
Write-Host "Using target loan/transaction $LoanId/$TransactionId and noise loan/transaction $NoiseLoanId/$NoiseTransactionId."

$dropSql = ($IndexNames | ForEach-Object { "DROP INDEX IF EXISTS $_;" }) -join [Environment]::NewLine
Invoke-Psql -Sql "$dropSql DELETE FROM m_loan_amortization_allocation_mapping WHERE amount = $FixtureAmount;" | Write-Host
Invoke-Psql -Sql @"
INSERT INTO m_loan_amortization_allocation_mapping
  (loan_id, base_loan_transaction_id, date, amortization_loan_transaction_id, amortization_type, amount)
SELECT $LoanId, $TransactionId, DATE '2025-01-01' + (g % 365)::integer, $TransactionId, 'AM', $FixtureAmount
FROM generate_series(1, $TargetRows) AS generated(g);
INSERT INTO m_loan_amortization_allocation_mapping
  (loan_id, base_loan_transaction_id, date, amortization_loan_transaction_id, amortization_type, amount)
SELECT $NoiseLoanId, $NoiseTransactionId, DATE '2025-01-01' + (g % 365)::integer, $NoiseTransactionId, 'AM', $FixtureAmount
FROM generate_series(1, $($Rows - $TargetRows)) AS generated(g);
ANALYZE m_loan_amortization_allocation_mapping;
SELECT pg_stat_reset();
"@ | Write-Host

$RegressionPlan = Get-Plan -LoanId $LoanId -TransactionId $TransactionId -Path (Join-Path $ReportDirectory "regression-plan.txt")
Write-Host $RegressionPlan
$RegressionSample = Invoke-ReplayRequest -Phase "regression" -PhaseCorrelationId $RegressionCorrelationId -LoanId $LoanId -TransactionId $TransactionId
$RegressionStats = Get-Stats
if ($ObservationSeconds -gt 0) { Start-Sleep -Seconds $ObservationSeconds }

Write-Host "Applying the three indexes from upstream FINERACT-2348..."
Invoke-Psql -Sql "CREATE INDEX CONCURRENTLY idx_m_loan_am_all_map_base_loan_id ON m_loan_amortization_allocation_mapping(loan_id);" | Write-Host
Invoke-Psql -Sql "CREATE INDEX CONCURRENTLY idx_m_loan_am_all_map_base_loan_txn_id ON m_loan_amortization_allocation_mapping(base_loan_transaction_id);" | Write-Host
Invoke-Psql -Sql "CREATE INDEX CONCURRENTLY idx_m_loan_am_all_map_amort_loan_txn_id ON m_loan_amortization_allocation_mapping(amortization_loan_transaction_id);" | Write-Host
Invoke-Psql -Sql "ANALYZE m_loan_amortization_allocation_mapping; SELECT pg_stat_reset();" | Write-Host
$FixedPlan = Get-Plan -LoanId $LoanId -TransactionId $TransactionId -Path (Join-Path $ReportDirectory "fixed-plan.txt")
Write-Host $FixedPlan
$FixedSample = Invoke-ReplayRequest -Phase "fixed" -PhaseCorrelationId $FixedCorrelationId -LoanId $LoanId -TransactionId $TransactionId
$FixedStats = Get-Stats
if ($ObservationSeconds -gt 0) { Start-Sleep -Seconds $ObservationSeconds }
$EndedAt = [DateTimeOffset]::Now

$summary = [ordered]@{
    replay = "FINERACT-2348"; started_at = $StartedAt.ToString("o"); ended_at = $EndedAt.ToString("o")
    correlation_id = $CorrelationId; regression_correlation_id = $RegressionCorrelationId; fixed_correlation_id = $FixedCorrelationId
    fixture_rows = $Rows; target_rows = $TargetRows; loan_id = $LoanId; base_transaction_id = $TransactionId
    regression_table_stats = $RegressionStats | ConvertFrom-Json; fixed_table_stats = $FixedStats | ConvertFrom-Json
    requests = @($RegressionSample, $FixedSample)
}
$summary | ConvertTo-Json -Depth 8 | Set-Content -Path (Join-Path $ReportDirectory "summary.json") -Encoding utf8
$summary.requests | Format-Table phase, http_status, duration_ms, correlation_id -AutoSize
Write-Host "Regression table stats: $RegressionStats"
Write-Host "Fixed table stats: $FixedStats"
Write-Host "Evidence directory: $ReportDirectory"
Write-Host "Cleaning the bounded fixture while retaining the fixed indexes..."
Invoke-Psql -Sql "DELETE FROM m_loan_amortization_allocation_mapping WHERE amount = $FixtureAmount; ANALYZE m_loan_amortization_allocation_mapping;" | Write-Host
