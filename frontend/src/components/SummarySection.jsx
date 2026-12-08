import { useRef } from "react";
import { FileText, Clock } from "lucide-react";
import { getMediaUrl, isAudioFile } from "../api/meetlens";

export default function SummarySection({ result }) {
  const playerRef = useRef(null);
  const summary = Array.isArray(result.summary)
    ? result.summary
    : [];

  const detailed = Array.isArray(result.detailed)
    ? result.detailed
    : [];

  const isMeeting = result.mode === "meeting";

  const sameSummary =
    detailed.map((p) => p.text).join("\n") ===
    summary.map((p) => p.text).join("\n");

  function handleSeek(seconds) {
    const player = playerRef.current;
    if (!player || seconds == null) return;
    player.currentTime = Number(seconds);
    player.play().catch(() => { });
  }

  return (
    <section
      id="sec-summary"
      aria-labelledby="sum-heading"
      className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-slate-900"
    >
      <div className="mb-5 flex items-center gap-3">
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-50 text-indigo-800 dark:bg-indigo-950/70 dark:text-violet-300">
          <FileText className="h-4.5 w-4.5" />
        </div>
        <div>
          <h3
            id="sum-heading"
            className="text-base font-semibold text-slate-900 dark:text-white"
          >
            {isMeeting ? "Meeting summary" : "Lecture summary"}
          </h3>
          {result.meeting_date && (
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Date: {result.meeting_date}
            </p>
          )}
        </div>
      </div>

      {/* Media Player */}
      {result.media && (
        <div className="mb-5 overflow-hidden rounded-xl border border-slate-200 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-800/50">
          {isAudioFile(result.media) ? (
            <audio
              ref={playerRef}
              controls
              src={getMediaUrl(result.media)}
              className="w-full"
            />
          ) : (
            <video
              ref={playerRef}
              controls
              src={getMediaUrl(result.media)}
              className="max-h-96 w-full rounded-lg bg-black"
            />
          )}
        </div>
      )}

      {/* Short Summary */}
      {!sameSummary && (
        <h4 className="mb-2.5 text-xs font-semibold tracking-wider text-slate-500 uppercase dark:text-slate-400">
          {isMeeting ? "Short summary" : "Overview"}
        </h4>
      )}
      <div className="space-y-2.5">
        {summary.map((p, idx) => (
          <div
            key={idx}
            className="rounded-xl border border-slate-100 bg-slate-50/70 px-4 py-3 text-sm leading-relaxed text-slate-800 dark:border-slate-800 dark:bg-slate-800/40 dark:text-slate-200"
          >
            {p.label && (
              <button
                type="button"
                onClick={() => handleSeek(p.time)}
                className="mr-2 inline-flex items-center gap-1 rounded-md bg-indigo-100 px-2 py-0.5 text-xs font-semibold text-indigo-800 transition-colors hover:bg-indigo-200 dark:bg-indigo-950 dark:text-violet-300 dark:hover:bg-indigo-900"
              >
                <Clock className="h-3 w-3" />
                {p.label}
              </button>
            )}
            <span>{p.text}</span>
          </div>
        ))}
      </div>

      {/* Detailed Summary / Notes */}
      {!sameSummary && detailed.length > 0 && (
        <div className="mt-6">
          <h4 className="mb-2.5 text-xs font-semibold tracking-wider text-slate-500 uppercase dark:text-slate-400">
            {isMeeting ? "Detailed summary" : "Detailed notes"}
          </h4>
          <div className="space-y-2.5">
            {detailed.map((p, idx) => (
              <div
                key={idx}
                className="rounded-xl border border-slate-100 bg-white px-4 py-3 text-sm leading-relaxed text-slate-700 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
              >
                {p.label && (
                  <button
                    type="button"
                    onClick={() => handleSeek(p.time)}
                    className="mr-2 inline-flex items-center gap-1 rounded-md bg-indigo-100 px-2 py-0.5 text-xs font-semibold text-indigo-800 transition-colors hover:bg-indigo-200 dark:bg-indigo-950 dark:text-violet-300 dark:hover:bg-indigo-900"
                  >
                    <Clock className="h-3 w-3" />
                    {p.label}
                  </button>
                )}
                <span>{p.text}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
