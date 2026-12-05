$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

$psql = 'C:\Program Files\PostgreSQL\18\bin\psql.exe'
if (-not (Test-Path -LiteralPath $psql)) {
  throw 'psql.exe not found at C:\Program Files\PostgreSQL\18\bin\psql.exe'
}
if (-not (Get-Command Set-Clipboard -ErrorAction SilentlyContinue)) {
  throw 'Set-Clipboard is unavailable; no database changes were made.'
}
if (-not (Get-Command Get-Clipboard -ErrorAction SilentlyContinue)) {
  throw 'Get-Clipboard is unavailable; no database changes were made.'
}
foreach ($file in @('hardening_edu.sql', 'verify_edu_app.sql')) {
  if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot $file))) {
    throw "Required file not found: $file"
  }
}

$projectRef = 'lrhbrforklqzpanhyxdi'
$poolerHost = 'aws-0-eu-central-1.pooler.supabase.com'
$port = '5432'
$database = 'postgres'
$adminUser = 'postgres.' + $projectRef
$serviceUser = 'edu_app.' + $projectRef

$pgVars = @('PGHOST', 'PGPORT', 'PGDATABASE', 'PGUSER', 'PGSSLMODE', 'PGPASSWORD')
$oldPg = @{}
foreach ($name in $pgVars) {
  $oldPg[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}
$oldEduAppPassword = [Environment]::GetEnvironmentVariable('EDU_APP_PASSWORD', 'Process')
$adminPassword = $null
$rng = $null
$randomBytes = $null
$servicePassword = $null
$databaseUrl = $null

try {
  $env:PGHOST = $poolerHost
  $env:PGPORT = $port
  $env:PGDATABASE = $database
  $env:PGUSER = $adminUser
  $env:PGSSLMODE = 'require'

  Write-Host 'Copy the Supabase database-owner password to the clipboard now; do not paste it into this prompt.'
  [void](Read-Host 'Press Enter when the password is in the clipboard')
  $adminPassword = Get-Clipboard -Raw
  if ($null -ne $adminPassword) {
    $adminPassword = $adminPassword.TrimEnd([char[]]@([char]13, [char]10))
  }
  if ([string]::IsNullOrWhiteSpace($adminPassword)) { throw 'Clipboard is empty. Copy the database password and rerun the script.' }
  $env:PGPASSWORD = $adminPassword

  $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  $randomBytes = [byte[]]::new(32)
  $rng.GetBytes($randomBytes)
  $servicePassword = [Convert]::ToBase64String($randomBytes).TrimEnd([char[]]@([char]'=')) -replace '\+', '-' -replace '/', '_'
  $env:EDU_APP_PASSWORD = $servicePassword

  & $psql -v ON_ERROR_STOP=1 -f .\hardening_edu.sql
  if ($LASTEXITCODE -ne 0) { throw "Role setup failed with psql exit code $LASTEXITCODE." }

  $env:PGUSER = $serviceUser
  $env:PGPASSWORD = $servicePassword
  & $psql -v ON_ERROR_STOP=1 -f .\verify_edu_app.sql
  if ($LASTEXITCODE -ne 0) { throw "Role verification failed with psql exit code $LASTEXITCODE." }

  $databaseUrl = 'postgresql://{0}:{1}@{2}:{3}/{4}?sslmode=require' -f $serviceUser, $servicePassword, $poolerHost, $port, $database
  Set-Clipboard -Value $databaseUrl
  Write-Host 'Block 2 role and permission checks passed. DATABASE_URL was copied to the clipboard; paste it into Render secrets. The URL and password were not printed.'
} finally {
  $adminPassword = $null
  if ($null -ne $rng) { $rng.Dispose() }
  if ($null -ne $randomBytes) { [Array]::Clear($randomBytes, 0, $randomBytes.Length) }
  foreach ($name in $pgVars) {
    [Environment]::SetEnvironmentVariable($name, $oldPg[$name], 'Process')
  }
  [Environment]::SetEnvironmentVariable('EDU_APP_PASSWORD', $oldEduAppPassword, 'Process')
  $servicePassword = $null
  $databaseUrl = $null
}
