param($Deck,$Out)
$ppt = New-Object -ComObject PowerPoint.Application
$had = $ppt.Presentations.Count
$p = $ppt.Presentations.Open($Deck, -1, 0, 0)
New-Item -ItemType Directory -Force $Out | Out-Null
foreach ($s in $p.Slides) { $s.Export((Join-Path $Out ("s{0:00}.png" -f $s.SlideIndex)), "PNG", 1600, 900)
  foreach ($h in $s.Shapes) { if ($h.HasTextFrame -and $h.TextFrame.HasText) { $r=$h.TextFrame.TextRange
     if ($h.Type -ne 14 -or $true) { if ($r.BoundHeight -gt $h.Height + 3 -or ($h.Top + $r.BoundHeight) -gt 540) { "OVERFLOW s$($s.SlideIndex) $($h.Name) text=$([int]$r.BoundHeight) box=$([int]$h.Height) :: $($r.Text.Substring(0,[Math]::Min(40,$r.Text.Length)))" } } }
     if ($h.HasTable) { "table s$($s.SlideIndex) bottom=$([Math]::Round(($h.Top+$h.Height)/72,2)) in" } } }
$p.Close(); if ($had -eq 0 -and $ppt.Presentations.Count -eq 0) { $ppt.Quit() }
