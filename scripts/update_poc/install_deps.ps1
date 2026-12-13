$ErrorActionPreference = 'Stop'
python -m pip install --upgrade pip
python -m pip install nuitka zstandard PyQt6 requests
if ($LASTEXITCODE) { throw 'pip install failed' }
