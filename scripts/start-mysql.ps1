$projectRoot = Split-Path -Parent $PSScriptRoot
$mysqlRoot = Join-Path $projectRoot ".runtime\mysql-8.4.10-winx64"
$mysqlConfig = Join-Path $projectRoot ".runtime\my.ini"
$server = Join-Path $mysqlRoot "bin\mysqld.exe"

if (Get-Process mysqld -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $server }) {
    Write-Host "TGS MySQL is already running on port 3307."
    exit 0
}

Start-Process -FilePath $server -ArgumentList "--defaults-file=$mysqlConfig" -WindowStyle Hidden
Write-Host "TGS MySQL is starting on port 3307."

