# TubePilot AI - Local Ollama Installation on E: Drive
$ErrorActionPreference = "Stop"

$installDir = "E:\Ollama"
$modelsDir = "E:\Ollama\models"

if (-not (Test-Path $installDir)) {
    New-Item -ItemType Directory -Path $installDir -Force | Out-Null
}
if (-not (Test-Path $modelsDir)) {
    New-Item -ItemType Directory -Path $modelsDir -Force | Out-Null
}

$env:OLLAMA_INSTALL_DIR = $installDir
$env:OLLAMA_MODELS = $modelsDir
$env:OLLAMA_DEBUG = "1"

Write-Host "[Ollama] Downloading and installing official Ollama to $installDir..." -ForegroundColor Cyan
Invoke-RestMethod https://ollama.com/install.ps1 | Invoke-Expression

if (Test-Path "$installDir\ollama.exe") {
    Write-Host "[Ollama] Successfully installed at $installDir\ollama.exe" -ForegroundColor Green
    & "$installDir\ollama.exe" --version
} else {
    Write-Error "[Ollama] Installation did not produce $installDir\ollama.exe"
}

