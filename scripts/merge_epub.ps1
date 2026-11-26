<#
.SYNOPSIS
    Merge one volume's EPUB source into one text file, markup kept (pipeline\merge_epub.py).

.DESCRIPTION
    Joins every text file of src\ in epub_files.txt order into
    lovecraft-selected-letters-<N>\merged_output.txt (or -Out). Without a volume argument, the
    script asks for one.

.EXAMPLE
    .\scripts\merge_epub.ps1 1
#>
param(
    [Parameter(Position = 0)]
    [string]$Volume,
    [string]$Out
)

. "$PSScriptRoot\_common.ps1"

trap {
    Write-Host "ERROR: $_" -ForegroundColor Red
    Wait-Key
    exit 1
}

Write-Title 'Merge EPUB source (with markup)' 'Joins all text files of a volume''s src\ folder (XHTML, OPF, NCX, CSS) into one file, in epub_files.txt order, markup kept.'

$v = Get-Volume $Volume 'merge'
Assert-Exists $v.Src, $v.Order
if (-not $Out) { $Out = Join-Path $v.Dir 'merged_output.txt' }
Write-Info 'Source' $v.Src
Write-Info 'Order' $v.Order
Write-Info 'Output' $Out

Invoke-PipelineTool 'merge_epub.py' @($v.Src, $Out, '--order', $v.Order)
Write-Host "Done: $Out"
Wait-Key
