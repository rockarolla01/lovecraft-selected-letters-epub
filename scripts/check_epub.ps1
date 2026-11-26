<#
.SYNOPSIS
    Run the structure check (pipeline\check_epub.py) on one volume's src\ folder.

.DESCRIPTION
    -FirstLetter is the number of the volume's first letter. When omitted it is taken from the
    known volumes (Vol. 1 starts at 1, Vol. 2 at 179); for other volumes check_epub.py's default
    (1) is used, so pass it explicitly. Without a volume argument, the script asks for one.

.EXAMPLE
    .\scripts\check_epub.ps1 1
.EXAMPLE
    .\scripts\check_epub.ps1 3 -FirstLetter 400
#>
param(
    [Parameter(Position = 0)]
    [string]$Volume,
    [int]$FirstLetter
)

. "$PSScriptRoot\_common.ps1"

trap {
    Write-Host "ERROR: $_" -ForegroundColor Red
    Wait-Key
    exit 1
}

$KnownFirstLetter = @{ 1 = 1; 2 = 179 }

Write-Title 'Check EPUB structure' 'Checks a volume''s src\ folder for structure (manifest, links, nav/ncx, letter numbering, page anchors) and text hygiene (odd characters, unbalanced quotes, spacing). Reads only; changes nothing.'

$v = Get-Volume $Volume 'check'
Assert-Exists $v.Src

$toolArgs = @($v.Src)
if (-not $PSBoundParameters.ContainsKey('FirstLetter') -and $KnownFirstLetter.ContainsKey($v.N)) {
    $FirstLetter = $KnownFirstLetter[$v.N]
}
if ($FirstLetter) { $toolArgs += @('--first-letter', "$FirstLetter") }
Write-Info 'Source' $v.Src
Write-Info 'Letters' $(if ($FirstLetter) { "numbered from $FirstLetter" } else { 'numbered from 1 (default; pass -FirstLetter)' })

Invoke-PipelineTool 'check_epub.py' $toolArgs
Write-Host 'Check finished.'
Wait-Key
