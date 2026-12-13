# Installs the MSIX, launches it through the package, and collects evidence into $Report.
param(
    [Parameter(Mandatory)][string]$Msix,
    [Parameter(Mandatory)][string]$Name,
    [Parameter(Mandatory)][string]$Exe,
    [Parameter(Mandatory)][string]$Report
)
$ErrorActionPreference = 'Continue'
New-Item -ItemType Directory -Force -Path $Report, 'C:\Users\Public\mcprobe' | Out-Null
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$log = Join-Path $Report 'report.txt'
function Say($text) { Write-Host $text; Add-Content -Path $log -Value $text }
function Shot($file) {
    $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
    $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
    [System.Drawing.Graphics]::FromImage($bmp).CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
    $bmp.Save((Join-Path $Report $file), [System.Drawing.Imaging.ImageFormat]::Png)
}

Say "== Install =="
try { Add-AppxPackage -Path $Msix -ErrorAction Stop; Say "Add-AppxPackage OK" }
catch { Say "Add-AppxPackage FAILED: $($_ | Out-String)" }
$pkg = Get-AppxPackage -Name $Name
if (-not $pkg) { Say "Package not installed; collecting event logs only." }
else {
    $pfn = $pkg.PackageFamilyName
    Say "PackageFamilyName: $pfn"
    Say "InstallLocation: $($pkg.InstallLocation)"

    Say "== Launch =="
    Start-Process explorer.exe "shell:AppsFolder\$pfn!App"
    Start-Sleep -Seconds 25
    $proc = Get-Process | Where-Object { $_.Path -and $_.Path -like "$($pkg.InstallLocation)*" }
    if ($proc) { Say "ALIVE after 25s: $(($proc | ForEach-Object { "$($_.Id) $($_.ProcessName) '$($_.MainWindowTitle)'" }) -join '; ')" }
    else { Say "NOT RUNNING after 25s (launch via explorer)" }
    Shot 'screenshot.png'

    if (-not $proc) {
        Say "== Fallback: Invoke-CommandInDesktopPackage =="
        try {
            Invoke-CommandInDesktopPackage -PackageFamilyName $pfn -AppId App -Command "$($pkg.InstallLocation)\$Exe" -PreventBreakaway
        } catch { Say "Invoke-CommandInDesktopPackage failed: $_" }
        Start-Sleep -Seconds 20
        $proc = Get-Process | Where-Object { $_.Path -and $_.Path -like "$($pkg.InstallLocation)*" }
        Say "After fallback: $(if ($proc) { 'ALIVE' } else { 'NOT RUNNING' })"
        Shot 'screenshot-fallback.png'
    }
    Start-Sleep -Seconds 10

    Say "== Where files ended up =="
    $root = "$env:LOCALAPPDATA\Packages\$pfn"
    Say "Package data root exists: $(Test-Path $root)"
    if (Test-Path $root) {
        Get-ChildItem $root -Recurse -File -ErrorAction SilentlyContinue | Select-Object -First 80 |
            ForEach-Object { Say "  $($_.FullName.Replace($root, '<pkgroot>')) ($($_.Length) B)" }
    }
    foreach ($p in "$env:LOCALAPPDATA\MCProbe", "$env:APPDATA\MCProbe", "$env:USERPROFILE\Documents\MCProbe") {
        Say "Seen from OUTSIDE the package, $p exists: $(Test-Path $p)"
    }
    Say "Write next to exe (outside view): $(Test-Path "$($pkg.InstallLocation)\write_test.txt")"

    Say "== Credential Manager seen from OUTSIDE =="
    Say ((cmdkey /list) -join "`n")

    Say "== Probe results (written by the app) =="
    foreach ($f in Get-ChildItem 'C:\Users\Public\mcprobe' -File -ErrorAction SilentlyContinue) {
        Copy-Item $f.FullName $Report
        Say "--- $($f.Name)"; Say (Get-Content $f.FullName -Raw)
    }

    Say "== Processes at end =="
    Say ((Get-Process | Where-Object { $_.Path -like "$($pkg.InstallLocation)*" } | Out-String))
}

Say "== Event logs =="
foreach ($logName in 'Microsoft-Windows-AppXDeploymentServer/Operational', 'Microsoft-Windows-AppXDeployment/Operational') {
    Say "--- $logName (last 30)"
    Say ((Get-WinEvent -LogName $logName -MaxEvents 30 -ErrorAction SilentlyContinue |
        ForEach-Object { "$($_.TimeCreated) [$($_.LevelDisplayName)] $($_.Id) $($_.Message)" }) -join "`n")
}
Say "--- Application (errors/warnings, last 20)"
Say ((Get-WinEvent -FilterHashtable @{ LogName = 'Application'; Level = 1, 2, 3 } -MaxEvents 20 -ErrorAction SilentlyContinue |
    ForEach-Object { "$($_.TimeCreated) [$($_.ProviderName)] $($_.Id) $($_.Message)" }) -join "`n")
