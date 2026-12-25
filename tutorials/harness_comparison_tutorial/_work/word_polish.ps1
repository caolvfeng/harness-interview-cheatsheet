$ErrorActionPreference = 'Stop'
$root = 'D:\日常办公\harness-tutorial\harness_comparison_tutorial'
$docx = Join-Path $root 'Agent_Harness_对照教程_七样本横向对照.docx'
$pdf  = Join-Path $root '_work\_check.pdf'

$w = New-Object -ComObject Word.Application
$w.Visible = $false
$w.DisplayAlerts = 0
$doc = $w.Documents.Open($docx, $false, $false)
try {
    if ($doc.TablesOfContents.Count -gt 0) { $doc.TablesOfContents.Item(1).Update() }
    $doc.Repaginate()
    $pages = $doc.ComputeStatistics(2)
    $chars = $doc.ComputeStatistics(3)
    $doc.Save()
    $doc.ExportAsFixedFormat($pdf, 17)
    Write-Output "pages=$pages chars=$chars"
} finally {
    try { $doc.Close(0) } catch {}
    try { $w.Quit(0) } catch {}
}