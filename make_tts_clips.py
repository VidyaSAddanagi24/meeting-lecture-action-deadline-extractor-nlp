"""make_tts_clips.py: makes test audio from the reference texts using the voices built into Windows.
No internet, no account, no extra packages.

For every data/asr_eval/clipN.txt it creates data/asr_eval/clipN.wav, rotating through the
installed Windows voices (for example David and Zira) so the clips are not all the same voice.

Usage (Windows only):
  python make_tts_clips.py                 # makes any missing .wav files
  python make_tts_clips.py --rate 1        # slightly faster speech (range -5 to 5, default 0)
  python make_tts_clips.py --force         # remake files that already exist

IMPORTANT: synthetic speech is much cleaner than real people, so word error rates will be lower
than on real recordings. Say so in your report, and record some clips yourself as well."""
import argparse
import os
import subprocess
import sys
import tempfile

PS_SCRIPT = r'''
param([string]$Folder, [int]$Rate, [string]$Force)
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voices = @($s.GetInstalledVoices() | Where-Object { $_.Enabled } | ForEach-Object { $_.VoiceInfo.Name })
if ($voices.Count -eq 0) { Write-Output "No Windows voices are installed."; exit 1 }
$s.Rate = $Rate
$i = 0
Get-ChildItem -Path $Folder -Filter "clip*.txt" | Sort-Object Name | ForEach-Object {
    $wav = [System.IO.Path]::ChangeExtension($_.FullName, ".wav")
    $wavName = [System.IO.Path]::GetFileName($wav)
    if ((Test-Path $wav) -and ($Force -ne "1")) { Write-Output "Skipped $wavName (already exists)"; return }
    $voice = $voices[$i % $voices.Count]
    $i++
    $s.SelectVoice($voice)
    $text = Get-Content -Raw -Encoding UTF8 $_.FullName
    $s.SetOutputToWaveFile($wav)
    $s.Speak($text)
    $s.SetOutputToNull()
    Write-Output "Made $wavName with voice $voice"
}
$s.Dispose()
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=os.path.join("data", "asr_eval"))
    ap.add_argument("--rate", type=int, default=0, help="speech speed from -5 (slow) to 5 (fast)")
    ap.add_argument("--force", action="store_true", help="remake existing .wav files")
    args = ap.parse_args()

    if os.name != "nt":
        sys.exit("This script uses the voices built into Windows, so it only runs on Windows.\n"
                 "On another system, record the clips yourself or use a text-to-speech website.")
    folder = os.path.abspath(args.dir)
    if not os.path.isdir(folder) or not any(f.lower().startswith("clip") and f.lower().endswith(".txt")
                                            for f in os.listdir(folder)):
        sys.exit(f"No clipN.txt files found in {folder}.\n"
                 "Put clip1.txt to clip8.txt there first (from asr_eval_scripts.zip).")

    with tempfile.NamedTemporaryFile("w", suffix=".ps1", delete=False, encoding="utf-8-sig") as f:
        f.write(PS_SCRIPT)
        ps_path = f.name
    try:
        cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps_path,
               "-Folder", folder, "-Rate", str(max(-5, min(5, args.rate))),
               "-Force", "1" if args.force else "0"]
        result = subprocess.run(cmd, capture_output=True, text=True)
    finally:
        os.remove(ps_path)

    print(result.stdout.strip())
    if result.returncode != 0:
        print(result.stderr.strip())
        sys.exit("Audio creation failed. Copy the lines above and send them for help.")
    print("\nDone. Next: python benchmark_asr.py")


if __name__ == "__main__":
    main()