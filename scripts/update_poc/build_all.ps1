param([Parameter(Mandatory)][string]$Out)
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force $Out | Out-Null

$iscc = (Get-Command iscc -ErrorAction SilentlyContinue).Source
if (-not $iscc) { $iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" }
if (-not (Test-Path $iscc)) {
    choco install innosetup --no-progress -y
    $iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
}
& $iscc /? 2>&1 | Select-Object -First 2
"ISCC: $iscc"

foreach ($version in '1.0.0', '2.0.0') {
    $dist = python scripts/update_poc/build.py $version $Out | Select-Object -Last 1
    if ($LASTEXITCODE) { throw "nuitka build $version failed" }
    $variants = if ($version -eq '1.0.0') { @(@{ n = ''; d = @() }) } else { @(@{ n = '-plain'; d = @() }, @{ n = '-wait'; d = @('/DWaitMutex') }) }
    foreach ($v in $variants) {
        & $iscc "/DAppVer=$version" "/DDistDir=$dist" "/DOutDir=$Out\installers" "/DVariant=$($v.n)" @($v.d) scripts/update_poc/installer.iss
        if ($LASTEXITCODE) { throw "iscc $version$($v.n) failed" }
    }
}
Get-ChildItem "$Out\installers" | Select-Object Name, Length
