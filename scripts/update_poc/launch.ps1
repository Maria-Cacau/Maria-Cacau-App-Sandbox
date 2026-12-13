param([Parameter(Mandatory)][string]$File, [Parameter(Mandatory)][string]$Target, [Parameter(Mandatory)][string]$Shell, [Parameter(Mandatory)][string]$Result)
# Runs in its own process: ShellExecuteEx blocks inside Start() while a security prompt is showing.
try {
    $psi = New-Object System.Diagnostics.ProcessStartInfo $File
    $psi.Arguments = '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR="' + $Target + '"'
    $psi.UseShellExecute = ($Shell -eq 'true')
    $proc = [System.Diagnostics.Process]::Start($psi)
    $proc.WaitForExit()
    Set-Content $Result "$($proc.ExitCode)"
} catch {
    Set-Content $Result "error: $($_.Exception.Message)"
}
