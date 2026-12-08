
import { useCallback, useEffect, useRef, useState } from "react";
import { AlertCircle, ArrowUp } from "lucide-react";
import {
  getInitialState,
  getTodayDateString,
  submitProcessForm,
} from "./api/meetlens";
import Sidebar from "./components/Sidebar";
import Header from "./components/Header";
import InputWorkspace from "./components/InputWorkspace";
import StatsStrip from "./components/StatsStrip";
import ExportToolbar from "./components/ExportToolbar";
import SummarySection from "./components/SummarySection";
import DecisionsOrConcepts from "./components/DecisionsOrConcepts";
import ActionItemsTable from "./components/ActionItemsTable";
import StudyTools from "./components/StudyTools";
import TranscriptSection from "./components/TranscriptSection";
import ToastRegion from "./components/ToastRegion";
import SearchHistory from "./components/SearchHistory";

function getInitialTheme() {
  try {
    const saved = localStorage.getItem("theme");
    if (saved === "dark" || saved === "light") return saved;
  } catch {
    // ignore storage errors
  }

  if (
    typeof window !== "undefined" &&
    window.matchMedia?.("(prefers-color-scheme: dark)").matches
  ) {
    return "dark";
  }

  return "light";
}

export default function App() {
  const [initialResult] = useState(() => getInitialState());
  const [result, setResult] = useState(initialResult);

  const [mode, setMode] = useState(() =>
    initialResult?.mode === "lecture" ? "lecture" : "meeting"
  );

  const [activeNav, setActiveNav] = useState("dashboard");
  const [mobileOpen, setMobileOpen] = useState(false);

  const [meetingDate, setMeetingDate] = useState(
    () => initialResult?.meeting_date || getTodayDateString()
  );

  const [transcript, setTranscript] = useState("");
  const [mediaFile, setMediaFile] = useState(null);
  const [speakers, setSpeakers] = useState(false);
  const [numSpeakers, setNumSpeakers] = useState(2);
  const [speakerNames, setSpeakerNames] = useState("");

  const [isProcessing, setIsProcessing] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [processingStep, setProcessingStep] = useState(0);

  const [theme, setTheme] = useState(getInitialTheme);
  const [toasts, setToasts] = useState([]);
  const [showBackTop, setShowBackTop] = useState(false);

  const transcriptRef = useRef(null);
  const actionSearchRef = useRef(null);
  const transcriptSearchRef = useRef(null);
  const resultsRef = useRef(null);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);

    try {
      localStorage.setItem("theme", theme);
    } catch {
      // ignore storage errors
    }
  }, [theme]);

  const addToast = useCallback((message, isError = false) => {
    const id = Date.now() + Math.random();

    setToasts((prev) => [...prev, { id, message, isError }]);

    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3200);
  }, []);

  const copyText = useCallback(
    (text, okMsg = "Copied to clipboard") => {
      if (navigator.clipboard?.writeText) {
        navigator.clipboard
          .writeText(text)
          .then(() => addToast(okMsg))
          .catch(() => fallbackCopy(text, okMsg));
      } else {
        fallbackCopy(text, okMsg);
      }

      function fallbackCopy(val, msg) {
        const ta = document.createElement("textarea");
        ta.value = val;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();

        try {
          document.execCommand("copy");
          addToast(msg);
        } catch {
          addToast("Copy failed", true);
        }

        ta.remove();
      }
    },
    [addToast]
  );

  // Scroll listener for Back to Top button
  useEffect(() => {
    const onScroll = () => setShowBackTop(window.scrollY > 360);

    window.addEventListener("scroll", onScroll, { passive: true });

    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  // Keyboard shortcuts
  useEffect(() => {
    let gPending = false;
    let gTimer = null;

    const onKeyDown = (e) => {
      const tag = e.target?.tagName || "";

      if (
        tag === "INPUT" ||
        tag === "TEXTAREA" ||
        tag === "SELECT" ||
        e.target?.isContentEditable
      ) {
        return;
      }

      if (e.ctrlKey || e.metaKey || e.altKey) return;

      if (e.key === "t") {
        setTheme((prev) => (prev === "dark" ? "light" : "dark"));
        return;
      }

      if (e.key === "/") {
        e.preventDefault();

        const target =
          actionSearchRef.current ||
          transcriptSearchRef.current ||
          transcriptRef.current;

        target?.focus();
        return;
      }

      if (e.key === "g") {
        gPending = true;
        clearTimeout(gTimer);

        gTimer = setTimeout(() => {
          gPending = false;
        }, 1000);

        return;
      }

      if (e.key === "s" && gPending) {
        gPending = false;
        document.getElementById("study")?.scrollIntoView({
          behavior: "smooth",
        });
      }
    };

    document.addEventListener("keydown", onKeyDown);

    return () => {
      document.removeEventListener("keydown", onKeyDown);
      clearTimeout(gTimer);
    };
  }, []);

  // Scroll to results on initial server-rendered result
  useEffect(() => {
    if (initialResult) {
      resultsRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [initialResult]);

  function handleSelectNav(navId) {
    setActiveNav(navId);

    if (navId === "meeting") {
      setMode("meeting");

      document
        .getElementById("form-heading")
        ?.scrollIntoView({ behavior: "smooth" });
    } else if (navId === "lecture") {
      setMode("lecture");

      document
        .getElementById("form-heading")
        ?.scrollIntoView({ behavior: "smooth" });
    } else {
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  }

  function handleModeChange(newMode) {
    setMode(newMode);

    if (activeNav !== "dashboard") {
      setActiveNav(newMode);
    }
  }

  async function handleSubmit() {
    setIsProcessing(true);
    setUploadProgress(0);
    setProcessingStep(0);

    const stepTimer = setInterval(() => {
      setProcessingStep((prev) => (prev < 3 ? prev + 1 : prev));
    }, 1800);

    try {
      const nextResult = await submitProcessForm({
        speakers,
        numSpeakers,
        speakerNames,
        mode,
        meetingDate,
        transcript,
        mediaFile,
        onUploadProgress: (pct) => {
          setUploadProgress(pct);

          if (pct >= 100) {
            setProcessingStep((prev) => Math.max(prev, 1));
          }
        },
      });

      if (nextResult) {
        setResult(nextResult);

        if (nextResult.error) {
          addToast(nextResult.error, true);
        } else {
          addToast("Summary generated successfully");
        }

        setTimeout(() => {
          resultsRef.current?.scrollIntoView({ behavior: "smooth" });
        }, 60);
      }
    } catch (err) {
      const msg = err?.message || "Processing failed.";
      setResult({ error: msg });
      addToast(msg, true);
    } finally {
      clearInterval(stepTimer);
      setIsProcessing(false);
    }
  }

  const hasValidResult = result && !result.error;
  const isMeetingResult = result?.mode === "meeting";

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900 transition-colors dark:bg-slate-950 dark:text-slate-100">
      <Sidebar
        activeNav={activeNav}
        onSelectNav={handleSelectNav}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <Header
          theme={theme}
          onToggleTheme={() =>
            setTheme((prev) => (prev === "dark" ? "light" : "dark"))
          }
          onOpenMobile={() => setMobileOpen(true)}
          mode={mode}
        />

        <main className="mx-auto w-full max-w-6xl flex-1 space-y-6 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          {activeNav === "history" && (
            <SearchHistory
              onOpenReport={(savedResult) => {
                setResult(savedResult);
                setMode(
                  savedResult?.mode === "lecture" ? "lecture" : "meeting"
                );
                setActiveNav("dashboard");
                window.scrollTo({ top: 0, behavior: "smooth" });
              }}
              onToast={addToast}
            />
          )}

          {activeNav !== "history" && (
            <>
              <InputWorkspace
                mode={mode}
                onModeChange={handleModeChange}
                meetingDate={meetingDate}
                onDateChange={setMeetingDate}
                transcript={transcript}
                onTranscriptChange={setTranscript}
                mediaFile={mediaFile}
                onFileChange={setMediaFile}
                isProcessing={isProcessing}
                uploadProgress={uploadProgress}
                processingStep={processingStep}
                onSubmit={handleSubmit}
                onToast={addToast}
                transcriptRef={transcriptRef}
                speakers={speakers}
                onSpeakersChange={setSpeakers}
                numSpeakers={numSpeakers}
                onNumSpeakersChange={setNumSpeakers}
                speakerNames={speakerNames}
                onSpeakerNamesChange={setSpeakerNames}
              />

              {/* Skeleton loader during processing */}
              {isProcessing && (
                <div
                  aria-hidden="true"
                  className="animate-pulse space-y-3 rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900"
                >
                  <div className="h-4 w-1/3 rounded bg-slate-200 dark:bg-slate-800" />
                  <div className="h-3 w-11/12 rounded bg-slate-200 dark:bg-slate-800" />
                  <div className="h-3 w-5/6 rounded bg-slate-200 dark:bg-slate-800" />
                  <div className="h-3 w-2/3 rounded bg-slate-200 dark:bg-slate-800" />
                </div>
              )}

              {/* Backend / Processing Error */}
              {result?.error && (
                <div
                  ref={resultsRef}
                  id="results"
                  role="alert"
                  className="flex items-start gap-3 rounded-2xl border border-red-200 bg-red-50 p-5 text-sm font-medium text-red-800 dark:border-red-900/60 dark:bg-red-950/60 dark:text-red-200"
                >
                  <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-red-600 dark:text-red-400" />
                  <span>{result.error}</span>
                </div>
              )}

              {/* Results Dashboard */}
              {hasValidResult && (
                <div
                  ref={resultsRef}
                  id="results"
                  className="space-y-6"
                >
                  <StatsStrip result={result} />

                  {/* Section Navigation */}
                  <nav
                    aria-label="Results sections"
                    className="flex flex-wrap items-center gap-2 rounded-2xl border border-slate-200/80 bg-white px-4 py-3 shadow-xs dark:border-slate-800 dark:bg-slate-900"
                  >
                    <a
                      href="#sec-summary"
                      className="rounded-lg px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-indigo-50 hover:text-indigo-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white"
                    >
                      Summary
                    </a>

                    {isMeetingResult && result.decisions?.length > 0 && (
                      <a
                        href="#sec-decisions"
                        className="rounded-lg px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-indigo-50 hover:text-indigo-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white"
                      >
                        Decisions
                      </a>
                    )}

                    {!isMeetingResult && result.concepts?.length > 0 && (
                      <a
                        href="#sec-concepts"
                        className="rounded-lg px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-indigo-50 hover:text-indigo-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white"
                      >
                        Concepts
                      </a>
                    )}

                    <a
                      href="#sec-actions"
                      className="rounded-lg px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-indigo-50 hover:text-indigo-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white"
                    >
                      {isMeetingResult ? "Action items" : "Deadlines"}
                    </a>

                    {!isMeetingResult && result.flashcards?.length > 0 && (
                      <a
                        href="#study"
                        className="rounded-lg px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-indigo-50 hover:text-indigo-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white"
                      >
                        Study tools
                      </a>
                    )}

                    {result.transcript && (
                      <a
                        href="#sec-transcript"
                        className="rounded-lg px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-indigo-50 hover:text-indigo-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white"
                      >
                        Transcript
                      </a>
                    )}
                  </nav>

                  <ExportToolbar
                    hasFlashcards={Boolean(result.flashcards?.length)}
                  />

                  <SummarySection result={result} />

                  <DecisionsOrConcepts result={result} />

                  <ActionItemsTable
                    actions={result.actions || []}
                    mode={result.mode}
                    onCopy={copyText}
                    searchInputRef={actionSearchRef}
                  />

                  {!isMeetingResult && result.flashcards?.length > 0 && (
                    <StudyTools
                      flashcards={result.flashcards}
                      quiz={result.quiz || []}
                    />
                  )}

                  <TranscriptSection
                    transcript={result.transcript}
                    onCopy={copyText}
                    searchInputRef={transcriptSearchRef}
                  />
                </div>
              )}
            </>
          )}
        </main>

        <footer className="border-t border-slate-200/80 bg-white/60 px-4 py-4 text-xs text-slate-500 sm:px-6 lg:px-8 dark:border-slate-800 dark:bg-slate-900/60 dark:text-slate-400">
          <div className="mx-auto flex max-w-6xl items-center justify-between">
            <span>
              <strong className="font-semibold text-slate-700 dark:text-slate-200">
                MeetLens
              </strong>{" "}
              · Runs locally and offline
            </span>

            <a
              href="#top"
              className="font-medium text-indigo-700 hover:underline dark:text-violet-400"
            >
              Back to top
            </a>
          </div>
        </footer>
      </div>

      {showBackTop && (
        <button
          type="button"
          onClick={() =>
            window.scrollTo({ top: 0, behavior: "smooth" })
          }
          aria-label="Back to top"
          title="Back to top"
          className="fixed right-5 bottom-16 z-40 flex h-10 w-10 items-center justify-center rounded-full border border-slate-200 bg-white text-slate-700 shadow-md transition-transform hover:-translate-y-0.5 hover:text-indigo-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
        >
          <ArrowUp className="h-4.5 w-4.5" />
        </button>
      )}

      <ToastRegion toasts={toasts} />
    </div>
  );
}
