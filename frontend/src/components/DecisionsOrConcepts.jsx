import { Check, Lightbulb } from "lucide-react";

export default function DecisionsOrConcepts({ result }) {
  if (result.mode === "meeting") {
    if (!result.decisions || result.decisions.length === 0) return null;
    return (
      <section
        id="sec-decisions"
        aria-labelledby="dec-heading"
        className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-slate-900"
      >
        <div className="mb-4 flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-400">
            <Check className="h-4.5 w-4.5" />
          </div>
          <h3
            id="dec-heading"
            className="text-base font-semibold text-slate-900 dark:text-white"
          >
            Key decisions
          </h3>
        </div>
        <ul className="space-y-2.5">
          {result.decisions.map((decision, idx) => (
            <li
              key={idx}
              className="flex items-start gap-3 rounded-xl border border-emerald-100 bg-emerald-50/40 px-4 py-3 text-sm text-slate-800 dark:border-emerald-900/40 dark:bg-emerald-950/20 dark:text-slate-200"
            >
              <Check className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
              <span>{decision}</span>
            </li>
          ))}
        </ul>
      </section>
    );
  }

  if (!result.concepts || result.concepts.length === 0) return null;
  return (
    <section
      id="sec-concepts"
      aria-labelledby="con-heading"
      className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-slate-900"
    >
      <div className="mb-4 flex items-center gap-3">
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-violet-50 text-violet-700 dark:bg-violet-950/70 dark:text-violet-300">
          <Lightbulb className="h-4.5 w-4.5" />
        </div>
        <h3
          id="con-heading"
          className="text-base font-semibold text-slate-900 dark:text-white"
        >
          Important concepts
        </h3>
      </div>
      <div className="flex flex-wrap gap-2">
        {result.concepts.map((concept, idx) => (
          <span
            key={idx}
            className="inline-flex items-center rounded-full border border-indigo-200/80 bg-indigo-50/70 px-3.5 py-1.5 text-xs font-semibold text-indigo-900 dark:border-indigo-800/60 dark:bg-indigo-950/60 dark:text-indigo-200"
          >
            {concept}
          </span>
        ))}
      </div>
    </section>
  );
}
