# Keeps only the newest build of each kind of install file listed below; the build scripts run it after a successful build.
#   -WhatIf      preview what would be removed
#   -JustBuilt   a file just built: everything of its version is always kept, even when that is an older one
# Only versioned names directly inside the listed folders count. Published GitHub releases are not touched.
[CmdletBinding(SupportsShouldProcess)]
param([string]$JustBuilt)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$kinds = @(
    @{ Folder = 'dist'; Pattern = '^QuickResize-(?<v>\d+(?:\.\d+){2,3})-Setup\.exe$' }
    @{ Folder = 'dist'; Pattern = '^QuickResize-(?<v>\d+(?:\.\d+){2,3})-portable\.zip$' }
)
$justBuiltVersion = if ($JustBuilt -and (Split-Path -Leaf $JustBuilt) -match '^QuickResize-(?<v>\d+(?:\.\d+){2,3})-') { [version]$Matches['v'] }
foreach ($kind in $kinds) {
    $folder = Get-Item -LiteralPath (Join-Path $root $kind.Folder) -Force -ErrorAction SilentlyContinue
    if (!$folder) { continue }
    if ($folder.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Expected a real folder, not a link: $($folder.FullName)" }
    $builds = @(foreach ($item in Get-ChildItem -LiteralPath $folder.FullName -Force) {
        if ($item.PSIsContainer -ne [bool]$kind.Directory -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { continue }
        $match = [regex]::Match($item.Name, $kind.Pattern)
        if ($match.Success) { [pscustomobject]@{ Item = $item; Version = [version]$match.Groups['v'].Value } }
    })
    foreach ($old in $builds | Sort-Object Version -Descending | Select-Object -Skip 1) {
        if ($old.Version -eq $justBuiltVersion) { continue }
        if (!$PSCmdlet.ShouldProcess($old.Item.FullName, 'Remove old build')) { continue }
        # A file in use must not fail the build; the next run removes it.
        try {
            Remove-Item -LiteralPath $old.Item.FullName -Recurse -Force -ErrorAction Stop
            Write-Host "Removed old build $($old.Item.Name)"
        }
        catch { Write-Warning "Could not remove $($old.Item.FullName): $($_.Exception.Message)" }
    }
}
