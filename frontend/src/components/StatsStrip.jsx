import {
  CheckSquare,
  AlertTriangle,
  Calendar,
  CheckCircle2,
  Lightbulb,
} from "lucide-react";

export default function StatsStrip({ result }) {
  const actions = result.actions || [];
  const actCount = actions.length;
  const highCount = actions.filter((a) => a.priority === "High").length;

  const datedActions = actions
    .filter((a) => a.deadline_iso)
    .slice()
    .sort((a, b) => a.deadline_iso.localeCompare(b.deadline_iso));
  const nextDeadline =
    datedActions[0]?.deadline || actions[0]?.deadline || "None";

  const isMeeting = result.mode === "meeting";
  const fourthCount = isMeeting
    ? (result.decisions || []).length
    : (result.concepts || []).length;

  const cards = [
    {
      label: isMeeting ? "Action items" : "Deadlines",
      value: actCount,
      icon: CheckSquare,
      iconClass:
        "bg-indigo-50 text-indigo-700 dark:bg-indigo-950/70 dark:text-indigo-300",
    },
    {
      label: "High priority",
      value: highCount,
      icon: AlertTriangle,
      iconClass:
        "bg-amber-50 text-amber-600 dark:bg-amber-950/60 dark:text-amber-400",
    },
    {
      label: "Next deadline",
      value: nextDeadline,
      icon: Calendar,
      iconClass:
        "bg-violet-50 text-violet-700 dark:bg-violet-950/70 dark:text-violet-300",
      isText: true,
    },
    {
      label: isMeeting ? "Decisions" : "Key concepts",
      value: fourthCount,
      icon: isMeeting ? CheckCircle2 : Lightbulb,
      iconClass:
        "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-400",
    },
  ];

  return (
    <div
      role="region"
      aria-label="Results overview"
      className="grid grid-cols-2 gap-3.5 lg:grid-cols-4"
    >
      {cards.map((card) => {
        const Icon = card.icon;
        return (
          <div
            key={card.label}
            className="flex items-center gap-3.5 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-xs dark:border-slate-800 dark:bg-slate-900"
          >
            <div
              className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${card.iconClass}`}
            >
              <Icon className="h-5 w-5" />
            </div>
            <div className="min-w-0">
              <div
                className={`truncate font-bold text-slate-900 dark:text-white ${
                  card.isText ? "text-sm sm:text-base" : "text-xl sm:text-2xl"
                }`}
                title={String(card.value)}
              >
                {card.value}
              </div>
              <div className="truncate text-xs font-medium text-slate-500 dark:text-slate-400">
                {card.label}
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
