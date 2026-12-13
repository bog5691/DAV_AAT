param([string]$Docx, [string]$Pdf)
# Prints "page<TAB>heading" for every Heading 1 paragraph, and exports a PDF.
$word = New-Object -ComObject Word.Application
$word.Visible = $false
try {
    $doc = $word.Documents.Open($Docx, $false, $true)
    $doc.Repaginate()
    foreach ($p in $doc.Paragraphs) {
        if ($p.OutlineLevel -eq 1) {
            $t = $p.Range.Text.Trim()
            if ($t.Length -gt 0) { "{0}`t{1}" -f $p.Range.Information(3), $t }
        }
    }
    "TOTAL`t{0}" -f $doc.ComputeStatistics(2)
    if ($Pdf) { $doc.ExportAsFixedFormat($Pdf, 17) }
    $doc.Close($false)
} finally { $word.Quit() }
