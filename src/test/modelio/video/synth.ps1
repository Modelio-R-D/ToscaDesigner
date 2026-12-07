# Synthesize each narration line with the local OneCore voice "Microsoft George" (en-GB, male) into lineN.wav.
param([string]$Dir, [int]$Rate = -1)
$cat = New-Object -ComObject SAPI.SpObjectTokenCategory
$cat.SetId("HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices", $false)
$george = $null
foreach ($t in $cat.EnumerateTokens()) { if ($t.GetDescription() -like "*George*") { $george = $t } }
if (-not $george) { throw "Microsoft George not found" }
$lines = Get-Content -Encoding UTF8 (Join-Path $Dir "narration.tsv") | Where-Object { $_.Trim() }
$i = 0
foreach ($line in $lines) {
    $text = ($line -split "`t")[2]
    $voice = New-Object -ComObject SAPI.SpVoice
    $voice.Voice = $george
    $voice.Rate = $Rate
    $stream = New-Object -ComObject SAPI.SpFileStream
    $format = New-Object -ComObject SAPI.SpAudioFormat
    $format.Type = 39          # SAFT48kHz16BitMono
    $stream.Format = $format
    $stream.Open((Join-Path $Dir "line$i.wav"), 3, $false)
    $voice.AudioOutputStream = $stream
    [void]$voice.Speak($text)
    $stream.Close()
    $i++
}
"synthesized $i lines with " + $george.GetDescription()
