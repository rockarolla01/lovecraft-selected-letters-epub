<#
.SYNOPSIS
    Build the EPUB for one volume of Lovecraft, Selected Letters.

.DESCRIPTION
    Without -Edition: a development build. Deletes
    lovecraft-selected-letters-<N>\lovecraft_selected_letters_<N>.epub and rebuilds it from that
    volume's src\ folder, in epub_files.txt order (via pipeline\build_epub.py). This is the file to
    open in Sigil and unpack back into src\.

    With -Edition: a release build (docs\editions.md), stamped with the version and date from the
    volume's release.toml. All the .epub files go to the volume folder,
    lovecraft-selected-letters-<N>\, next to the development build:
      Default       lovecraft_selected_letters_<N>_v<version>.epub, from src\
      NoCorrection  lovecraft_selected_letters_<N>_v<version>_NoCorrection.epub, from
                    build\NoCorrection\ (an intermediate source folder, not an output), which
                    pipeline\make_edition.py derives from src\ first
      All           both
    Only the default edition is published (GitHub Releases); NoCorrection is built on demand.
    Never unpack a release build into src\: its stamps would end up in git.

    Without a volume number, the script asks for one.

.EXAMPLE
    .\scripts\build.ps1 1
.EXAMPLE
    .\scripts\build.ps1 1 -Edition Default
#>
param(
    [Parameter(Position = 0)]
    [string]$Volume,
    [ValidateSet('Default', 'NoCorrection', 'All')]
    [string]$Edition
)

. "$PSScriptRoot\_common.ps1"

# Unexpected errors (e.g. the old epub is locked because it is open in Sigil) also wait for a key.
trap {
    Write-Host "ERROR: $_" -ForegroundColor Red
    Wait-Key
    exit 1
}

if (-not $Edition) {
    Write-Title 'Build EPUB' 'Zips a volume''s src\ folder into its .epub, in epub_files.txt order, replacing the old .epub.'

    $v = Get-Volume $Volume 'build'
    Assert-Exists $v.Src, $v.Order
    Write-Info 'Source' $v.Src
    Write-Info 'Order' $v.Order
    Write-Info 'Output' $v.Epub

    if (Test-Path $v.Epub) {
        Write-Step 'Removing the old .epub ...'
        Remove-Item -LiteralPath $v.Epub -Force
        Write-Host "Removed $($v.Epub)"
    }

    Invoke-PipelineTool 'build_epub.py' @($v.Src, $v.Epub, '--order', $v.Order)
    Write-Host ("Done: {0} ({1:N0} KB)" -f $v.Epub, ((Get-Item $v.Epub).Length / 1KB))
    Wait-Key
    exit 0
}

Write-Title 'Build release EPUB' "Builds the $Edition edition(s), stamped with the version and date from release.toml, into the volume folder."

$v = Get-Volume $Volume 'build'
Assert-Exists $v.Src, $v.Order, $v.Release
Write-Info 'Edition' $Edition
Write-Info 'Release' $v.Release
Write-Info 'Output' $v.Dir

$out = $v.Dir + '\'    # next to the development build
if ($Edition -in 'Default', 'All') {
    Invoke-PipelineTool 'build_epub.py' @($v.Src, $out, '--order', $v.Order, '--release', $v.Release)
}
if ($Edition -in 'NoCorrection', 'All') {
    $ed = Join-Path $v.Build 'NoCorrection'
    Invoke-PipelineTool 'make_edition.py' @($v.Dir, '--out', $ed)
    Invoke-PipelineTool 'build_epub.py' @((Join-Path $ed 'src'), $out, '--order', (Join-Path $ed 'epub_files.txt'), '--release', $v.Release)
}
Write-Host ''
Write-Host "Done. Check with epubcheck (or the /epub-check-build skill)."
Wait-Key
