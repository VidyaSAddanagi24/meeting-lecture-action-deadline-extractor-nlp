import { useMemo, useState } from "react";
import { AlignLeft, ChevronDown, ChevronUp, Copy, Search } from "lucide-react";

export default function TranscriptSection({
  transcript,
  onCopy,
  searchInputRef,
}) {
  const [isOpen, setIsOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [copied, setCopied] = useState(false);

  const { segments, matchCount } = useMemo(() => {
    const q = query.trim();
    if (!q || !transcript) {
      return { segments: [{ text: transcript || "", match: false }], matchCount: 0 };
    }
    const low = transcript.toLowerCase();
    const ql = q.toLowerCase();
    const out = [];
    let idx = 0;
    let count = 0;
    let pos;

    while ((pos = low.indexOf(ql, idx)) !== -1) {
      if (pos > idx) {
        out.push({ text: transcript.slice(idx, pos), match: false });
      }
      out.push({ text: transcript.slice(pos, pos + q.length), match: true });
      count++;
      idx = pos + q.length;
    }
    if (idx < transcript.length) {
      out.push({ text: transcript.slice(idx), match: false });
    }
    return { segments: out, matchCount: count };
  }, [transcript, query]);

  if (!transcript) return null;

  function handleCopy() {
    onCopy(transcript, "Transcript copied");
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  }

  return (
    <section
      id="sec-transcript"
      aria-labelledby="tr-heading"
      className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-slate-900"
    >
      <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300">
            <AlignLeft className="h-4.5 w-4.5" />
          </div>
          <h3
            id="tr-heading"
            className="text-base font-semibold text-slate-900 dark:text-white"
          >
            Transcript
          </h3>
        </div>

        <button
          type="button"
          aria-expanded={isOpen}
          aria-controls="tr-body"
          onClick={() => setIsOpen((o) => !o)}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
        >
          {isOpen ? (
            <>
              Hide transcript <ChevronUp className="h-3.5 w-3.5" />
            </>
          ) : (
            <>
              Show transcript <ChevronDown className="h-3.5 w-3.5" />
            </>
          )}
        </button>
      </div>

      {isOpen && (
        <div id="tr-body" className="mt-4 space-y-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <div className="relative flex-1 min-w-48">
              <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <input
                ref={searchInputRef}
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search transcript..."
                aria-label="Search transcript"
                className="w-full rounded-xl border border-slate-200 bg-white py-1.5 pr-3 pl-8 text-xs text-slate-800 placeholder:text-slate-400 focus:border-violet-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
              />
            </div>

            {query.trim() && (
              <span
                aria-live="polite"
                className="text-xs font-medium text-slate-500 dark:text-slate-400"
              >
                {matchCount} {matchCount === 1 ? "match" : "matches"}
              </span>
            )}

            <button
              type="button"
              onClick={handleCopy}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
            >
              <Copy className="h-3.5 w-3.5" />
              {copied ? "Copied" : "Copy"}
            </button>
          </div>

          <div className="max-h-80 overflow-y-auto rounded-xl border border-slate-200 bg-slate-50/70 p-4 text-sm leading-relaxed text-slate-700 dark:border-slate-800 dark:bg-slate-800/40 dark:text-slate-300">
            {segments.map((seg, i) =>
              seg.match ? (
                <mark
                  key={i}
                  className="rounded bg-amber-200 px-0.5 text-slate-900 dark:bg-amber-500/40 dark:text-white"
                >
                  {seg.text}
                </mark>
              ) : (
                <span key={i}>{seg.text}</span>
              )
            )}
          </div>
        </div>
      )}
    </section>
  );
}
