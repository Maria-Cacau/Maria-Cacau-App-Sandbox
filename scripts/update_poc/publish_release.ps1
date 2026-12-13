param([Parameter(Mandatory)][string]$Installers, [Parameter(Mandatory)][string]$Tag)
$ErrorActionPreference = 'Stop'
# The asset is served by GitHub exactly as a real release would be: github.com/<repo>/releases/download/<tag>/<file>.
gh release create $Tag --prerelease --title "update-poc $Tag" --notes "Throwaway asset for the auto-update POC." "$Installers\McUpdatePoc-Setup-2.0.0-wait.exe" "$Installers\McUpdatePoc-Setup-2.0.0-plain.exe"
if ($LASTEXITCODE) { throw 'gh release create failed' }

"url=https://github.com/$env:GITHUB_REPOSITORY/releases/download/$Tag/McUpdatePoc-Setup-2.0.0-wait.exe" | Out-File $env:GITHUB_OUTPUT -Append -Encoding utf8
