param([Parameter(Mandatory)][string]$File, [Parameter(Mandatory)][string]$Target, [Parameter(Mandatory)][bool]$Shell, [Parameter(Mandatory)][string]$Result)
# Runs in its own process: ShellExecuteEx blocks inside Start() while a security prompt is showing.
$psi = New-Object System.Diagnostics.ProcessStartInfo $File
$psi.Arguments = "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR=`"$Target`""
$psi.UseShellExecute = $Shell
$proc = [System.Diagnostics.Process]::Start($psi)
$proc.WaitForExit()
Set-Content $Result $proc.ExitCode
