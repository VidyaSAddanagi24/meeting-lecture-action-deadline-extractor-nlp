"""benchmark_asr.py: compares faster-whisper model sizes on YOUR recordings.

Folder data/asr_eval/ must contain pairs: clip1.wav (or .mp3, .m4a, ...) and clip1.txt,
where the .txt holds exactly the words that were spoken.

Usage:
  python benchmark_asr.py                       # tiny, base, small
  python benchmark_asr.py --models base small
  python benchmark_asr.py --beam 1 --tag beam1  # try other settings, saved under another name
  python benchmark_asr.py --no-vad --tag novad

Outputs (in reports/): asr_summary.csv, asr_per_clip.csv, asr_summary.md  (with --tag: asr_<tag>_...)"""
import argparse
import csv
import math
import os
import re
import time
from pathlib import Path

AUDIO_EXT = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".mp4", ".webm", ".mkv"}


# ---------- text scoring (no external library) ----------
ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
        "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
ORD_ONES = ["zeroth", "first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth",
            "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth",
            "seventeenth", "eighteenth", "nineteenth"]
ORD_TENS = ["", "", "twentieth", "thirtieth", "fortieth", "fiftieth", "sixtieth", "seventieth",
            "eightieth", "ninetieth"]


def cardinal(n):
    if n < 20:
        return ONES[n]
    return TENS[n // 10] + ("" if n % 10 == 0 else " " + ONES[n % 10])


def ordinal(n):
    if n < 20:
        return ORD_ONES[n]
    if n % 10 == 0:
        return ORD_TENS[n // 10]
    return TENS[n // 10] + " " + ORD_ONES[n % 10]


def normalize(text):
    """Same normalization for reference and hypothesis: lowercase, numbers 0 to 99 spelled out
    (so "15th" matches "fifteenth"), no punctuation, single spaces."""
    text = text.lower()
    text = re.sub(r"\b(\d{1,2})(?:st|nd|rd|th)\b", lambda m: " " + ordinal(int(m.group(1))) + " ", text)
    text = re.sub(r"\b(\d{1,2})\b", lambda m: " " + cardinal(int(m.group(1))) + " ", text)
    text = re.sub(r"[^\w\s']", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def edit_counts(ref, hyp):
    """Levenshtein alignment on token lists. Returns (substitutions, deletions, insertions)."""
    n, m = len(ref), len(hyp)
    d = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        d[i][0] = i
    for j in range(m + 1):
        d[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost = 0 if ref[i - 1] == hyp[j - 1] else 1
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
    i, j, s, dele, ins = n, m, 0, 0, 0
    while i > 0 or j > 0:
        if i > 0 and j > 0 and d[i][j] == d[i - 1][j - 1] + (0 if ref[i - 1] == hyp[j - 1] else 1):
            s += 0 if ref[i - 1] == hyp[j - 1] else 1
            i, j = i - 1, j - 1
        elif i > 0 and d[i][j] == d[i - 1][j] + 1:
            dele += 1
            i -= 1
        else:
            ins += 1
            j -= 1
    return s, dele, ins


def wer_parts(ref, hyp):
    s, d, i = edit_counts(ref.split(), hyp.split())
    n = len(ref.split())
    return s, d, i, n, ((s + d + i) / n if n else 0.0)


def cer(ref, hyp):
    if not ref:
        return 0.0
    s, d, i = edit_counts(list(ref), list(hyp))
    return (s + d + i) / len(ref)


# ---------- clips ----------
def load_clips(folder):
    clips = []
    if not os.path.isdir(folder):
        return clips
    for p in sorted(Path(folder).iterdir()):
        if p.suffix.lower() not in AUDIO_EXT:
            continue
        ref_file = p.with_suffix(".txt")
        if not ref_file.exists():
            print(f"Skipping {p.name}: no matching {ref_file.name}")
            continue
        ref = normalize(ref_file.read_text(encoding="utf-8"))
        if ref:
            clips.append((p, ref))
    return clips


def model_source(name):
    local = os.path.join("models", f"faster-whisper-{name}")
    return local if os.path.isdir(local) else name


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=os.path.join("data", "asr_eval"))
    ap.add_argument("--models", nargs="+", default=["tiny", "base", "small"])
    ap.add_argument("--beam", type=int, default=5)
    ap.add_argument("--no-vad", action="store_true", help="turn off silence filtering")
    ap.add_argument("--tag", default="", help="adds a label to the output file names")
    args = ap.parse_args()

    clips = load_clips(args.dir)
    if not clips:
        raise SystemExit(
            f"No clips found in {args.dir}.\n"
            "Add pairs like clip1.m4a + clip1.txt (the .txt holds the exact words spoken).")

    total_words = sum(len(ref.split()) for _, ref in clips)
    print(f"{len(clips)} clips, {total_words} reference words, beam {args.beam}, "
          f"silence filter {'off' if args.no_vad else 'on'}")
    if total_words < 300:
        print("WARNING: under about 300 reference words, so WER is unreliable. Add more clips.\n")

    from faster_whisper import WhisperModel

    per_clip, summary = [], []
    for name in args.models:
        t0 = time.perf_counter()
        model = WhisperModel(model_source(name), device="cpu", compute_type="int8")
        load_s = time.perf_counter() - t0

        S = D = I = N = 0
        cers, confs = [], []
        proc_total = audio_total = 0.0

        for path, ref in clips:
            t0 = time.perf_counter()
            segs, info = model.transcribe(str(path), language="en", beam_size=args.beam,
                                          vad_filter=not args.no_vad)
            segs = list(segs)                       # transcription runs while the list is built
            elapsed = time.perf_counter() - t0

            hyp = normalize(" ".join(s.text for s in segs))
            s, d, i, n, w = wer_parts(ref, hyp)
            c = cer(ref, hyp)
            conf = math.exp(sum(x.avg_logprob for x in segs) / len(segs)) if segs else 0.0
            rtf = elapsed / info.duration if info.duration else 0.0

            S, D, I, N = S + s, D + d, I + i, N + n
            cers.append(c)
            confs.append(conf)
            proc_total += elapsed
            audio_total += info.duration

            per_clip.append({"model": name, "clip": path.name, "ref_words": n, "WER": round(w, 4),
                             "CER": round(c, 4), "subs": s, "dels": d, "ins": i,
                             "RTF": round(rtf, 3), "confidence": round(conf, 3)})
            print(f"  [{name}] {path.name}: WER {w:.1%}  CER {c:.1%}  RTF {rtf:.2f}")

        summary.append({"model": name, "WER": round((S + D + I) / N, 4), "CER_mean": round(sum(cers) / len(cers), 4),
                        "subs": S, "dels": D, "ins": I,
                        "RTF": round(proc_total / audio_total, 3) if audio_total else 0.0,
                        "confidence_mean": round(sum(confs) / len(confs), 3),
                        "load_seconds": round(load_s, 2)})

    # recommendation rule, stated openly: lowest WER among models faster than real time
    fast = [r for r in summary if r["RTF"] < 1.0]
    if fast:
        best = min(fast, key=lambda r: r["WER"])
        rec = f"Recommended: {best['model']} (lowest WER among models with RTF below 1.0)"
    else:
        rec = "No model ran faster than real time (RTF below 1.0), so no recommendation was made."

    tag = f"{args.tag}_" if args.tag else ""
    os.makedirs("reports", exist_ok=True)
    write_csv(os.path.join("reports", f"asr_{tag}per_clip.csv"), per_clip)
    write_csv(os.path.join("reports", f"asr_{tag}summary.csv"), summary)

    md = ["| Model | WER | CER | RTF | Confidence | Load (s) |", "|---|---|---|---|---|---|"]
    md += [f"| {r['model']} | {r['WER']:.3f} | {r['CER_mean']:.3f} | {r['RTF']:.2f} | "
           f"{r['confidence_mean']:.2f} | {r['load_seconds']} |" for r in summary]
    md += ["", f"Clips: {len(clips)}   Reference words: {total_words}   Beam: {args.beam}   "
               f"Silence filter: {'off' if args.no_vad else 'on'}", "", rec]
    with open(os.path.join("reports", f"asr_{tag}summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))

    print("\n" + "\n".join(md))
    print(f"\nSaved to reports/ (asr_{tag}summary.csv, asr_{tag}per_clip.csv, asr_{tag}summary.md)")


if __name__ == "__main__":
    main()