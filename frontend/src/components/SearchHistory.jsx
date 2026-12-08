
import { useEffect, useState } from "react";
import {
    Search,
    Trash2,
    FileText,
    CalendarDays,
    RefreshCw,
    Eye,
} from "lucide-react";
import {
    getHistory,
    openHistory,
    deleteHistory,
    clearHistory,
} from "../api/meetlens";

export default function SearchHistory({ onOpenReport, onToast }) {
    const [items, setItems] = useState([]);
    const [search, setSearch] = useState("");
    const [mode, setMode] = useState("");
    const [loading, setLoading] = useState(true);

    async function loadHistory() {
        try {
            setLoading(true);
            const data = await getHistory(search, mode);
            setItems(Array.isArray(data.history) ? data.history : []);
        } catch (error) {
            onToast(error.message, true);
        } finally {
            setLoading(false);
        }
    }

    useEffect(() => {
        loadHistory();
    }, [search, mode]);

    async function handleOpen(id) {
        try {
            const data = await openHistory(id);
            onOpenReport(data.result);
            onToast("Report opened successfully");
        } catch (error) {
            onToast(error.message, true);
        }
    }

    async function handleDelete(id) {
        if (!window.confirm("Delete this report permanently?")) return;

        try {
            await deleteHistory(id);
            setItems((previous) => previous.filter((item) => item.id !== id));
            onToast("Report deleted");
        } catch (error) {
            onToast(error.message, true);
        }
    }

    async function handleClear() {
        if (!items.length) return;
        if (!window.confirm("Delete all saved history permanently?")) return;

        try {
            await clearHistory();
            setItems([]);
            onToast("History cleared");
        } catch (error) {
            onToast(error.message, true);
        }
    }

    return (
        <section className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                    <h2 className="text-2xl font-bold">Search History</h2>
                    <p className="text-sm text-slate-500">
                        Find and reopen your previous reports
                    </p>
                </div>

                <button
                    onClick={handleClear}
                    disabled={!items.length}
                    className="flex items-center gap-2 rounded-xl border border-red-200 px-3 py-2 text-sm text-red-600 hover:bg-red-50 disabled:opacity-40"
                >
                    <Trash2 size={16} />
                    Clear all
                </button>
            </div>

            <div className="flex flex-col gap-3 sm:flex-row">
                <div className="relative flex-1">
                    <Search className="absolute left-3 top-3 text-slate-400" size={18} />
                    <input
                        value={search}
                        onChange={(e) => setSearch(e.target.value)}
                        placeholder="Search title, transcript or keywords..."
                        className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm dark:border-slate-700 dark:bg-slate-900"
                    />
                </div>

                <select
                    value={mode}
                    onChange={(e) => setMode(e.target.value)}
                    className="rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-900"
                >
                    <option value="">All reports</option>
                    <option value="meeting">Meetings</option>
                    <option value="lecture">Lectures</option>
                </select>

                <button
                    onClick={loadHistory}
                    className="rounded-xl border border-slate-200 p-2.5 dark:border-slate-700"
                    title="Refresh"
                >
                    <RefreshCw size={18} />
                </button>
            </div>

            {loading ? (
                <p className="py-10 text-center text-slate-500">
                    Loading history...
                </p>
            ) : items.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-slate-300 py-12 text-center dark:border-slate-700">
                    <FileText className="mx-auto mb-3 text-slate-400" size={32} />
                    <p className="font-semibold">No saved reports found</p>
                    <p className="mt-1 text-sm text-slate-500">
                        Process a meeting or lecture to create history.
                    </p>
                </div>
            ) : (
                <div className="space-y-3">
                    {(Array.isArray(items) ? items : []).map((item) => (
                        <article
                            key={item.id}
                            className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900 sm:flex-row sm:items-center"
                        >
                            <div className="flex min-w-0 items-start gap-3">
                                <div className="rounded-xl bg-indigo-50 p-3 text-indigo-600 dark:bg-indigo-950 dark:text-indigo-300">
                                    <FileText size={20} />
                                </div>

                                <div className="min-w-0">
                                    <h3 className="truncate font-semibold">{item.title}</h3>
                                    <div className="mt-1 flex flex-wrap items-center gap-3 text-xs text-slate-500">
                                        <span className="capitalize">{item.mode}</span>
                                        <span className="flex items-center gap-1">
                                            <CalendarDays size={13} />
                                            {item.meeting_date || item.created_at}
                                        </span>
                                    </div>
                                </div>
                            </div>

                            <div className="flex shrink-0 gap-2">
                                <button
                                    onClick={() => handleOpen(item.id)}
                                    className="flex items-center gap-2 rounded-lg bg-indigo-600 px-3 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
                                >
                                    <Eye size={15} />
                                    Open
                                </button>

                                <button
                                    onClick={() => handleDelete(item.id)}
                                    className="rounded-lg border border-red-200 p-2 text-red-600 hover:bg-red-50"
                                    title="Delete report"
                                >
                                    <Trash2 size={17} />
                                </button>
                            </div>
                        </article>
                    ))}
                </div>
            )}
        </section>
    );
}
