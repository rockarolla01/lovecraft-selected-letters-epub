<#
.SYNOPSIS
    Build the EPUB for one volume of Lovecraft, Selected Letters.

.DESCRIPTION
    Deletes lovecraft-selected-letters-<N>\lovecraft_selected_letters_<N>.epub and rebuilds it
    from that volume's src\ folder, in epub_files.txt order (via pipeline\build_epub.py).
    Without an argument, the script asks for the volume number.

.EXAMPLE
    .\scripts\build.ps1 1
.EXAMPLE
    .\scripts\build.ps1
#>
param(
    [Parameter(Position = 0)]
    [string]$Volume
)

. "$PSScriptRoot\_common.ps1"

# Unexpected errors (e.g. the old epub is locked because it is open in Sigil) also wait for a key.
trap {
    Write-Host "ERROR: $_" -ForegroundColor Red
    Wait-Key
    exit 1
}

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
