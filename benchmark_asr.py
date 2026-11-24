"""
MeetLens - Automatic Speech Recognition (ASR) Benchmarking CLI.
Evaluates faster-whisper models on CPU with audio/video clips and reference transcripts.
"""

import argparse
import csv
import math
import os
from pathlib import Path
import re
import string
import sys
import time

try:
    import jiwer
except ImportError:
    print("Error: 'jiwer' package is required. Install it via: pip install jiwer", file=sys.stderr)
    sys.exit(1)

SUPPORTED_MEDIA_EXTENSIONS = {
    ".wav", ".mp3", ".m4a", ".ogg", ".flac", ".aac",
    ".mp4", ".mkv", ".mov", ".webm"
}


def normalize_text(text: str) -> str:
    """
    Normalizes transcript text:
    - Lowercase
    - Replace curly/typographic quotes with standard straight apostrophe
    - Strip punctuation except apostrophes
    - Collapse whitespace and strip
    """
    if not text:
        return ""
    text = text.lower()
    text = text.replace("’", "'").replace("‘", "'").replace("`", "'")
    punct_to_strip = "".join(ch for ch in string.punctuation if ch != "'")
    text = text.translate(str.maketrans("", "", punct_to_strip))
    text = re.sub(r"\s+", " ", text).strip()
    return text


def find_eval_clips(eval_dir: Path):
    """
    Scans eval_dir for media clips and their matching .txt reference files.
    Returns:
        valid_pairs: list of (media_path, txt_path)
        skipped: list of media_paths without .txt
    """
    if not eval_dir.exists() or not eval_dir.is_dir():
        return [], []

    valid_pairs = []
    skipped = []

    for file_path in sorted(eval_dir.iterdir()):
        if file_path.suffix.lower() in SUPPORTED_MEDIA_EXTENSIONS:
            ref_txt = file_path.with_suffix(".txt")
            if ref_txt.exists() and ref_txt.is_file():
                valid_pairs.append((file_path, ref_txt))
            else:
                skipped.append(file_path)

    return valid_pairs, skipped


def main():
    parser = argparse.ArgumentParser(description="Benchmark faster-whisper models on evaluation audio clips.")
    parser.add_argument("--dir", default="data/asr_eval", help="Path to evaluation clips directory (default: data/asr_eval)")
    parser.add_argument("--models", nargs="+", default=["tiny", "base", "small"], help="Model sizes to benchmark (default: tiny base small)")
    parser.add_argument("--beam", type=int, default=5, help="Beam size for decoding (default: 5)")
    parser.add_argument("--no-vad", action="store_true", help="Disable VAD filtering (default: VAD enabled)")
    args = parser.parse_args()

    eval_dir = Path(args.dir)
    valid_pairs, skipped = find_eval_clips(eval_dir)

    for skip in skipped:
        print(f"[SKIP] Media clip '{skip.name}' has no matching reference transcript '{skip.stem}.txt'.")

    if not valid_pairs:
        print(f"\nNo evaluation clip pairs found in '{eval_dir}'.")
        print("To run ASR benchmarking:")
        print(f"  1. Place audio/video files (e.g. sample1.wav, sample2.mp3) into '{eval_dir}'")
        print("  2. Place ground-truth reference transcripts with the same base name (e.g. sample1.txt, sample2.txt) in the same directory.")
        print("  3. Run: python benchmark_asr.py\n")
        sys.exit(0)

    try:
        from faster_whisper import WhisperModel
    except ImportError:
        print("Error: 'faster-whisper' package is required. Install it via: pip install faster-whisper", file=sys.stderr)
        sys.exit(1)

    reports_dir = Path("reports")
    reports_dir.mkdir(parents=True, exist_ok=True)

    summary_rows = []
    clip_rows = []

    print(f"\nFound {len(valid_pairs)} clip pair(s) in '{eval_dir}'. Benchmarking models: {', '.join(args.models)}...\n")

    for model_name in args.models:
        print(f"--> Loading model: {model_name} (cpu, int8)...", end="", flush=True)
        t_load_start = time.perf_counter()
        try:
            model = WhisperModel(model_name, device="cpu", compute_type="int8")
            load_seconds = time.perf_counter() - t_load_start
            print(f" loaded in {load_seconds:.2f}s")
        except Exception as e:
            print(f"\nFailed to load model '{model_name}': {e}", file=sys.stderr)
            continue

        model_ref_words = 0
        model_subs = 0
        model_dels = 0
        model_ins = 0
        model_hits = 0
        model_audio_seconds = 0.0
        model_proc_seconds = 0.0
        all_logprobs = []
        model_norm_refs = []
        model_norm_hyps = []

        for clip_path, ref_path in valid_pairs:
            raw_ref = ref_path.read_text(encoding="utf-8", errors="replace")
            norm_ref = normalize_text(raw_ref)
            ref_words = len(norm_ref.split())

            t_proc_start = time.perf_counter()
            try:
                segments, info = model.transcribe(
                    str(clip_path),
                    language="en",
                    beam_size=args.beam,
                    vad_filter=not args.no_vad
                )
                seg_list = list(segments)
            except Exception as e:
                print(f"    Error transcribing {clip_path.name}: {e}", file=sys.stderr)
                continue

            proc_seconds = time.perf_counter() - t_proc_start
            audio_seconds = info.duration if (info and info.duration) else 0.0

            hyp_text = " ".join(s.text for s in seg_list)
            norm_hyp = normalize_text(hyp_text)

            seg_logprobs = [s.avg_logprob for s in seg_list if s.avg_logprob is not None]
            all_logprobs.extend(seg_logprobs)
            clip_mean_conf = math.exp(sum(seg_logprobs) / len(seg_logprobs)) if seg_logprobs else 0.0

            word_metrics = jiwer.process_words(norm_ref, norm_hyp)
            subs = word_metrics.substitutions
            dels = word_metrics.deletions
            ins = word_metrics.insertions
            hits = word_metrics.hits
            clip_wer = word_metrics.wer
            clip_cer = jiwer.cer(norm_ref, norm_hyp)
            rtf = (proc_seconds / audio_seconds) if audio_seconds > 0 else 0.0

            model_ref_words += ref_words
            model_subs += subs
            model_dels += dels
            model_ins += ins
            model_hits += hits
            model_audio_seconds += audio_seconds
            model_proc_seconds += proc_seconds
            model_norm_refs.append(norm_ref)
            model_norm_hyps.append(norm_hyp)

            clip_rows.append({
                "model": model_name,
                "clip": clip_path.name,
                "ref_words": ref_words,
                "wer": round(clip_wer, 4),
                "cer": round(clip_cer, 4),
                "substitutions": subs,
                "deletions": dels,
                "insertions": ins,
                "audio_seconds": round(audio_seconds, 2),
                "proc_seconds": round(proc_seconds, 2),
                "rtf": round(rtf, 3),
                "confidence": round(clip_mean_conf, 4)
            })

        total_errors = model_subs + model_dels + model_ins
        model_wer = (total_errors / model_ref_words) if model_ref_words > 0 else 0.0
        model_cer = jiwer.cer(model_norm_refs, model_norm_hyps) if model_norm_refs else 0.0
        model_rtf = (model_proc_seconds / model_audio_seconds) if model_audio_seconds > 0 else 0.0
        model_conf = math.exp(sum(all_logprobs) / len(all_logprobs)) if all_logprobs else 0.0

        if model_ref_words < 300:
            print(f"  [WARN] Total reference words ({model_ref_words}) < 300 for model '{model_name}'. WER is statistically unreliable.")

        summary_rows.append({
            "model": model_name,
            "wer": round(model_wer, 4),
            "cer": round(model_cer, 4),
            "substitutions": model_subs,
            "deletions": model_dels,
            "insertions": model_ins,
            "ref_words": model_ref_words,
            "audio_seconds": round(model_audio_seconds, 2),
            "proc_seconds": round(model_proc_seconds, 2),
            "rtf": round(model_rtf, 3),
            "confidence": round(model_conf, 4),
            "load_seconds": round(load_seconds, 2)
        })

    # Save CSV reports
    summary_csv = reports_dir / "asr_summary.csv"
    with open(summary_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "model", "wer", "cer", "substitutions", "deletions", "insertions",
            "ref_words", "audio_seconds", "proc_seconds", "rtf", "confidence", "load_seconds"
        ])
        writer.writeheader()
        writer.writerows(summary_rows)

    clip_csv = reports_dir / "asr_per_clip.csv"
    with open(clip_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "model", "clip", "ref_words", "wer", "cer", "substitutions",
            "deletions", "insertions", "audio_seconds", "proc_seconds", "rtf", "confidence"
        ])
        writer.writeheader()
        writer.writerows(clip_rows)

    # Print summary table
    print("\n" + "=" * 90)
    print("ASR BENCHMARK SUMMARY")
    print("=" * 90)
    headers = ["Model", "WER", "CER", "Subs", "Dels", "Ins", "Ref Words", "Audio (s)", "Proc (s)", "RTF", "Conf", "Load (s)"]
    row_fmt = "{:<8} {:<7} {:<7} {:<6} {:<6} {:<6} {:<10} {:<10} {:<10} {:<6} {:<7} {:<8}"
    print(row_fmt.format(*headers))
    print("-" * 90)
    for r in summary_rows:
        print(row_fmt.format(
            r["model"], f"{r['wer']:.4f}", f"{r['cer']:.4f}",
            r["substitutions"], r["deletions"], r["insertions"],
            r["ref_words"], f"{r['audio_seconds']:.1f}", f"{r['proc_seconds']:.1f}",
            f"{r['rtf']:.3f}", f"{r['confidence']:.3f}", f"{r['load_seconds']:.2f}"
        ))
    print("-" * 90)

    # Recommendation rule: lowest WER among models with RTF < 1.0
    qualifying = [m for m in summary_rows if m["rtf"] < 1.0]
    if qualifying:
        best_model = min(qualifying, key=lambda x: x["wer"])
        print(f"Recommended model: {best_model['model']} (WER: {best_model['wer']:.4f}, RTF: {best_model['rtf']:.3f})")
    else:
        print("Recommended model: None (no evaluated model achieved real-time factor RTF < 1.0).")

    print(f"\nDetailed reports saved to:\n  - {summary_csv}\n  - {clip_csv}\n")


if __name__ == "__main__":
    main()
