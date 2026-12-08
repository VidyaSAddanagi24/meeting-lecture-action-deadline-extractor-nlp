import { useMemo, useState } from "react";
import {
  Calendar,
  Copy,
  Search,
  ArrowUpDown,
  ArrowUp,
  ArrowDown,
  MinusCircle,
} from "lucide-react";

const PRIORITY_RANK = { High: 1, Medium: 2, Low: 3 };

function PriorityBadge({ priority }) {
  const styles =
    priority === "High"
      ? "border-red-200 bg-red-50 text-red-700 dark:border-red-900/60 dark:bg-red-950/60 dark:text-red-300"
      : priority === "Medium"
        ? "border-amber-200 bg-amber-50 text-amber-700 dark:border-amber-900/60 dark:bg-amber-950/60 dark:text-amber-300"
        : "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-900/60 dark:bg-emerald-950/60 dark:text-emerald-300";

  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${styles}`}
    >
      {priority}
    </span>
  );
}

export default function ActionItemsTable({
  actions = [],
  mode,
  onCopy,
  searchInputRef,
}) {
  const [prioFilter, setPrioFilter] = useState("all");
  const [ownerFilter, setOwnerFilter] = useState("all");
  const [query, setQuery] = useState("");
  const [sortKey, setSortKey] = useState(null);
  const [sortAsc, setSortAsc] = useState(true);

  const isMeeting = mode === "meeting";
  const total = actions.length;
  const highCount = actions.filter((a) => a.priority === "High").length;
  const medCount = actions.filter((a) => a.priority === "Medium").length;
  const lowCount = actions.filter((a) => a.priority === "Low").length;

  const owners = useMemo(() => {
    const seen = new Set();
    actions.forEach((a) => {
      if (a.owner) seen.add(a.owner);
    });
    return Array.from(seen);
  }, [actions]);

  const filteredAndSorted = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = actions.filter((a) => {
      if (prioFilter !== "all" && a.priority !== prioFilter) return false;
      if (ownerFilter !== "all" && a.owner !== ownerFilter) return false;
      if (q) {
        const hay = `${a.task} ${a.owner} ${a.deadline}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    if (!sortKey) return list;

    return list.slice().sort((a, b) => {
      let va;
      let vb;
      if (sortKey === "priority") {
        va = PRIORITY_RANK[a.priority] || 9;
        vb = PRIORITY_RANK[b.priority] || 9;
        return sortAsc ? va - vb : vb - va;
      }
      if (sortKey === "deadline") {
        va = a.deadline_iso || "9999-99-99";
        vb = b.deadline_iso || "9999-99-99";
      } else {
        va = (a[sortKey] || "").toLowerCase();
        vb = (b[sortKey] || "").toLowerCase();
      }
      if (va < vb) return sortAsc ? -1 : 1;
      if (va > vb) return sortAsc ? 1 : -1;
      return 0;
    });
  }, [actions, prioFilter, ownerFilter, query, sortKey, sortAsc]);

  function toggleSort(key) {
    if (sortKey === key) {
      setSortAsc(!sortAsc);
    } else {
      setSortKey(key);
      setSortAsc(true);
    }
  }

  function renderSortIcon(key) {
    if (sortKey !== key) {
      return <ArrowUpDown className="h-3.5 w-3.5 text-slate-400" />;
    }
    return sortAsc ? (
      <ArrowUp className="h-3.5 w-3.5 text-violet-600 dark:text-violet-400" />
    ) : (
      <ArrowDown className="h-3.5 w-3.5 text-violet-600 dark:text-violet-400" />
    );
  }

  function copyRow(item) {
    const line = `${item.task} - ${item.owner} - ${item.deadline} - ${item.priority}`;
    onCopy(line, "Action item copied");
  }

  return (
    <section
      id="sec-actions"
      aria-labelledby="act-heading"
      className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-slate-900"
    >
      <div className="mb-5 flex items-center gap-3">
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-50 text-indigo-800 dark:bg-indigo-950/70 dark:text-violet-300">
          <Calendar className="h-4.5 w-4.5" />
        </div>
        <h3
          id="act-heading"
          className="text-base font-semibold text-slate-900 dark:text-white"
        >
          {isMeeting ? "Action items" : "Assignment deadlines"}
        </h3>
      </div>

      {total === 0 ? (
        <div className="flex items-center justify-center gap-2.5 rounded-xl border border-dashed border-slate-200 py-10 text-sm text-slate-500 dark:border-slate-800 dark:text-slate-400">
          <MinusCircle className="h-4.5 w-4.5" />
          <span>Nothing detected in this recording.</span>
        </div>
      ) : (
        <div className="space-y-4">
          {/* Priority Overview Stacked Bar */}
          <div aria-label="Priority distribution" className="space-y-2">
            <div className="flex h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
              {highCount > 0 && (
                <div
                  className="bg-red-500"
                  style={{ width: `${(highCount / total) * 100}%` }}
                />
              )}
              {medCount > 0 && (
                <div
                  className="bg-amber-500"
                  style={{ width: `${(medCount / total) * 100}%` }}
                />
              )}
              {lowCount > 0 && (
                <div
                  className="bg-emerald-500"
                  style={{ width: `${(lowCount / total) * 100}%` }}
                />
              )}
            </div>
            <div className="flex flex-wrap gap-4 text-xs font-medium text-slate-600 dark:text-slate-400">
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-red-500" />
                High: {highCount}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-amber-500" />
                Medium: {medCount}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-emerald-500" />
                Low: {lowCount}
              </span>
            </div>
          </div>

          {/* Filters Toolbar */}
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div
              role="group"
              aria-label="Filter by priority"
              className="flex flex-wrap gap-1.5"
            >
              {["all", "High", "Medium", "Low"].map((p) => (
                <button
                  key={p}
                  type="button"
                  aria-pressed={prioFilter === p}
                  onClick={() => setPrioFilter(p)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                    prioFilter === p
                      ? "bg-indigo-950 text-white dark:bg-indigo-600"
                      : "border border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
                  }`}
                >
                  {p === "all" ? "All" : p}
                </button>
              ))}
            </div>

            <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
              <select
                value={ownerFilter}
                onChange={(e) => setOwnerFilter(e.target.value)}
                aria-label="Filter by owner"
                className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 focus:border-violet-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
              >
                <option value="all">All owners</option>
                {owners.map((owner) => (
                  <option key={owner} value={owner}>
                    {owner}
                  </option>
                ))}
              </select>

              <div className="relative">
                <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                <input
                  ref={searchInputRef}
                  type="search"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Filter tasks..."
                  aria-label="Search action items"
                  className="w-full rounded-xl border border-slate-200 bg-white py-1.5 pr-3 pl-8 text-xs text-slate-800 placeholder:text-slate-400 focus:border-violet-500 focus:outline-none sm:w-48 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
                />
              </div>
            </div>
          </div>

          {/* Desktop Table */}
          <div className="hidden overflow-x-auto rounded-xl border border-slate-200 md:block dark:border-slate-800">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold tracking-wider text-slate-500 uppercase dark:border-slate-800 dark:bg-slate-800/60 dark:text-slate-400">
                  <th className="w-[42%] px-4 py-3">
                    <button
                      type="button"
                      onClick={() => toggleSort("task")}
                      className="inline-flex items-center gap-1.5 hover:text-slate-900 dark:hover:text-white"
                    >
                      Task {renderSortIcon("task")}
                    </button>
                  </th>
                  <th className="px-4 py-3">
                    <button
                      type="button"
                      onClick={() => toggleSort("owner")}
                      className="inline-flex items-center gap-1.5 hover:text-slate-900 dark:hover:text-white"
                    >
                      Owner {renderSortIcon("owner")}
                    </button>
                  </th>
                  <th className="px-4 py-3">
                    <button
                      type="button"
                      onClick={() => toggleSort("deadline")}
                      className="inline-flex items-center gap-1.5 hover:text-slate-900 dark:hover:text-white"
                    >
                      Deadline {renderSortIcon("deadline")}
                    </button>
                  </th>
                  <th className="px-4 py-3">
                    <button
                      type="button"
                      onClick={() => toggleSort("priority")}
                      className="inline-flex items-center gap-1.5 hover:text-slate-900 dark:hover:text-white"
                    >
                      Priority {renderSortIcon("priority")}
                    </button>
                  </th>
                  <th className="px-4 py-3 text-right">Copy</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {filteredAndSorted.length === 0 ? (
                  <tr>
                    <td
                      colSpan={5}
                      className="px-4 py-8 text-center text-sm text-slate-500 dark:text-slate-400"
                    >
                      No items match the current filters.
                    </td>
                  </tr>
                ) : (
                  filteredAndSorted.map((item, idx) => (
                    <tr
                      key={idx}
                      className="transition-colors hover:bg-slate-50/80 dark:hover:bg-slate-800/40"
                    >
                      <td className="px-4 py-3 font-medium text-slate-900 dark:text-slate-100">
                        {item.task}
                      </td>
                      <td className="px-4 py-3">
                        <span className="inline-flex items-center gap-2 text-slate-700 dark:text-slate-300">
                          <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-indigo-100 text-xs font-bold text-indigo-800 dark:bg-indigo-950 dark:text-violet-300">
                            {(item.owner || "?").slice(0, 1).toUpperCase()}
                          </span>
                          <span>{item.owner}</span>
                        </span>
                      </td>
                      <td className="px-4 py-3 text-slate-600 dark:text-slate-300">
                        <span className="inline-flex items-center gap-1.5">
                          <Calendar className="h-3.5 w-3.5 text-slate-400" />
                          {item.deadline}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <PriorityBadge priority={item.priority} />
                      </td>
                      <td className="px-4 py-3 text-right">
                        <button
                          type="button"
                          onClick={() => copyRow(item)}
                          aria-label="Copy action item"
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600 transition-colors hover:border-indigo-300 hover:text-indigo-900 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:border-violet-500/50 dark:hover:text-white"
                        >
                          <Copy className="h-3 w-3" />
                          Copy
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {/* Mobile Card View (No Horizontal Overflow) */}
          <div className="space-y-3 md:hidden">
            {filteredAndSorted.length === 0 ? (
              <div className="rounded-xl border border-slate-200 p-6 text-center text-sm text-slate-500 dark:border-slate-800 dark:text-slate-400">
                No items match the current filters.
              </div>
            ) : (
              filteredAndSorted.map((item, idx) => (
                <div
                  key={idx}
                  className="space-y-2.5 rounded-xl border border-slate-200 bg-slate-50/50 p-4 dark:border-slate-800 dark:bg-slate-800/30"
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-sm font-medium text-slate-900 dark:text-white">
                      {item.task}
                    </p>
                    <PriorityBadge priority={item.priority} />
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600 dark:text-slate-300">
                    <div className="flex items-center gap-3">
                      <span className="font-medium">{item.owner}</span>
                      <span>·</span>
                      <span>{item.deadline}</span>
                    </div>
                    <button
                      type="button"
                      onClick={() => copyRow(item)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs font-medium text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                    >
                      <Copy className="h-3 w-3" />
                      Copy
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </section>
  );
}
