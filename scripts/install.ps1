<#
.SYNOPSIS
  Install (or remove) the drf-secure skills for Claude Code and other Agent Skills clients.
.DESCRIPTION
  Copies skills\drf-security, skills\drf-pentest and skills\drf-clean-architecture into a skills folder.
  Default: user scope  (~\.claude\skills)  - available in every project.
  -Scope project       (.\.claude\skills)  - committed with one repository.
  -Target <dir>        any other skills directory (e.g. ~\.agents\skills).
.EXAMPLE
  .\scripts\install.ps1                      # user scope
  .\scripts\install.ps1 -Scope project -Force
  .\scripts\install.ps1 -Uninstall
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [ValidateSet('user', 'project')][string]$Scope = 'user',
    [string]$Target,
    [switch]$Force,
    [switch]$Uninstall
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$source = Join-Path $repo 'skills'
if (-not (Test-Path $source)) { throw "skills folder not found next to this script: $source" }

if (-not $Target) {
    $Target = if ($Scope -eq 'user') { Join-Path $HOME '.claude\skills' } else { Join-Path (Get-Location) '.claude\skills' }
}
$names = Get-ChildItem $source -Directory | Select-Object -ExpandProperty Name
$agentsSource = Join-Path $repo 'agents'
$agentsTarget = Join-Path (Split-Path -Parent $Target) 'agents'     # sibling of the skills folder

if ($Uninstall) {
    foreach ($n in $names) {
        $dest = Join-Path $Target $n
        if (Test-Path $dest) { if ($PSCmdlet.ShouldProcess($dest, 'Remove')) { Remove-Item $dest -Recurse -Force; Write-Host "removed $dest" } }
    }
    if (Test-Path $agentsSource) {
        foreach ($f in Get-ChildItem $agentsSource -Filter *.md) {
            $dest = Join-Path $agentsTarget $f.Name
            if (Test-Path $dest) { if ($PSCmdlet.ShouldProcess($dest, 'Remove')) { Remove-Item $dest -Force; Write-Host "removed $dest" } }
        }
    }
    return
}

New-Item -ItemType Directory -Force -Path $Target | Out-Null
foreach ($n in $names) {
    $dest = Join-Path $Target $n
    if ((Test-Path $dest) -and -not $Force) { Write-Warning "$dest exists: skipped (use -Force to overwrite)"; continue }
    if ($PSCmdlet.ShouldProcess($dest, 'Install')) {
        if (Test-Path $dest) { Remove-Item $dest -Recurse -Force }
        Copy-Item (Join-Path $source $n) $dest -Recurse
        Get-ChildItem $dest -Recurse -Directory -Filter '__pycache__' | Remove-Item -Recurse -Force
        Write-Host "installed $n -> $dest"
    }
}

if (Test-Path $agentsSource) {
    New-Item -ItemType Directory -Force -Path $agentsTarget | Out-Null
    foreach ($f in Get-ChildItem $agentsSource -Filter *.md) {
        $dest = Join-Path $agentsTarget $f.Name
        if ((Test-Path $dest) -and -not $Force) { Write-Warning "$dest exists: skipped (use -Force to overwrite)"; continue }
        if ($PSCmdlet.ShouldProcess($dest, 'Install agent')) { Copy-Item $f.FullName $dest -Force; Write-Host "installed agent $($f.BaseName) -> $dest" }
    }
}

$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) { Write-Warning 'Python 3.9+ not found on PATH: the bundled scripts (audit.py, probe.py) need it.' }
Write-Host "`nDone. Restart your agent session, then ask: 'run a drf-security audit on <backend folder>'."
