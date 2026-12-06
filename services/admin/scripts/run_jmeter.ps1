param(
    [string]$HostName = "127.0.0.1",
    [int]$Port = 8200
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$jmx = Join-Path $root "jmeter\rbac_load_test.jmx"
$jtl = Join-Path $root "reports\jmeter.jtl"
$reportDir = Join-Path $root "reports\jmeter-report"
$runJmx = Join-Path $env:TEMP "rbac_load_test_run.jmx"

if (-not (Get-Command jmeter -ErrorAction SilentlyContinue)) {
    throw "jmeter not found. Install Apache JMeter and add its bin directory to PATH."
}
New-Item -ItemType Directory -Force -Path (Join-Path $root "reports") | Out-Null
if (Test-Path $jtl) { Remove-Item $jtl -Force }
if (Test-Path $reportDir) { Remove-Item $reportDir -Recurse -Force }

# Generate a temp JMX so IP values are substituted before JMeter starts.
$content = Get-Content -LiteralPath $jmx -Raw -Encoding UTF8
$content = $content.Replace('${__P(host,127.0.0.1)}', $HostName)
$content = $content.Replace('${__P(port,8200)}', [string]$Port)
Set-Content -LiteralPath $runJmx -Value $content -Encoding UTF8

jmeter -n -t $runJmx -l $jtl -e -o $reportDir
Write-Host "JMeter report: $reportDir\index.html"
