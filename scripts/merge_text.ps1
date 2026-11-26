<#
.SYNOPSIS
    Merge one volume's text into one plain-text file, tags stripped (pipeline\merge_text.py).

.DESCRIPTION
    Writes the XHTML pages in reading (spine) order to
    lovecraft-selected-letters-<N>\merged_text.txt (or -Out). -Markers starts each file with a
    "===== OEBPS/Text/SectionNNNN.xhtml =====" line. Without a volume argument, the script asks
    for one.

.EXAMPLE
    .\scripts\merge_text.ps1 1
.EXAMPLE
    .\scripts\merge_text.ps1 1 -Markers
#>
param(
    [Parameter(Position = 0)]
    [string]$Volume,
    [string]$Out,
    [switch]$Markers
)

. "$PSScriptRoot\_common.ps1"

trap {
    Write-Host "ERROR: $_" -ForegroundColor Red
    Wait-Key
    exit 1
}

Write-Title 'Merge book text (plain text)' 'Writes the text of a volume''s pages, in reading order, into one plain-text file with all HTML tags removed.'

$v = Get-Volume $Volume 'merge'
Assert-Exists $v.Src
if (-not $Out) { $Out = Join-Path $v.Dir 'merged_text.txt' }
Write-Info 'Source' $v.Src
Write-Info 'Output' $Out
Write-Info 'Markers' $(if ($Markers) { 'yes, a ===== file ===== line before each page' } else { 'no (use -Markers to add file names)' })

$toolArgs = @($v.Src, $Out)
if ($Markers) { $toolArgs += '--markers' }

Invoke-PipelineTool 'merge_text.py' $toolArgs
Write-Host "Done: $Out"
Wait-Key
