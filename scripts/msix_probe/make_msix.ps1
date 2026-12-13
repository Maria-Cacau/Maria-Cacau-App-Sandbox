# Packages a Nuitka .dist folder as MSIX, signs it with a throwaway self-signed cert.
param(
    [Parameter(Mandatory)][string]$Dist,
    [Parameter(Mandatory)][string]$Exe,
    [Parameter(Mandatory)][string]$Name,
    [Parameter(Mandatory)][string]$Out
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

$Dist = (Resolve-Path $Dist).Path
New-Item -ItemType Directory -Force -Path "$Dist\Assets" | Out-Null
foreach ($size in 44, 50, 150) {
    $bmp = New-Object System.Drawing.Bitmap $size, $size
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.Clear([System.Drawing.Color]::FromArgb(255, 120, 60, 30))
    $g.Dispose()
    $bmp.Save("$Dist\Assets\logo$size.png", [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
}

$manifest = @"
<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
         xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
         xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
         IgnorableNamespaces="uap rescap">
  <Identity Name="$Name" Publisher="CN=MariaCacauTest" Version="5.1.0.0" ProcessorArchitecture="x64" />
  <Properties>
    <DisplayName>$Name</DisplayName>
    <PublisherDisplayName>MariaCacauTest</PublisherDisplayName>
    <Logo>Assets\logo50.png</Logo>
  </Properties>
  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.17763.0" MaxVersionTested="10.0.26100.0" />
  </Dependencies>
  <Resources><Resource Language="en-us" /></Resources>
  <Applications>
    <Application Id="App" Executable="$Exe" EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements DisplayName="$Name" Description="$Name" BackgroundColor="transparent"
                          Square150x150Logo="Assets\logo150.png" Square44x44Logo="Assets\logo44.png" />
    </Application>
  </Applications>
  <Capabilities><rescap:Capability Name="runFullTrust" /></Capabilities>
</Package>
"@
Set-Content -Path "$Dist\AppxManifest.xml" -Value $manifest -Encoding UTF8

$sdk = Get-ChildItem "C:\Program Files (x86)\Windows Kits\10\bin\10.*\x64\makeappx.exe" |
    Sort-Object { [version]($_.FullName -replace '.*\\bin\\(10[^\\]*)\\x64.*', '$1') } | Select-Object -Last 1
$bin = $sdk.DirectoryName
Write-Host "Windows SDK tools: $bin"

New-Item -ItemType Directory -Force -Path $Out | Out-Null
$msix = Join-Path $Out "$Name.msix"
& "$bin\makeappx.exe" pack /d $Dist /p $msix /o
if ($LASTEXITCODE) { throw "makeappx failed ($LASTEXITCODE)" }

$cert = New-SelfSignedCertificate -Type Custom -Subject 'CN=MariaCacauTest' -KeyUsage DigitalSignature `
    -FriendlyName 'MariaCacauTest' -CertStoreLocation 'Cert:\CurrentUser\My' `
    -TextExtension @('2.5.29.37={text}1.3.6.1.5.5.7.3.3', '2.5.29.19={text}')
$pfx = Join-Path $Out 'test.pfx'
$cer = Join-Path $Out 'test.cer'
$pwd = ConvertTo-SecureString -String 'probe' -Force -AsPlainText
Export-PfxCertificate -Cert $cert -FilePath $pfx -Password $pwd | Out-Null
Export-Certificate -Cert $cert -FilePath $cer | Out-Null
Import-Certificate -FilePath $cer -CertStoreLocation 'Cert:\LocalMachine\TrustedPeople' | Out-Null

& "$bin\signtool.exe" sign /fd SHA256 /f $pfx /p probe $msix
if ($LASTEXITCODE) { throw "signtool failed ($LASTEXITCODE)" }
Write-Host "MSIX ready: $msix"
