"""Run once while online. Saves the speech model into the project so MeetLens works offline."""
import os

from huggingface_hub import snapshot_download

TARGET = os.path.join("models", "faster-whisper-small")

if os.path.isdir(TARGET) and os.listdir(TARGET):
    print(f"Already downloaded: {TARGET}")
else:
    print("Downloading the Whisper small model (about 500 MB)...")
    snapshot_download("Systran/faster-whisper-small", local_dir=TARGET)
    print(f"Saved to {TARGET}")

try:
    import spacy
    spacy.load("en_core_web_sm")
    print("spaCy English model: OK")
except Exception:
    print("spaCy model missing. Run: python -m spacy download en_core_web_sm")

print("Done. You can now turn off the internet and run: python app.py")