param(
    [ValidateSet("all", "admin", "chat", "rag", "web", "gateway")]
    [string]$Service = "all",
    [switch]$Seed
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

function Resolve-Python([string]$envName, [string]$fallback) {
    $candidate = [Environment]::GetEnvironmentVariable($envName)
    if ($candidate -and (Test-Path $candidate)) { return $candidate }
    return $fallback
}

$pyAdmin = Resolve-Python "PYTHON_ADMIN" "python"
$pyChat = Resolve-Python "PYTHON_CHAT" "python"
$pyRag = Resolve-Python "PYTHON_RAG" "python"

function Invoke-Migration([string]$name, [string]$python, [string]$workdir) {
    Write-Host "Migrating $name ..."
    Push-Location $workdir
    try {
        & $python -m alembic upgrade head
        if ($LASTEXITCODE -ne 0) { throw "$name migration failed" }
    } finally {
        Pop-Location
    }
}

$started = @()

function Start-ServiceProcess([string]$name, [string]$file, [string[]]$arguments, [string]$workdir) {
    Write-Host "Starting $name ..."
    $proc = Start-Process -FilePath $file -ArgumentList $arguments -WorkingDirectory $workdir -PassThru
    $script:started += [pscustomobject]@{ Name = $name; Pid = $proc.Id }
}

if ($Service -in @("all", "admin")) {
    $adminDir = Join-Path $root "services\admin"
    Invoke-Migration "admin" $pyAdmin $adminDir
    if ($Seed) {
        Push-Location $adminDir
        try {
            & $pyAdmin -m app.seed
            if ($LASTEXITCODE -ne 0) { throw "admin seed failed" }
        } finally {
            Pop-Location
        }
    }
    Start-ServiceProcess "admin" $pyAdmin @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8200") $adminDir
}
if ($Service -in @("all", "chat")) {
    $chatDir = Join-Path $root "services\chat"
    Invoke-Migration "chat" $pyChat $chatDir
    Start-ServiceProcess "chat" $pyChat @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8100") $chatDir
}
if ($Service -in @("all", "rag")) {
    Start-ServiceProcess "rag" $pyRag @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000") (Join-Path $root "services\rag")
}
if ($Service -in @("all", "web")) {
    Start-ServiceProcess "web" "npm.cmd" @("run", "dev", "--", "--host", "127.0.0.1") (Join-Path $root "web")
}
if ($Service -eq "gateway") {
    Start-ServiceProcess "gateway" "node.exe" @("scripts/gateway.mjs") $root
}

Write-Host ""
Write-Host "Started:"
$started | Format-Table -AutoSize
Write-Host "Admin : http://127.0.0.1:8200/docs"
Write-Host "Chat  : http://127.0.0.1:8100/docs"
Write-Host "RAG   : http://127.0.0.1:8000/docs"
Write-Host "Web   : http://127.0.0.1:5173"
Write-Host "Gateway: http://127.0.0.1:8080 (需先 npm run build, 再 -Service gateway)"
Write-Host ""
if ($script:started.Count -gt 0) {
    $ids = ($script:started | ForEach-Object { $_.Pid }) -join ','
    Write-Host "Stop with: Stop-Process -Id $ids -Force"
} else {
    Write-Host "No process started."
}
