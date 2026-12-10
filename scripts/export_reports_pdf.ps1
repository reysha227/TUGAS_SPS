$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$folder = Join-Path $root "reports\final"
$word = $null
$document = $null

try {
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $word.AutomationSecurity = 3
    $files = Get-ChildItem -LiteralPath $folder -Filter "*.docx" -File | Sort-Object Name
    if ($files.Count -ne 8) {
        throw "Expected 8 DOCX reports in $folder; found $($files.Count)."
    }

    foreach ($file in $files) {
        $pdfPath = [System.IO.Path]::ChangeExtension($file.FullName, ".pdf")
        $document = $word.Documents.Open($file.FullName, $false, $true, $false)
        $document.ExportAsFixedFormat($pdfPath, 17)
        $document.Close(0)
        $document = $null
        Write-Output "Exported $([System.IO.Path]::GetFileName($pdfPath))"
    }
}
finally {
    if ($document) {
        $document.Close(0)
        [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($document)
    }
    if ($word) {
        $word.Quit()
        [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($word)
    }
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}
