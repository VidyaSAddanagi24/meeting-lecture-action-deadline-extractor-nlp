import {
  LayoutDashboard,
  Users,
  GraduationCap,
  History,
  Mic,
  BookOpen,
  ShieldCheck,
  X,
} from "lucide-react";
export default function Sidebar({
  activeNav,
  onSelectNav,
  mobileOpen,
  onCloseMobile,
}) {
  const navItems = [
    {
      id: "dashboard",
      label: "Dashboard",
      icon: LayoutDashboard,
      description: "Overview & workspace",
    },
    {
      id: "history",
      label: "Search History",
      icon: History,
      description: "Find previous meetings & lectures",
    },
    {
      id: "meeting",
      label: "Meeting Summarizer",
      icon: Users,
      description: "Decisions, owners & actions",
    },
    {
      id: "lecture",
      label: "Lecture Summarizer",
      icon: GraduationCap,
      description: "Notes, flashcards & quizzes",
    },
  ];

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-slate-900/40 backdrop-blur-xs lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-slate-200 bg-white transition-transform duration-200 ease-out dark:border-slate-800 dark:bg-slate-900 lg:static lg:translate-x-0 ${mobileOpen ? "translate-x-0" : "-translate-x-full"
          }`}
        aria-label="Primary navigation"
      >
        {/* Brand */}
        <div className="flex h-16 items-center justify-between border-b border-slate-200 px-5 dark:border-slate-800">
          <a
            href="#top"
            onClick={(e) => {
              e.preventDefault();
              onSelectNav("dashboard");
              onCloseMobile();
            }}
            className="flex items-center gap-3 text-slate-900 dark:text-white"
          >
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-950 text-white shadow-sm dark:bg-indigo-600">
              <Mic className="h-4.5 w-4.5" />
            </span>
            <div className="leading-tight">
              <span className="text-base font-bold tracking-tight">
                Meet<span className="text-violet-600 dark:text-violet-400">Lens</span>
              </span>
              <span className="block text-[11px] font-medium text-slate-500 dark:text-slate-400">
                AI Summarizer
              </span>
            </div>
          </a>
          <button
            type="button"
            onClick={onCloseMobile}
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-800 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-200 lg:hidden"
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Navigation Links */}
        <nav className="flex-1 space-y-1.5 px-3 py-5">
          <p className="px-3 pb-1 text-[11px] font-semibold tracking-wider text-slate-400 uppercase dark:text-slate-500">
            Workspace
          </p>
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = activeNav === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onSelectNav(item.id);
                  onCloseMobile();
                }}
                className={`group flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-colors ${isActive
                  ? "bg-indigo-50 text-indigo-950 dark:bg-indigo-950/60 dark:text-indigo-200"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800/70 dark:hover:text-slate-100"
                  }`}
              >
                <Icon
                  className={`h-4.5 w-4.5 shrink-0 ${isActive
                    ? "text-violet-600 dark:text-violet-400"
                    : "text-slate-400 group-hover:text-slate-600 dark:text-slate-500 dark:group-hover:text-slate-300"
                    }`}
                />
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm font-semibold">
                    {item.label}
                  </div>
                  <div className="truncate text-[11px] text-slate-500 dark:text-slate-400">
                    {item.description}
                  </div>
                </div>
              </button>
            );
          })}
        </nav>

        {/* Footer info & Swagger link */}
        <div className="space-y-3 border-t border-slate-200 p-4 dark:border-slate-800">
          <a
            href="/apidocs/"
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-2.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-700 transition-colors hover:border-indigo-300 hover:bg-indigo-50/50 hover:text-indigo-900 dark:border-slate-700 dark:bg-slate-800/60 dark:text-slate-300 dark:hover:border-indigo-500/40 dark:hover:text-indigo-300"
          >
            <BookOpen className="h-4 w-4 text-violet-600 dark:text-violet-400" />
            <span>Swagger API Docs</span>
          </a>

          <div className="flex items-center gap-2 px-1 text-xs text-slate-500 dark:text-slate-400">
            <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
            <span>100% Local &amp; Offline</span>
          </div>
        </div>
      </aside>
    </>
  );
}
