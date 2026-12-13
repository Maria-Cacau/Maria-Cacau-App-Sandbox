param([Parameter(Mandatory)][string]$Target)
$ErrorActionPreference = 'Stop'
python -m pip install --upgrade pip
if ($Target -eq 'probe') {
    python -m pip install nuitka zstandard PyQt6 keyring requests tzdata
} else {
    python -m pip install -e "src-app[build]"
    if ($LASTEXITCODE) { throw 'pip install failed' }
}
if ($LASTEXITCODE) { throw 'pip install failed' }
