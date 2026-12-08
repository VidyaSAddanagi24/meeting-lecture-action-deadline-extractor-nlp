"""diarize.py: speaker identification (who spoke when) with pyannote.audio, plus helpers that
attach speakers to the speech-to-text segments.

pyannote is OPTIONAL. The app works without it; this module is only loaded when the user ticks
"Identify speakers". Setup: see requirements-diarization.txt and download_diarization.py.

Pure helpers (assign_speakers, merge_turns, rename) do not need pyannote."""
import os

PIPELINE_ID = "pyannote/speaker-diarization-community-1"
LOCAL_PIPELINE = os.path.join("models", "pyannote-community-1")
_pipe = {"p": None}


# ---------- pyannote ----------
def _load_pipeline():
    if _pipe["p"] is not None:
        return _pipe["p"]
    try:
        from pyannote.audio import Pipeline
    except ImportError:
        raise RuntimeError("pyannote.audio is not installed. Run: pip install -r requirements-diarization.txt")
    if os.path.isdir(LOCAL_PIPELINE):                       # offline copy made by download_diarization.py
        _pipe["p"] = Pipeline.from_pretrained(LOCAL_PIPELINE)
        return _pipe["p"]
    token = os.environ.get("HF_TOKEN")
    if not token:
        raise RuntimeError("No Hugging Face token. Set HF_TOKEN, or run download_diarization.py once.")
    try:
        _pipe["p"] = Pipeline.from_pretrained(PIPELINE_ID, token=token)
    except TypeError:                                       # older pyannote versions use another name
        _pipe["p"] = Pipeline.from_pretrained(PIPELINE_ID, use_auth_token=token)
    return _pipe["p"]


def diarize(path, num_speakers=None):
    """Returns [(start_seconds, end_seconds, raw_speaker_label)] sorted by start time."""
    import torch
    from faster_whisper.audio import decode_audio           # decodes with PyAV, so no extra ffmpeg setup

    audio = decode_audio(path, sampling_rate=16000)         # mono float32 numpy array
    waveform = torch.from_numpy(audio).unsqueeze(0)         # shape (1, samples)
    kwargs = {}
    if num_speakers:
        kwargs["num_speakers"] = int(num_speakers)
    out = _load_pipeline()({"waveform": waveform, "sample_rate": 16000}, **kwargs)

    # newer pyannote returns an object with several outputs; the exclusive one has no overlaps
    ann = getattr(out, "exclusive_speaker_diarization", None) or getattr(out, "speaker_diarization", None) or out
    turns = [(float(seg.start), float(seg.end), str(label))
             for seg, _track, label in ann.itertracks(yield_label=True)]
    return sorted(turns)


# ---------- pure helpers ----------
def _overlap(a_start, a_end, b_start, b_end):
    return max(0.0, min(a_end, b_end) - max(a_start, b_start))


def assign_speakers(segments, turns):
    """segments: [{"start","end","text"}], turns: [(start, end, label)].
    Returns copies with "speaker": the speaker with the largest overlap, else the nearest turn."""
    out = []
    for seg in segments:
        best, best_overlap = None, 0.0
        for t_start, t_end, label in turns:
            ov = _overlap(seg["start"], seg["end"], t_start, t_end)
            if ov > best_overlap:
                best, best_overlap = label, ov
        if best is None and turns:
            mid = (seg["start"] + seg["end"]) / 2
            best = min(turns, key=lambda t: min(abs(mid - t[0]), abs(mid - t[1])))[2]
        out.append({**seg, "speaker": best or "UNKNOWN"})
    return out


def merge_turns(segments, max_gap=1.5):
    """Joins consecutive segments from the same speaker into speaking turns."""
    turns = []
    for seg in segments:
        if (turns and turns[-1]["speaker"] == seg["speaker"]
                and seg["start"] - turns[-1]["end"] <= max_gap):
            turns[-1]["end"] = seg["end"]
            turns[-1]["text"] += " " + seg["text"]
        else:
            turns.append({"speaker": seg["speaker"], "start": seg["start"], "end": seg["end"],
                          "text": seg["text"]})
    return turns


def rename(turns, names=None):
    """Replaces raw labels with 'Speaker 1', 'Speaker 2', ... in order of first appearance,
    or with the given names in that order. Adds "idx" (0-based) for colouring."""
    names = [n.strip() for n in (names or []) if n and n.strip()]
    order = []
    for t in turns:
        if t["speaker"] not in order:
            order.append(t["speaker"])
    label = {raw: (names[i] if i < len(names) else f"Speaker {i + 1}") for i, raw in enumerate(order)}
    return [{**t, "speaker": label[t["speaker"]], "idx": order.index(t["speaker"])} for t in turns]