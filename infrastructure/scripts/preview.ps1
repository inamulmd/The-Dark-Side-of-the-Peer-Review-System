[CmdletBinding()]
param([ValidateSet('Deploy','Start','Status','Stop')][string]$Action='Status')
$ErrorActionPreference='Stop'
$base=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
Set-Location -LiteralPath $base
$dir=Join-Path $base '.local'
[void][IO.Directory]::CreateDirectory($dir)
$env:PEERLENS_TEST='0'
$env:NEXT_TELEMETRY_DISABLED='1'
function Invoke-Checked([string]$Program,[string[]]$Arguments){
    & $Program @Arguments
    if($LASTEXITCODE -ne 0){throw "$Program exited with $LASTEXITCODE"}
}
function Test-PreviewReady {
    try {
        $local=Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/health' -TimeoutSec 5
        if($local.status -ne 'ready'){return $false}
        $api=Invoke-RestMethod 'http://127.0.0.1:3000/api/v1/health' -TimeoutSec 5
        $web=Invoke-WebRequest -UseBasicParsing 'http://127.0.0.1:3000/login' -TimeoutSec 5
        return ($api.status -eq 'ready' -and $web.StatusCode -eq 200 -and $web.Content.Contains('PeerLens'))
    }catch{return $false}
}
function Stop-PreviewServer([string]$Name){
    $record=Join-Path $dir "preview-$Name.json"
    if(!(Test-Path -LiteralPath $record)){return}
    $saved=Get-Content $record -Raw|ConvertFrom-Json
    $p=Get-Process -Id $saved.id -ErrorAction SilentlyContinue
    if(!$p){return}
    if($p.StartTime.ToUniversalTime().Ticks.ToString() -ne $saved.started -or $p.Path -ne $saved.path){throw "Process changed. Refusing to stop $Name."}
    if($Name -eq 'api'){
        $children=Get-CimInstance Win32_Process -Filter "ParentProcessId=$($p.Id)"
        foreach($child in $children){
            if($child.CommandLine -like '*-m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log*'){
                Stop-Process -Id $child.ProcessId -ErrorAction SilentlyContinue
            }
        }
    }
    if(!$p.HasExited){Stop-Process -InputObject $p -ErrorAction Stop}
}
function Start-PreviewServer([string]$Name,[string]$Folder,[string]$Command,[string[]]$Arguments){
    $p=Start-Process -FilePath $Command -ArgumentList $Arguments -WorkingDirectory (Join-Path $base $Folder) -WindowStyle Hidden -PassThru -RedirectStandardOutput "$dir\preview-$Name.log" -RedirectStandardError "$dir\preview-$Name-error.log"
    @{id=$p.Id;started=$p.StartTime.ToUniversalTime().Ticks.ToString();path=$p.Path}|ConvertTo-Json|Set-Content "$dir\preview-$Name.json"
}
if($Action -eq 'Stop'){
    Stop-PreviewServer 'web'
    Stop-PreviewServer 'api'
    return
}
if($Action -eq 'Status'){
    if(!(Test-PreviewReady)){throw 'Preview unavailable. Check Docker, migrations and local logs.'}
    Write-Output 'PeerLens ready at http://127.0.0.1:3000'
    return
}
if(Get-NetTCPConnection -LocalPort 3000,8000 -State Listen -ErrorAction SilentlyContinue){
    throw 'Ports 3000 and 8000 must be free. Stop the existing preview first.'
}
if(!(Test-Path .env)){& "$PSScriptRoot\setup.ps1"}
Invoke-Checked docker @('compose','up','-d','--wait','db','inbox')
if($Action -eq 'Deploy'){
    Invoke-Checked uv @('sync','--directory','backend','--locked')
    Invoke-Checked uv @('run','--directory','backend','--locked','python','-m','app.ai.embeddings')
    Invoke-Checked docker @('compose','--profile','build','build','parser')
    Invoke-Checked npm.cmd @('--prefix','frontend','ci')
    Invoke-Checked npm.cmd @('--prefix','frontend','run','build')
    Invoke-Checked uv @('run','--directory','backend','--locked','alembic','upgrade','head')
}
if(!(Test-Path frontend/.next/BUILD_ID)){throw 'Missing production build. Run Deploy first.'}
Invoke-Checked docker @('image','inspect','peerlens-parser:phase4','--format','{{.Id}}')
try{
    Start-PreviewServer 'api' 'backend' "$base\backend\.venv\Scripts\python.exe" @('-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000','--no-access-log')
    Start-PreviewServer 'web' 'frontend' (Get-Command node.exe).Source @('node_modules/next/dist/bin/next','start','--hostname','127.0.0.1','--port','3000')
    for($i=0;$i -lt 40;$i++){
        Start-Sleep -Seconds 1
        if(Test-PreviewReady){Write-Output 'PeerLens ready at http://127.0.0.1:3000';return}
    }
    throw 'Startup timed out. Check .local/preview-*.log.'
}catch{
    Stop-PreviewServer 'web'
    Stop-PreviewServer 'api'
    throw
}
