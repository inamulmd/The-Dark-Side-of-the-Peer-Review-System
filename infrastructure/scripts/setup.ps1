$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
$target = Join-Path $root ".env"
if (Test-Path -LiteralPath $target) {
    Write-Host "Existing .env preserved."
    exit 0
}
function New-PeerLensSecret {
    $bytes = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return ([BitConverter]::ToString($bytes)).Replace("-", "").ToLowerInvariant()
}
$template = Get-Content -LiteralPath (Join-Path $root ".env.example") -Raw
$template = $template.Replace("POSTGRES_PASSWORD=", "POSTGRES_PASSWORD=$(New-PeerLensSecret)")
$template = $template.Replace("PEERLENS_PASSWORD=", "PEERLENS_PASSWORD=$(New-PeerLensSecret)")
[System.IO.File]::WriteAllText($target, $template)
Write-Host "Local database credentials generated."
