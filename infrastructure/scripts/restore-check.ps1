# Only the tmpfs-backed Compose test service is used here.
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Resolve-Path (Join-Path $PSScriptRoot '../..'))
function Invoke-TestDatabase {
    $output = & docker compose --profile test exec -T test-db @args
    if ($LASTEXITCODE -ne 0) { throw "Test service command failed: $($args[0])" }
    return $output
}
function Get-Fingerprint([string]$Database) {
    # Compare complete rows, including binary documents, without logging their contents.
    $tables = 'manuscripts','versions','documents','reviews','editor_decisions','releases','audit'
    $queries = foreach ($table in $tables) {
        "SELECT '$table', count(*), md5(string_agg(md5(row_to_json(t)::text), ',' ORDER BY md5(row_to_json(t)::text))) FROM $table t"
    }
    $rows = Invoke-TestDatabase psql -X -U postgres -d $Database -At -v ON_ERROR_STOP=1 -c ($queries -join ' UNION ALL ')
    if ($rows.Count -ne $tables.Count -or ($rows -match '\|0\|')) {
        throw 'Incomplete rehearsal. Run backend/tests/rehearsal.py first.'
    }
    return $rows
}
$source = 'peerlens_test'
$target = 'recovery_' + [Guid]::NewGuid().ToString('N')
$dump = "/tmp/$target.dump"
$expected = Get-Fingerprint $source
Invoke-TestDatabase pg_dump -U postgres -Fc -f $dump $source
Invoke-TestDatabase createdb -U postgres -T template0 $target
$timer = [Diagnostics.Stopwatch]::StartNew()
Invoke-TestDatabase pg_restore --exit-on-error -U postgres -d $target $dump
$timer.Stop()
$actual = Get-Fingerprint $target
if (Compare-Object $expected $actual) { throw 'Restored rows differ from the source.' }
foreach ($row in $actual) {
    $name,$total,$hash = $row.Split('|')
    Write-Output "$name $total verified"
}
Write-Output "Recovered in $($timer.ElapsedMilliseconds) ms. The database is temporary."
