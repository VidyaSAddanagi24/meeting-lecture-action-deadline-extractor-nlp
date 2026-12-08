import {
  FileText,
  FileSpreadsheet,
  AlignLeft,
  Calendar,
  Layers,
} from "lucide-react";
import { getExportUrl } from "../api/meetlens";

export default function ExportToolbar({ hasFlashcards }) {
  const exports = [
    { kind: "pdf", label: "PDF minutes", icon: FileText },
    { kind: "docx", label: "Word minutes", icon: FileText },
    { kind: "txt", label: "Text report", icon: AlignLeft },
    { kind: "ics", label: "Calendar (.ics)", icon: Calendar },
  ];

  if (hasFlashcards) {
    exports.push({
      kind: "cards",
      label: "Flashcards (CSV)",
      icon: Layers,
    });
  }

  return (
    <div
      role="region"
      aria-label="Export options"
      className="flex flex-col gap-3 rounded-2xl border border-slate-200/80 bg-white px-5 py-4 shadow-xs sm:flex-row sm:items-center sm:justify-between dark:border-slate-800 dark:bg-slate-900"
    >
      <span className="text-xs font-semibold tracking-wider text-slate-500 uppercase dark:text-slate-400">
        Export
      </span>
      <div className="flex flex-wrap gap-2">
        {exports.map((item) => {
          const Icon = item.icon;
          return (
            <a
              key={item.kind}
              href={getExportUrl(item.kind)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 transition-colors hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-900 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:border-violet-500/50 dark:hover:bg-slate-700"
            >
              <Icon className="h-3.5 w-3.5 text-indigo-700 dark:text-violet-400" />
              <span>{item.label}</span>
            </a>
          );
        })}
      </div>
    </div>
  );
}
