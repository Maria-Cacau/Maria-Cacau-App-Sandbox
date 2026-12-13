param(
    [Parameter(Mandatory)][string]$Installers,
    [Parameter(Mandatory)][string]$ReleaseUrl,
    [Parameter(Mandatory)][string]$Report
)
$ErrorActionPreference = 'Continue'
New-Item -ItemType Directory -Force $Report | Out-Null
$pub = 'C:\Users\Public\mcpoc'
New-Item -ItemType Directory -Force $pub | Out-Null
$appDir = "$env:LOCALAPPDATA\Programs\McUpdatePoc"
$exe = "$appDir\McUpdatePoc.exe"
$uninstallKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{6F0B2C54-7A6E-4C0B-9D53-2D1E5E0A9C11}_is1'
$summary = [ordered]@{}

function Note($key, $value) {
    $summary[$key] = $value
    "== $key`n$($value | ConvertTo-Json -Depth 6)"
    $summary | ConvertTo-Json -Depth 8 | Set-Content "$Report\summary.json"
}
function Get-InstalledVersion { if (Test-Path $exe) { (Get-Item $exe).VersionInfo.ProductVersion } }
function Get-Running { @(Get-Process McUpdatePoc -ErrorAction SilentlyContinue | ForEach-Object { [ordered]@{ pid = $_.Id; path = $_.Path; started = $_.StartTime.ToString('HH:mm:ss.fff') } }) }
function Get-Events { if (Test-Path "$pub\events.jsonl") { @(Get-Content "$pub\events.jsonl" | ConvertFrom-Json) } else { @() } }

function Reset-State($tag) {
    Get-Process McUpdatePoc -ErrorAction SilentlyContinue | Stop-Process -Force
    Start-Sleep 1
    Remove-Item "$pub\events.jsonl" -ErrorAction SilentlyContinue
    $p = Start-Process "$Installers\McUpdatePoc-Setup-1.0.0.exe" -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', "/LOG=$pub\setup-v1-$tag.log" -PassThru
    $p.WaitForExit()   # not -Wait: that would also wait for the app the installer relaunches
    Start-Sleep 3
    Get-Process McUpdatePoc -ErrorAction SilentlyContinue | Stop-Process -Force   # the relaunched v1 would hold the mutex
    Copy-Item "$pub\setup-v1-$tag.log" $Report -ErrorAction SilentlyContinue
    "install v1 ($tag): exit $($p.ExitCode), version $(Get-InstalledVersion)"
}

function Run-Update($name, $source, $delayMs) {
    Reset-State $name
    $start = Get-Date
    Start-Process $exe -ArgumentList '--update-from', $source, '--exit-delay-ms', $delayMs, '--tag', $name
    $deadline = (Get-Date).AddSeconds(150)
    do {
        Start-Sleep 1
        $v2Started = Get-Events | Where-Object { $_.event -eq 'started' -and $_.version -eq '2.0.0' }
    } until ($v2Started -or (Get-Date) -gt $deadline)
    Start-Sleep 10   # settle: the relaunched app must still be alive after Setup is gone
    $events = Get-Events
    $events | ForEach-Object { $_ | ConvertTo-Json -Compress } | Set-Content "$Report\events-$name.jsonl"
    Copy-Item "$pub\setup-$name.log" $Report -ErrorAction SilentlyContinue
    $running = Get-Running
    Note "update_$name" ([ordered]@{
        source = if ($source -like 'https://*') { 'github release asset (downloaded by the app)' } else { $source }
        exit_delay_ms = $delayMs
        seconds_total = [math]::Round(((Get-Date) - $start).TotalSeconds, 1)
        installed_version_after = Get-InstalledVersion
        registry_DisplayVersion = (Get-ItemProperty "HKCU:\$uninstallKey" -ErrorAction SilentlyContinue).DisplayVersion
        running_after = $running
        running_from_install_dir = [bool]($running | Where-Object { $_.path -eq $exe })
        v2_started_event = $v2Started | Select-Object -First 1
        launch_event = $events | Where-Object { $_.event -in 'launch_setup', 'launch_failed', 'download' }
        setup_processes_left = @(Get-Process | Where-Object { $_.Name -like 'McUpdatePoc-Setup*' } | ForEach-Object Name)
    })
}

# Environment and install footprint
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
Note 'environment' ([ordered]@{
    user = $identity.Name
    is_admin_role = ([Security.Principal.WindowsPrincipal]$identity).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    os = (Get-CimInstance Win32_OperatingSystem).Caption
    integrity = (whoami /groups | Select-String 'Mandatory Label' | ForEach-Object { $_.ToString().Trim() })
})
Reset-State 'first'
Note 'install_footprint' ([ordered]@{
    installed_in_localappdata = Test-Path $exe
    version_resource = Get-InstalledVersion
    hkcu_uninstall_key = Test-Path "HKCU:\$uninstallKey"
    hklm_uninstall_key = (Test-Path "HKLM:\$uninstallKey") -or (Test-Path "HKLM:\SOFTWARE\WOW6432Node\$uninstallKey")
    program_files_dir = Test-Path "$env:ProgramFiles\McUpdatePoc"
})

# Point 2: HTTPS from the compiled build
Remove-Item "$pub\events.jsonl" -ErrorAction SilentlyContinue
(Start-Process $exe -ArgumentList '--net-test', $ReleaseUrl -PassThru).WaitForExit()
$net = Get-Events
$net | ForEach-Object { $_ | ConvertTo-Json -Compress } | Set-Content "$Report\events-net-test.jsonl"
Note 'net_test' @($net | Where-Object { $_.event -like 'net_test*' })
Note 'asset_sha256_expected' (Get-FileHash "$Installers\McUpdatePoc-Setup-2.0.0-wait.exe").Hash.ToLower()

# Point 1: three variants of the update flow
Run-Update 'A-plain-local' "$Installers\McUpdatePoc-Setup-2.0.0-plain.exe" 4000
Run-Update 'B-wait-local' "$Installers\McUpdatePoc-Setup-2.0.0-wait.exe" 4000
Run-Update 'C-wait-download' $ReleaseUrl 0

# Point 3: the file the app downloaded itself in C
$downloaded = (Get-Events | Where-Object { $_.event -eq 'download' } | Select-Object -First 1).dest
if (-not $downloaded) { $downloaded = Join-Path $env:TEMP 'McUpdatePoc-Setup-C-wait-download.exe' }
Get-Process McUpdatePoc -ErrorAction SilentlyContinue | Stop-Process -Force
& "$PSScriptRoot\motw_test.ps1" -Installer $downloaded -Report $Report
