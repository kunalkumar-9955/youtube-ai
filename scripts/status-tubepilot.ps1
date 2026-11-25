# TubePilot AI - System Status Monitor (Windows 11)
$ErrorActionPreference = "Continue"

Write-Host "`n=======================================================" -ForegroundColor Cyan
Write-Host "         TUBEPILOT AI - SYSTEM STATUS MONITOR          " -ForegroundColor Cyan
Write-Host "=======================================================" -ForegroundColor Cyan

function Test-Port([string]$HostName, [int]$Port) {
    try {
        $client = New-Object System.Net.Sockets.TcpClient
        $iar = $client.BeginConnect($HostName, $Port, $null, $null)
        $wait = $iar.AsyncWaitHandle.WaitOne(1000, $false)
        if ($wait) {
            $client.EndConnect($iar)
            $client.Close()
            return $true
        }
        $client.Close()
        return $false
    } catch {
        return $false
    }
}

$services = @(
    @{ Name = "PostgreSQL 18"; Host = "127.0.0.1"; Port = 5432; Critical = $true },
    @{ Name = "Redis TCP Daemon"; Host = "127.0.0.1"; Port = 6379; Critical = $true },
    @{ Name = "Django Backend API"; Host = "127.0.0.1"; Port = 8000; Critical = $false },
    @{ Name = "Next.js Frontend Studio"; Host = "127.0.0.1"; Port = 3000; Critical = $false },
    @{ Name = "Ollama Local LLM"; Host = "127.0.0.1"; Port = 11434; Critical = $false }
)

Write-Host "`n[Port Connectivity Checks]" -ForegroundColor Yellow
foreach ($svc in $services) {
    $isOpen = Test-Port -HostName $svc.Host -Port $svc.Port
    if ($isOpen) {
        Write-Host "  [OK]   $($svc.Name.PadRight(25)) -> Port $($svc.Port) is OPEN" -ForegroundColor Green
    } else {
        $color = if ($svc.Critical) { "Red" } else { "DarkYellow" }
        $msg = if ($svc.Critical) { "[FAIL]" } else { "[INFO]" }
        Write-Host "  $msg $($svc.Name.PadRight(25)) -> Port $($svc.Port) is CLOSED" -ForegroundColor $color
    }
}

Write-Host "`n[Hardware & GPU Status]" -ForegroundColor Yellow
try {
    $gpuOut = nvidia-smi --query-gpu=name,memory.total,memory.used,utilization.gpu --format=csv,noheader,nounits 2>$null
    if ($gpuOut) {
        $parts = $gpuOut.Split(",")
        Write-Host "  [GPU]  $($parts[0].Trim()) | VRAM: $($parts[2].Trim())MB / $($parts[1].Trim())MB | Util: $($parts[3].Trim())%" -ForegroundColor Green
    } else {
        Write-Host "  [GPU]  NVIDIA GPU not detected or nvidia-smi unavailable." -ForegroundColor DarkYellow
    }
} catch {
    Write-Host "  [GPU]  GPU query unavailable." -ForegroundColor DarkYellow
}

Write-Host "`n=======================================================`n" -ForegroundColor Cyan

