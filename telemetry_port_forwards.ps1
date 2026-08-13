param(
    [string]$ReplayNamespace = "fineract-replay-unified",
    [string]$ObservabilityNamespace = "observability"
)

$ErrorActionPreference = "Stop"
$ManagedProcesses = @()

function Test-ListeningPort {
    param([int]$Port)

    return $null -ne (Get-NetTCPConnection `
        -LocalAddress 127.0.0.1 `
        -LocalPort $Port `
        -State Listen `
        -ErrorAction SilentlyContinue |
        Select-Object -First 1)
}

function Start-KubernetesPortForward {
    param(
        [string]$Namespace,
        [string]$Service,
        [string[]]$Mappings,
        [int[]]$LocalPorts
    )

    foreach ($port in $LocalPorts) {
        if (Test-ListeningPort -Port $port) {
            throw "localhost:$port is already in use. Stop the existing listener and run this script again."
        }
    }

    Write-Host "Starting $Namespace/$Service ($($Mappings -join ', '))..."
    $process = Start-Process `
        -FilePath "kubectl" `
        -ArgumentList (@(
            "port-forward",
            "--address", "127.0.0.1",
            "-n", $Namespace,
            "svc/$Service"
        ) + $Mappings) `
        -WindowStyle Hidden `
        -PassThru

    $script:ManagedProcesses += [pscustomobject]@{
        Namespace = $Namespace
        Service = $Service
        Process = $process
        LocalPorts = $LocalPorts
    }

    foreach ($attempt in 1..50) {
        Start-Sleep -Milliseconds 200
        if ($process.HasExited) {
            throw "kubectl port-forward for $Namespace/$Service exited with code $($process.ExitCode)."
        }

        $ready = $true
        foreach ($port in $LocalPorts) {
            if (-not (Test-ListeningPort -Port $port)) {
                $ready = $false
                break
            }
        }
        if ($ready) {
            $addresses = $LocalPorts | ForEach-Object { "127.0.0.1:$_" }
            Write-Host "Ready: $($addresses -join ', ')"
            return
        }
    }

    throw "Timed out waiting for $Namespace/$Service to open its local port(s)."
}

try {
    Start-KubernetesPortForward $ReplayNamespace "fineract" @("10443:8443") @(10443)
    Start-KubernetesPortForward $ReplayNamespace "postgresql" @("65432:5432") @(65432)
    Start-KubernetesPortForward $ObservabilityNamespace "prometheus" @("9090:9090") @(9090)
    Start-KubernetesPortForward $ObservabilityNamespace "loki" @("3100:3100") @(3100)
    Start-KubernetesPortForward $ReplayNamespace "tempo" `
        @("3200:3200", "4317:4317", "4318:4318") `
        @(3200, 4317, 4318)

    Write-Host ""
    Write-Host "All telemetry port-forwards are active."
    Write-Host "  Fineract:       https://127.0.0.1:10443"
    Write-Host "  PostgreSQL:     127.0.0.1:65432"
    Write-Host "  Prometheus:     http://127.0.0.1:9090"
    Write-Host "  Loki:           http://127.0.0.1:3100"
    Write-Host "  Tempo query:    http://127.0.0.1:3200"
    Write-Host "  OTLP/gRPC:      127.0.0.1:4317"
    Write-Host "  OTLP/HTTP:      http://127.0.0.1:4318"
    Write-Host ""
    Write-Host "Press Ctrl+C to stop every port-forward started by this script."

    while ($true) {
        foreach ($forward in $ManagedProcesses) {
            if ($forward.Process.HasExited) {
                throw "Port-forward for $($forward.Namespace)/$($forward.Service) exited unexpectedly with code $($forward.Process.ExitCode)."
            }
        }
        Start-Sleep -Seconds 1
    }
} finally {
    # Ctrl+C stops the active PowerShell pipeline. Use only direct .NET calls
    # here so cancellation cannot interrupt cleanup and leave kubectl
    # port-forward processes listening in the background.
    [Console]::WriteLine()
    foreach ($forward in $ManagedProcesses) {
        try {
            $forward.Process.Refresh()
            if (-not $forward.Process.HasExited) {
                [Console]::WriteLine(
                    [string]::Format(
                        "Stopping {0}/{1}...",
                        $forward.Namespace,
                        $forward.Service
                    )
                )
                $forward.Process.Kill()
                $null = $forward.Process.WaitForExit(3000)
            }
        } catch {
            [Console]::Error.WriteLine(
                [string]::Format(
                    "Could not stop {0}/{1} (PID {2}): {3}",
                    $forward.Namespace,
                    $forward.Service,
                    $forward.Process.Id,
                    $_.Exception.Message
                )
            )
        }
    }
    [Console]::WriteLine("All managed port-forwards have stopped.")
}
