[CmdletBinding()]
param(
    [string]$QuantowerBin = 'C:\Quantower\TradingPlatform\bin',
    [string]$IndicatorOut = 'C:\Quantower\Settings\Scripts\Indicators\OFL_OrderFlowSuite',
    [switch]$SkipInstall
)

$ErrorActionPreference = 'Stop'
$project = Join-Path $PSScriptRoot 'OFL_OrderFlowSuite.csproj'
$source = Join-Path $PSScriptRoot 'OFL_OrderFlowSuite.cs'
$businessLayer = Join-Path $QuantowerBin 'TradingPlatform.BusinessLayer.dll'

if (-not (Test-Path $project)) { throw "Project not found: $project" }
if (-not (Test-Path $source)) { throw "Source not found: $source" }
if (-not (Test-Path $businessLayer)) { throw "Quantower API not found: $businessLayer. Pass -QuantowerBin with the correct path." }

$sdk = (& dotnet --list-sdks) -join "`n"
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($sdk)) { throw '.NET SDK was not found. Install the .NET 10 SDK first.' }
if ($sdk -notmatch '(^|\n)10\.') { throw '.NET 10 SDK is required because the Quantower BusinessLayer reference targets .NET 10.' }

New-Item -ItemType Directory -Force -Path $IndicatorOut | Out-Null
Write-Host 'Building OFL Order Flow Suite...'
dotnet build $project -c Release -p:QuantowerBin="$QuantowerBin" -p:IndicatorOut="$IndicatorOut" --nologo
if ($LASTEXITCODE -ne 0) { throw 'Build failed. See compiler output above.' }

if (-not $SkipInstall) {
    $dll = Join-Path $IndicatorOut 'OFL_OrderFlowSuite.dll'
    if (-not (Test-Path $dll)) { throw "Build output was not found: $dll" }
    Write-Host "Installed: $dll"
    Write-Host 'Restart Quantower or reload custom indicators to load the new indicator.'
}