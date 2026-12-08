
import { useRef, useState } from "react";
import {
  Mic,
  CheckSquare,
  Download,
  Users,
  GraduationCap,
  Calendar,
  UploadCloud,
  FileAudio,
  X,
  Sparkles,
  Play,
  AlertCircle,
  Loader2,
  Check,
} from "lucide-react";
import {
  ALLOWED_EXTENSIONS,
  MAX_FILE_SIZE_BYTES,
  SAMPLE_TRANSCRIPTS,
  formatFileSize,
  isAllowedFile,
} from "../api/meetlens";

const PROCESSING_STEPS = [
  "Uploading",
  "Transcribing",
  "Summarizing",
  "Extracting",
];

export default function InputWorkspace({
  mode,
  onModeChange,
  meetingDate,
  onDateChange,
  transcript,
  onTranscriptChange,
  mediaFile,
  onFileChange,

  // Speaker identification props
  speakers,
  onSpeakersChange,
  numSpeakers,
  onNumSpeakersChange,
  speakerNames,
  onSpeakerNamesChange,

  isProcessing,
  uploadProgress,
  processingStep,
  onSubmit,
  onToast,
  transcriptRef,
}) {
  const fileInputRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);
  const [validationError, setValidationError] = useState("");

  const trimmed = transcript.trim();
  const wordCount = trimmed ? trimmed.split(/\s+/).length : 0;

  function validateAndSetFile(file) {
    if (!file) return;

    if (!isAllowedFile(file)) {
      const msg =
        "Unsupported file type. Use mp3, wav, m4a, mp4, mkv, webm, ogg or flac.";
      setValidationError(msg);
      onToast(msg, true);
      return;
    }

    if (file.size > MAX_FILE_SIZE_BYTES) {
      const msg = "File exceeds the 200 MB upload limit.";
      setValidationError(msg);
      onToast(msg, true);
      return;
    }

    setValidationError("");
    onFileChange(file);
    onToast(`Selected file: ${file.name}`);
  }

  function handleFileInput(e) {
    const file = e.target.files?.[0];
    if (file) validateAndSetFile(file);
  }

  function handleRemoveFile(e) {
    e.stopPropagation();
    onFileChange(null);

    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  }

  function handleDrop(e) {
    e.preventDefault();
    setIsDragging(false);

    const file = e.dataTransfer?.files?.[0];
    if (file) validateAndSetFile(file);
  }

  function handleSample() {
    const sample =
      mode === "lecture"
        ? SAMPLE_TRANSCRIPTS.lecture
        : SAMPLE_TRANSCRIPTS.meeting;

    onTranscriptChange(sample);
    setValidationError("");
    transcriptRef?.current?.focus();
  }

  function handleFormSubmit(e) {
    e.preventDefault();

    if (!mediaFile && !trimmed) {
      const msg =
        "Please upload an audio/video file or paste a transcript before generating.";
      setValidationError(msg);
      onToast("Please add a recording or transcript.", true);
      return;
    }

    setValidationError("");
    onSubmit();
  }

  return (
    <div className="space-y-6">
      {/* Welcome / Hero Section */}
      <section
        aria-labelledby="welcome-heading"
        className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-slate-900 sm:p-7"
      >
        <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl space-y-2">
            <h2
              id="welcome-heading"
              className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl dark:text-white"
            >
              Turn recordings into{" "}
              <span className="text-indigo-700 dark:text-violet-400">
                summaries and action items
              </span>
            </h2>

            <p className="text-sm leading-relaxed text-slate-600 sm:text-base dark:text-slate-300">
              Upload an audio or video recording, or paste a transcript to
              extract decisions, owners, deadlines, key concepts, and study
              tools—processed locally on your machine.
            </p>
          </div>

          <div className="grid grid-cols-3 gap-2.5 sm:gap-3 lg:shrink-0">
            <div className="rounded-xl border border-slate-200/80 bg-slate-50/80 px-3 py-2.5 dark:border-slate-800 dark:bg-slate-800/50">
              <Mic className="mb-1 h-4 w-4 text-indigo-700 dark:text-violet-400" />
              <div className="text-xs font-semibold text-slate-900 dark:text-white">
                Transcribe
              </div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400">
                Whisper Base
              </div>
            </div>

            <div className="rounded-xl border border-slate-200/80 bg-slate-50/80 px-3 py-2.5 dark:border-slate-800 dark:bg-slate-800/50">
              <CheckSquare className="mb-1 h-4 w-4 text-indigo-700 dark:text-violet-400" />
              <div className="text-xs font-semibold text-slate-900 dark:text-white">
                Extract
              </div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400">
                Actions &amp; quiz
              </div>
            </div>

            <div className="rounded-xl border border-slate-200/80 bg-slate-50/80 px-3 py-2.5 dark:border-slate-800 dark:bg-slate-800/50">
              <Download className="mb-1 h-4 w-4 text-indigo-700 dark:text-violet-400" />
              <div className="text-xs font-semibold text-slate-900 dark:text-white">
                Export
              </div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400">
                PDF, DOCX, ICS
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Main Processing Form */}
      <section
        aria-labelledby="form-heading"
        className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-slate-900 sm:p-7"
      >
        <div className="mb-6 flex items-start justify-between gap-4">
          <div>
            <h3
              id="form-heading"
              className="text-lg font-semibold text-slate-900 dark:text-white"
            >
              New summary
            </h3>
            <p className="mt-0.5 text-sm text-slate-500 dark:text-slate-400">
              Configure mode and date, then upload a recording or paste your
              transcript.
            </p>
          </div>
        </div>

        <form
          action="/process"
          method="post"
          encType="multipart/form-data"
          onSubmit={handleFormSubmit}
          className="space-y-6"
        >
          <input type="hidden" name="mode" value={mode} />

          {/* Step 1 & 2: Mode & Date */}
          <div className="grid gap-5 sm:grid-cols-2">
            <div>
              <label
                id="mode-label"
                className="mb-2 flex items-center gap-2 text-xs font-semibold tracking-wide text-slate-700 uppercase dark:text-slate-300"
              >
                <span className="flex h-5 w-5 items-center justify-center rounded-full bg-indigo-950 text-[11px] font-bold text-white dark:bg-indigo-600">
                  1
                </span>
                Mode
              </label>

              <div
                role="group"
                aria-labelledby="mode-label"
                className="grid grid-cols-2 gap-1.5 rounded-xl border border-slate-200 bg-slate-100/80 p-1 dark:border-slate-700 dark:bg-slate-800"
              >
                <button
                  type="button"
                  aria-pressed={mode === "meeting"}
                  onClick={() => onModeChange("meeting")}
                  className={`flex items-center justify-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold transition-all ${
                    mode === "meeting"
                      ? "bg-white text-indigo-950 shadow-xs dark:bg-slate-900 dark:text-white"
                      : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
                  }`}
                >
                  <Users className="h-4 w-4" />
                  Meeting
                </button>

                <button
                  type="button"
                  aria-pressed={mode === "lecture"}
                  onClick={() => onModeChange("lecture")}
                  className={`flex items-center justify-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold transition-all ${
                    mode === "lecture"
                      ? "bg-white text-indigo-950 shadow-xs dark:bg-slate-900 dark:text-white"
                      : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
                  }`}
                >
                  <GraduationCap className="h-4 w-4" />
                  Lecture
                </button>
              </div>
            </div>

            <div>
              <label
                htmlFor="meeting_date"
                className="mb-2 flex items-center gap-2 text-xs font-semibold tracking-wide text-slate-700 uppercase dark:text-slate-300"
              >
                <span className="flex h-5 w-5 items-center justify-center rounded-full bg-indigo-950 text-[11px] font-bold text-white dark:bg-indigo-600">
                  2
                </span>
                Date
              </label>

              <div className="relative">
                <Calendar className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  type="date"
                  id="meeting_date"
                  name="meeting_date"
                  value={meetingDate}
                  onChange={(e) => onDateChange(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pr-3.5 pl-10 text-sm font-medium text-slate-900 shadow-2xs transition-colors focus:border-violet-500 focus:ring-2 focus:ring-violet-500/20 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
                />
              </div>
            </div>
          </div>

          {/* Speaker Identification - Meeting Mode Only */}
          {mode === "meeting" && (
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-700 dark:bg-slate-800/50">
              <label className="flex cursor-pointer items-center gap-3">
                <input
                  type="checkbox"
                  checked={speakers}
                  onChange={(e) => onSpeakersChange(e.target.checked)}
                  className="h-4 w-4 accent-indigo-700"
                />

                <span className="text-sm font-semibold text-slate-800 dark:text-slate-100">
                  Enable Speaker Identification
                </span>
              </label>

              <p className="mt-1 ml-7 text-xs text-slate-500 dark:text-slate-400">
                Identify different speakers in your meeting recording.
              </p>

              {speakers && (
                <div className="mt-4 grid gap-4 sm:grid-cols-2">
                  <div>
                    <label
                      htmlFor="num_speakers"
                      className="mb-2 block text-xs font-semibold text-slate-700 dark:text-slate-300"
                    >
                      Number of speakers
                    </label>

                    <select
                      id="num_speakers"
                      value={numSpeakers}
                      onChange={(e) =>
                        onNumSpeakersChange(Number(e.target.value))
                      }
                      className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                    >
                      {Array.from({ length: 10 }, (_, i) => i + 1).map(
                        (number) => (
                          <option key={number} value={number}>
                            {number} {number === 1 ? "speaker" : "speakers"}
                          </option>
                        )
                      )}
                    </select>
                  </div>

                  <div>
                    <label
                      htmlFor="speaker_names"
                      className="mb-2 block text-xs font-semibold text-slate-700 dark:text-slate-300"
                    >
                      Custom speaker names (optional)
                    </label>

                    <input
                      id="speaker_names"
                      type="text"
                      value={speakerNames}
                      onChange={(e) =>
                        onSpeakerNamesChange(e.target.value)
                      }
                      placeholder="John, Sarah"
                      className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                    />

                    <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                      Enter names in speaker order, separated by commas.
                    </p>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Step 3: Audio / Video Dropzone */}
          <div>
            <label
              htmlFor="media_file"
              className="mb-2 flex items-center gap-2 text-xs font-semibold tracking-wide text-slate-700 uppercase dark:text-slate-300"
            >
              <span className="flex h-5 w-5 items-center justify-center rounded-full bg-indigo-950 text-[11px] font-bold text-white dark:bg-indigo-600">
                3
              </span>
              Audio or video recording
            </label>

            <div
              onDragOver={(e) => {
                e.preventDefault();
                setIsDragging(true);
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  fileInputRef.current?.click();
                }
              }}
              aria-describedby="upload-hint"
              className={`group relative cursor-pointer rounded-2xl border-2 border-dashed p-6 text-center transition-all ${
                isDragging
                  ? "border-violet-500 bg-violet-50/70 dark:border-violet-400 dark:bg-violet-950/30"
                  : mediaFile
                    ? "border-emerald-300 bg-emerald-50/40 dark:border-emerald-700/60 dark:bg-emerald-950/20"
                    : "border-slate-300 bg-slate-50/60 hover:border-indigo-400 hover:bg-indigo-50/30 dark:border-slate-700 dark:bg-slate-800/40 dark:hover:border-violet-500/60 dark:hover:bg-slate-800/70"
              }`}
            >
              <input
                ref={fileInputRef}
                type="file"
                id="media_file"
                name="media_file"
                accept={ALLOWED_EXTENSIONS.join(",")}
                onChange={handleFileInput}
                className="sr-only"
              />

              {!mediaFile ? (
                <div className="flex flex-col items-center gap-2">
                  <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-100 text-indigo-800 transition-transform group-hover:scale-105 dark:bg-indigo-950 dark:text-violet-300">
                    <UploadCloud className="h-5 w-5" />
                  </div>

                  <div className="text-sm font-semibold text-slate-800 dark:text-slate-100">
                    Drag &amp; drop a recording, or{" "}
                    <span className="text-violet-600 underline decoration-violet-300 underline-offset-2 dark:text-violet-400">
                      browse files
                    </span>
                  </div>

                  <p
                    id="upload-hint"
                    className="text-xs text-slate-500 dark:text-slate-400"
                  >
                    Accepted formats: MP3, WAV, M4A, MP4, MKV, WEBM, OGG,
                    FLAC · Max 200 MB
                  </p>
                </div>
              ) : (
                <div className="flex min-w-0 flex-col items-center justify-between gap-3 sm:flex-row sm:text-left">
                  <div className="flex min-w-0 items-center gap-3">
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-100 text-emerald-700 dark:bg-emerald-900/60 dark:text-emerald-300">
                      <FileAudio className="h-5 w-5" />
                    </div>

                    <div className="min-w-0">
                      <div className="truncate text-sm font-semibold text-slate-900 dark:text-white">
                        {mediaFile.name}
                      </div>

                      <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
                        <span>{formatFileSize(mediaFile.size)}</span>
                        <span>·</span>
                        <span className="font-medium text-emerald-700 dark:text-emerald-400">
                          Ready to upload
                        </span>
                      </div>
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={handleRemoveFile}
                    className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-2xs hover:border-red-300 hover:bg-red-50 hover:text-red-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:border-red-800 dark:hover:bg-red-950/60 dark:hover:text-red-300"
                  >
                    <X className="h-3.5 w-3.5" />
                    Remove file
                  </button>
                </div>
              )}
            </div>
          </div>

          {/* Divider */}
          <div className="relative flex items-center">
            <div className="grow border-t border-slate-200 dark:border-slate-800" />
            <span className="mx-3 shrink-0 text-xs font-medium tracking-wider text-slate-400 uppercase dark:text-slate-500">
              or paste a transcript
            </span>
            <div className="grow border-t border-slate-200 dark:border-slate-800" />
          </div>

          {/* Transcript Input */}
          <div>
            <div className="mb-2 flex items-center justify-between gap-3">
              <label
                htmlFor="transcript"
                className="text-xs font-semibold tracking-wide text-slate-700 uppercase dark:text-slate-300"
              >
                Transcript text
              </label>

              <button
                type="button"
                onClick={handleSample}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-indigo-800 transition-colors hover:border-indigo-300 hover:bg-indigo-50 dark:border-slate-700 dark:bg-slate-800 dark:text-violet-300 dark:hover:border-violet-500/50 dark:hover:bg-slate-700"
              >
                <Sparkles className="h-3.5 w-3.5" />
                Try a sample
              </button>
            </div>

            <textarea
              ref={transcriptRef}
              id="transcript"
              name="transcript"
              rows={5}
              value={transcript}
              onChange={(e) => {
                onTranscriptChange(e.target.value);
                if (e.target.value.trim()) setValidationError("");
              }}
              placeholder="John will send the report by next Friday. Sarah should review the slides by December 18th."
              className="w-full resize-y rounded-xl border border-slate-200 bg-white p-3.5 text-sm leading-relaxed text-slate-900 placeholder:text-slate-400 focus:border-violet-500 focus:ring-2 focus:ring-violet-500/20 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 dark:placeholder:text-slate-500"
            />

            <div className="mt-1.5 flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
              <span>
                {transcript.length} characters · {wordCount} words
              </span>

              {trimmed && mediaFile && (
                <span className="text-amber-600 dark:text-amber-400">
                  Note: Pasted transcript takes priority over uploaded file.
                </span>
              )}
            </div>
          </div>

          {/* Inline Validation Error */}
          {validationError && (
            <div
              role="alert"
              className="flex items-center gap-2.5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-medium text-red-800 dark:border-red-900/60 dark:bg-red-950/60 dark:text-red-200"
            >
              <AlertCircle className="h-4 w-4 shrink-0 text-red-600 dark:text-red-400" />
              <span>{validationError}</span>
            </div>
          )}

          {/* Submit & Processing Status */}
          <div className="flex flex-wrap items-center gap-4">
            <button
              type="submit"
              disabled={isProcessing}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-950 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition-all hover:bg-indigo-900 focus:ring-2 focus:ring-violet-500/40 focus:outline-none disabled:cursor-not-allowed disabled:opacity-60 dark:bg-indigo-600 dark:hover:bg-indigo-500"
            >
              {isProcessing ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Play className="h-4 w-4 fill-current" />
              )}

              <span>
                {isProcessing ? "Processing..." : "Generate summary"}
              </span>
            </button>

            {isProcessing && (
              <span
                role="status"
                aria-live="polite"
                className="text-sm font-medium text-slate-600 dark:text-slate-300"
              >
                {mediaFile && uploadProgress < 100
                  ? `Uploading (${uploadProgress}%)...`
                  : `${PROCESSING_STEPS[processingStep] || "Processing"}...`}
              </span>
            )}
          </div>

          {/* Processing Pipeline Indicator */}
          {isProcessing && (
            <div
              aria-live="polite"
              className="space-y-3 rounded-xl border border-indigo-100 bg-indigo-50/50 p-4 dark:border-indigo-900/50 dark:bg-indigo-950/30"
            >
              {mediaFile && (
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-indigo-100 dark:bg-indigo-950">
                  <div
                    className="h-full rounded-full bg-violet-600 transition-all duration-300"
                    style={{
                      width: `${Math.max(uploadProgress, 8)}%`,
                    }}
                  />
                </div>
              )}

              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                {PROCESSING_STEPS.map((label, idx) => {
                  const isDone = idx < processingStep;
                  const isActive = idx === processingStep;

                  return (
                    <div
                      key={label}
                      className={`flex items-center gap-2 rounded-lg px-2.5 py-1.5 text-xs font-medium ${
                        isDone
                          ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                          : isActive
                            ? "bg-white text-indigo-950 shadow-2xs dark:bg-slate-800 dark:text-white"
                            : "text-slate-400 dark:text-slate-500"
                      }`}
                    >
                      {isDone ? (
                        <Check className="h-3.5 w-3.5 shrink-0 text-emerald-600 dark:text-emerald-400" />
                      ) : isActive ? (
                        <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-violet-600 dark:text-violet-400" />
                      ) : (
                        <span className="h-2 w-2 shrink-0 rounded-full bg-slate-300 dark:bg-slate-600" />
                      )}

                      <span>{label}</span>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </form>
      </section>
    </div>
  );
}
