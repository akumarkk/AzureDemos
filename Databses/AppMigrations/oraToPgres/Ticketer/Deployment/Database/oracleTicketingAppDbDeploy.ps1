param(
    [string]$OracleSid = "oracledba",
    [string]$ServiceName = "TICKET_SVC",
    [string]$AppUser = "ticketing_app",
    [string]$AppPassword = "AppPass123",
    [string]$MigrationsDir = "..\..\db\oracle"
)

$ErrorActionPreference = "Stop"
$scriptDir = $PSScriptRoot
$env:ORACLE_SID = $OracleSid

function Resolve-FromScriptDir([string]$PathValue) {
    if ([System.IO.Path]::IsPathRooted($PathValue)) {
        return $PathValue
    }
    return [System.IO.Path]::GetFullPath((Join-Path $scriptDir $PathValue))
}

$resolvedMigrations = Resolve-FromScriptDir $MigrationsDir

Write-Host "==> 1. Checking listener and existing service_names on SID '$OracleSid'..." -ForegroundColor Cyan
lsnrctl status | Out-Null

$existingServicesRaw = & sqlplus -s / as sysdba @"
SET HEADING OFF FEEDBACK OFF PAGESIZE 0 VERIFY OFF
SELECT value FROM v`$parameter WHERE name = 'service_names';
EXIT;
"@

$existingList = ($existingServicesRaw -split ",") |
    ForEach-Object { $_.Trim() } |
    Where-Object { $_ -ne "" }

if ($existingList -notcontains $ServiceName) {
    $existingList += $ServiceName
}
$newServiceNames = ($existingList -join ",")

Write-Host "==> 2. Updating service_names to: $newServiceNames" -ForegroundColor Cyan
& sqlplus -s / as sysdba @"
WHENEVER SQLERROR EXIT SQL.SQLCODE
ALTER SYSTEM SET service_names = '$newServiceNames' SCOPE=BOTH;
EXIT;
"@

Start-Sleep -Seconds 3

Write-Host "==> 3. Creating user '$AppUser' (if not already present) and granting privileges..." -ForegroundColor Cyan
& sqlplus -s / as sysdba @"
WHENEVER SQLERROR EXIT SQL.SQLCODE
DECLARE
  v_cnt NUMBER := 0;
BEGIN
  SELECT COUNT(*) INTO v_cnt FROM dba_users WHERE username = UPPER('$AppUser');
  IF v_cnt = 0 THEN
    EXECUTE IMMEDIATE 'CREATE USER $AppUser IDENTIFIED BY "$AppPassword" DEFAULT TABLESPACE USERS TEMPORARY TABLESPACE TEMP QUOTA UNLIMITED ON USERS';
  END IF;
END;
/
GRANT CREATE SESSION, CREATE TABLE, CREATE SEQUENCE, CREATE VIEW, CREATE PROCEDURE, CREATE TRIGGER TO $AppUser;
EXIT;
"@

Write-Host "==> 4. Testing connection to localhost:1521/$ServiceName as '$AppUser'..." -ForegroundColor Cyan
& sqlplus -s "$AppUser/$AppPassword@//localhost:1521/$ServiceName" @"
WHENEVER SQLERROR EXIT SQL.SQLCODE
SELECT USER AS db_user, SYS_CONTEXT('USERENV', 'SERVICE_NAME') AS service_name FROM DUAL;
EXIT;
"@

$flywayCmd = Get-Command flyway -ErrorAction SilentlyContinue
$migrationsExists = Test-Path -LiteralPath $resolvedMigrations -PathType Container

if ($flywayCmd -and $migrationsExists) {
    Write-Host "==> 5. Running Flyway migrations from '$resolvedMigrations'..." -ForegroundColor Cyan
    flyway migrate `
      "-url=jdbc:oracle:thin:@//localhost:1521/$ServiceName" `
      "-user=$AppUser" `
      "-password=$AppPassword" `
      "-schemas=$($AppUser.ToUpper())" `
      "-locations=filesystem:$resolvedMigrations"
} else {
    Write-Host "==> Skipping Flyway (flyway CLI in PATH: $([bool]$flywayCmd), migrations dir '$resolvedMigrations' exists: $migrationsExists)." -ForegroundColor Yellow
}

Write-Host "==> Done! Connect with: sqlplus $AppUser/$AppPassword@//localhost:1521/$ServiceName" -ForegroundColor Green