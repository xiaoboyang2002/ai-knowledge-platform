param(
    [ValidateSet("all", "admin", "chat", "rag", "web")]
    [string]$Service = "all"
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

$started = @()

function Start-ServiceProcess([string]$name, [string]$file, [string[]]$arguments, [string]$workdir) {
    Write-Host "Starting $name ..."
    $proc = Start-Process -FilePath $file -ArgumentList $arguments -WorkingDirectory $workdir -PassThru
    $script:started += [pscustomobject]@{ Name = $name; Pid = $proc.Id }
}

if ($Service -in @("all", "admin")) {
    Start-ServiceProcess "admin" $pyAdmin @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8200") (Join-Path $root "services\admin")
}
if ($Service -in @("all", "chat")) {
    Start-ServiceProcess "chat" $pyChat @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8100") (Join-Path $root "services\chat")
}
if ($Service -in @("all", "rag")) {
    Start-ServiceProcess "rag" $pyRag @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000") (Join-Path $root "services\rag")
}
if ($Service -in @("all", "web")) {
    Start-ServiceProcess "web" "npm.cmd" @("run", "dev", "--", "--host", "127.0.0.1") (Join-Path $root "web")
}

Write-Host ""
Write-Host "Started:"
$started | Format-Table -AutoSize
Write-Host "Admin : http://127.0.0.1:8200/docs"
Write-Host "Chat  : http://127.0.0.1:8100/docs"
Write-Host "RAG   : http://127.0.0.1:8000/docs"
Write-Host "Web   : http://127.0.0.1:5173"
Write-Host ""
Write-Host "Stop with: $started | ForEach-Object { Stop-Process -Id `$_.Pid -Force }"
