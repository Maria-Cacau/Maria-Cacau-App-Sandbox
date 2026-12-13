param([Parameter(Mandatory)][string]$Installer, [Parameter(Mandatory)][string]$Report)
$ErrorActionPreference = 'Continue'
$work = Join-Path $env:RUNNER_TEMP 'motw'
New-Item -ItemType Directory -Force $work | Out-Null
$results = [ordered]@{}

function Get-Streams($file) { @(Get-Item $file -Stream * | ForEach-Object { "$($_.Stream) ($($_.Length) bytes)" }) }
function Save-Screenshot($path) {
    Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
    $bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
    [System.Drawing.Graphics]::FromImage($bmp).CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
    $bmp.Save($path)
}
function Try-Run($label, $file, [bool]$shell) {
    $target = Join-Path $work "target-$label"
    $psi = New-Object System.Diagnostics.ProcessStartInfo $file
    $psi.Arguments = "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR=`"$target`""
    $psi.UseShellExecute = $shell
    $proc = [System.Diagnostics.Process]::Start($psi)
    $exited = $proc.WaitForExit(45000)
    $windows = @(Get-Process | Where-Object { $_.MainWindowTitle } | ForEach-Object { "$($_.Name): $($_.MainWindowTitle)" })
    if (-not $exited) { Save-Screenshot "$Report\motw-$label-blocked.png"; $proc.Kill() }
    Start-Sleep 2
    Get-Process McUpdatePoc -ErrorAction SilentlyContinue | Stop-Process -Force   # the relaunched app holds the mutex
    $results[$label] = [ordered]@{
        api = if ($shell) { 'ShellExecuteEx (Explorer-like, Start-Process default)' } else { 'CreateProcess (what an updater subprocess uses)' }
        streams = Get-Streams $file
        exited_within_45s = $exited
        exit_code = if ($exited) { $proc.ExitCode } else { $null }
        installed = Test-Path "$target\McUpdatePoc.exe"
        visible_windows_during_run = $windows
    }
    "== $label`n$($results[$label] | ConvertTo-Json -Depth 4)"
}

$results['app_downloaded_file'] = [ordered]@{ path = $Installer; streams = Get-Streams $Installer; zone_identifier_content = (Get-Content $Installer -Stream Zone.Identifier -ErrorAction SilentlyContinue) }

# Control copies: one stays clean, one gets the Mark of the Web the way a browser would set it
$clean = Join-Path $work 'clean.exe'
Copy-Item $Installer $clean
$marked = Join-Path $work 'marked.exe'
Copy-Item $Installer $marked
Set-Content -Path $marked -Stream Zone.Identifier -Value "[ZoneTransfer]`r`nZoneId=3`r`nHostUrl=https://example.com/"

Try-Run 'app-downloaded-shellexecute' $Installer $true
Try-Run 'marked-shellexecute' $marked $true
Try-Run 'marked-createprocess' $marked $false
Unblock-File $marked
$results['after_unblock_streams'] = Get-Streams $marked
Try-Run 'unblocked-shellexecute' $marked $true

$results | ConvertTo-Json -Depth 6 | Set-Content "$Report\motw.json"
