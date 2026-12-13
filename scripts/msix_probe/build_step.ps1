param([Parameter(Mandatory)][string]$Target)
$ErrorActionPreference = 'Stop'
$root = if ($Target -eq 'app') { 'src-app' } else { '.' }
python scripts/msix_probe/build.py $Target $root
if ($LASTEXITCODE) { throw 'nuitka build failed' }
