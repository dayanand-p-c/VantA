# Run from PowerShell on Windows x64. Installs only into this checkout.
$ErrorActionPreference = 'Stop'
$localDir = Join-Path $PSScriptRoot '..\.local'
$archive = Join-Path $localDir 'postgresql.zip'
$url = 'https://get.enterprisedb.com/postgresql/postgresql-17.12-4-windows-x64-binaries.zip'
$sha256 = 'a8cc32b7b87f849fe02f53a07a08f5f3fea1941bd607d347f1454e0502806a08'

if (Test-Path -LiteralPath (Join-Path $localDir 'pgsql')) {
    throw 'An existing .local\pgsql installation was found. Refusing to overwrite it.'
}
New-Item -ItemType Directory -Force -Path $localDir | Out-Null
if (!(Test-Path -LiteralPath $archive) -or (Get-Item -LiteralPath $archive).Length -lt 386261230) {
    curl.exe --fail --location --retry 3 --continue-at - --output $archive $url
    if ($LASTEXITCODE -ne 0) { throw 'Download incomplete. Run the script again to resume.' }
}
if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $sha256) {
    throw 'Unexpected archive checksum. Inspect .local\postgresql.zip before trying again.'
}
tar.exe -xf $archive -C $localDir pgsql/bin pgsql/lib pgsql/share
if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL extraction failed.' }
& (Join-Path $localDir 'pgsql\bin\postgres.exe') --version
