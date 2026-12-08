"""download_diarization.py: run ONCE while online to save the speaker model into
models/pyannote-community-1, so speaker identification then works offline.

Before running:
  1. Make a free Hugging Face account.
  2. Open https://huggingface.co/pyannote/speaker-diarization-community-1 and accept the conditions.
  3. Create a READ token at https://huggingface.co/settings/tokens.
  4. In PowerShell, in this terminal only (do not put the token in any file):
         $env:HF_TOKEN = "paste_your_token_here"
  5. pip install -r requirements-diarization.txt
Then:  python download_diarization.py"""
import os
import sys

REPO = "pyannote/speaker-diarization-community-1"
TARGET = os.path.join("models", "pyannote-community-1")


def main():
    if os.path.isdir(TARGET) and os.listdir(TARGET):
        print(f"Already downloaded: {TARGET}")
        return
    token = os.environ.get("HF_TOKEN")
    if not token:
        sys.exit("HF_TOKEN is not set. See the steps at the top of this file.")
    try:
        from huggingface_hub import snapshot_download
        print("Downloading the speaker model...")
        snapshot_download(REPO, local_dir=TARGET, token=token)
    except Exception as e:  # noqa: BLE001
        sys.exit(f"Download failed: {e}\nCheck that you accepted the conditions on the model page "
                 "and that the token is a valid read token.")
    print(f"Saved to {TARGET}. Speaker identification can now run offline.")


if __name__ == "__main__":
    main()