$projectRoot = Split-Path -Parent $PSScriptRoot
$mysqlAdmin = Join-Path $projectRoot ".runtime\mysql-8.4.10-winx64\bin\mysqladmin.exe"

& $mysqlAdmin --protocol=tcp --host=127.0.0.1 --port=3307 --user=root shutdown

