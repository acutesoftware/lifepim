param(
    [Parameter(Mandatory)]
    [ValidateSet("Check", "Start", "Stop", "Firewall")]
    [string]$Action,
    [string]$ProdDir = "C:\apps\LifePIM_Prod"
)

$ErrorActionPreference = "Stop"
$caddy = "C:\apps\caddy\caddy_windows_amd64.exe"
$config = Join-Path $ProdDir "scripts\prod\pocket.Caddyfile"
$rootCert = Join-Path $env:APPDATA "Caddy\pki\authorities\local\root.crt"
$lanIp = "192.168.1.99"
$ruleName = "LifePIM-Pocket-HTTPS"
$ownedProcess = Get-CimInstance Win32_Process -Filter "Name = 'caddy_windows_amd64.exe'" |
    Where-Object {
        $_.ExecutablePath -eq $caddy -and
        $_.CommandLine -match ('\s--config\s+"' + [regex]::Escape($config) + '"(?:\s|$)')
    }

if ($Action -eq "Stop") {
    $ownedProcess | ForEach-Object { Stop-Process -Id $_.ProcessId }
    exit 0
}

if (-not (Test-Path -LiteralPath $caddy -PathType Leaf)) {
    throw "Caddy executable not found at $caddy."
}

if ($Action -eq "Firewall") {
    $principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw "Run the Firewall action from an administrator PowerShell."
    }
    if (-not (Get-NetFirewallRule -Name $ruleName -ErrorAction SilentlyContinue)) {
        New-NetFirewallRule -Name $ruleName -DisplayName "LifePIM Pocket HTTPS (private LAN)" `
            -Direction Inbound -Action Allow -Profile Private -Protocol TCP -LocalPort 443 `
            -LocalAddress $lanIp -RemoteAddress "192.168.1.0/24" -Program $caddy | Out-Null
    }
    exit 0
}

if ($Action -eq "Check") {
    if (-not $env:LIFEPIM_SECRET_KEY) {
        throw "Set LIFEPIM_SECRET_KEY before deploying."
    }
    if (-not (Get-NetIPAddress -IPAddress $lanIp -ErrorAction SilentlyContinue)) {
        throw "This desktop must have the Pocket LAN address $lanIp."
    }
    if (-not (Test-Path -LiteralPath $rootCert -PathType Leaf)) {
        throw "Existing Pocket CA not found at $rootCert. Use the Windows account that owns it."
    }
    $ownedIds = @($ownedProcess | ForEach-Object { $_.ProcessId })
    $conflict = Get-NetTCPConnection -State Listen -LocalPort 443 -ErrorAction SilentlyContinue |
        Where-Object { $_.LocalAddress -in @($lanIp, "0.0.0.0", "::") -and $_.OwningProcess -notin $ownedIds }
    if ($conflict) {
        throw "Another process is using HTTPS port 443 on $lanIp."
    }
    & $caddy validate --config (Join-Path $PSScriptRoot "pocket.Caddyfile") --adapter caddyfile
    exit $LASTEXITCODE
}

$logDir = Join-Path $ProdDir "logs"
$process = Start-Process -FilePath $caddy -ArgumentList "run --config `"$config`" --adapter caddyfile" `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logDir "pocket_caddy_stdout.log") `
    -RedirectStandardError (Join-Path $logDir "pocket_caddy.log")
try {
    $python = Join-Path $ProdDir ".venv\Scripts\python.exe"
    & $python (Join-Path $PSScriptRoot "check_pocket_https.py") "https://$lanIp" $rootCert
    if ($LASTEXITCODE -ne 0) {
        throw "Pocket HTTPS verification failed. See $logDir\pocket_caddy.log."
    }
} catch {
    if (-not $process.HasExited) { Stop-Process -InputObject $process }
    throw
}
if (-not (Get-NetFirewallRule -Name $ruleName -ErrorAction SilentlyContinue)) {
    Write-Warning "The Pocket firewall rule is missing. Run scripts\prod\pocket_https.ps1 Firewall in administrator PowerShell for phone access."
}
