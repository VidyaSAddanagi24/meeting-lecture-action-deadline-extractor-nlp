
import sys
from diarize import diarize, rename

if len(sys.argv) < 2:
    print("Usage: python test_diarization.py <audio_file>")
    sys.exit(1)

audio_path = sys.argv[1]

try:
    print("\nMeetLens: Starting speaker identification...\n")

    turns = diarize(audio_path)

    if not turns:
        print("No speakers detected.")
        sys.exit(0)

    formatted = [
        {
            "speaker": speaker,
            "start": start,
            "end": end
        }
        for start, end, speaker in turns
    ]

    results = rename(formatted)

    print("\n========== SPEAKER DIARIZATION ==========\n")

    for turn in results:
        print(
            f'{turn["speaker"]} | '
            f'{turn["start"]:.2f}s - '
            f'{turn["end"]:.2f}s'
        )

    print("\nTotal speaker turns:", len(results))
    print("Unique speakers:", len(set(t["speaker"] for t in results)))

except Exception as e:
    print("\nDIARIZATION FAILED:", str(e))
