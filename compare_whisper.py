
import os
import time
from faster_whisper import WhisperModel

AUDIO = r"uploads\3d24a541_ES2002a.Mix-Headset.wav"

MODELS = {
    "Base": r"models\faster-whisper-base",
    "Small": r"models\faster-whisper-small"
}

for name, model_path in MODELS.items():
    print(f"\nTesting Whisper {name}...")

    if not os.path.isdir(model_path):
        print(f"Model not found: {model_path}")
        continue

    start = time.time()

    model = WhisperModel(
        model_path,
        device="cpu",
        compute_type="int8",
        cpu_threads=8,
        num_workers=1
    )

    segments, info = model.transcribe(
        AUDIO,
        language="en",
        beam_size=3,
        vad_filter=True
    )

    segments = list(segments)
    elapsed = time.time() - start

    transcript = " ".join(s.text.strip() for s in segments)

    output = f"transcript_{name.lower()}.txt"

    with open(output, "w", encoding="utf-8") as f:
        f.write(transcript)

    print(f"Audio duration: {info.duration:.1f} seconds")
    print(f"Processing time: {elapsed:.1f} seconds")
    print(f"Transcript saved: {output}")

print("\nComparison completed!")
