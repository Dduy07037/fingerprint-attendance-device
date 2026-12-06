# User-invoked real ELAN launcher. Never approves UAC or changes Windows settings.
param([Alias('data-dir')][string]$DataDir,[switch]$CheckOnly)
$ErrorActionPreference='Stop'
$elanRoot=Split-Path -Parent $PSScriptRoot
$elanPython=Join-Path $elanRoot '.venv\Scripts\pythonw.exe'
$elanMain=Join-Path $elanRoot 'final_project\main.py'
if (!(Test-Path -LiteralPath $elanPython) -or !(Test-Path -LiteralPath $elanMain)) {
    throw 'Missing project environment. Read INSTALLATION_GUIDE.md.'
}
if ([string]::IsNullOrWhiteSpace($DataDir)) {
    $DataDir=Join-Path $elanRoot 'final_project\data\private'
}
$DataDir=[IO.Path]::GetFullPath($DataDir)
if ($DataDir.Contains('"')) { throw 'The data directory contains an invalid quote.' }
# Windows argument quoting: duplicate trailing backslashes before the closing quote.
$quotedData='"'+($DataDir -replace '(\\+)$','$1$1')+'"'
$elanArguments='"'+$elanMain+'" --data-dir '+$quotedData
$identity=[Security.Principal.WindowsIdentity]::GetCurrent()
try {
    $principal=New-Object Security.Principal.WindowsPrincipal($identity)
    $alreadyElevated=$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
} finally { $identity.Dispose() }
if ($CheckOnly) {
    [pscustomobject]@{
        Python=$elanPython;Main=$elanMain;DataDir=$DataDir;Arguments=$elanArguments
        IsElevated=$alreadyElevated;WillRequestUAC=(!$alreadyElevated)
        Action='Real ELAN only; user-approved Windows UAC when required'
        ChangesSystemSettings=$false
    } | ConvertTo-Json
    exit 0
}
try {
    $launch=@{FilePath=$elanPython;ArgumentList=$elanArguments;WorkingDirectory=$elanRoot;WindowStyle='Normal';ErrorAction='Stop'}
    if (!$alreadyElevated) { $launch.Verb='RunAs' }
    Start-Process @launch
} catch {
    if ($_.Exception.NativeErrorCode -eq 1223 -or $_.Exception.InnerException.NativeErrorCode -eq 1223) {
        Write-Host 'Launch cancelled in Windows UAC. No application data was changed.'
        exit 0
    }
    Write-Host ('The ELAN application was not opened: '+$_.Exception.Message)
    exit 1
}
