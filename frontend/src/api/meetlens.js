export const ALLOWED_EXTENSIONS = [
  ".mp3",
  ".wav",
  ".m4a",
  ".mp4",
  ".mkv",
  ".webm",
  ".ogg",
  ".flac",
];

export const AUDIO_EXTENSIONS = new Set(["mp3", "wav", "m4a", "ogg", "flac"]);

export const MAX_FILE_SIZE_BYTES = 200 * 1024 * 1024; // Matches Flask MAX_CONTENT_LENGTH (200 MB)

export const SAMPLE_TRANSCRIPTS = {
  meeting:
    "We decided to launch the beta release on Friday. John will send the updated QA report by tomorrow. Sarah should review the onboarding slides by December 18th. Mike will set up the staging server next week.",
  lecture:
    "Today we cover tokenization and lemmatization in natural language processing. Tokenization splits raw text into smaller units called tokens. Lemmatization reduces words to their dictionary base form. Students must submit Assignment 1 by next Friday.",
};

export function getInitialState() {
  const el = document.getElementById("initial-state");
  if (!el) return null;
  const raw = (el.textContent || "").trim();
  if (!raw || raw.startsWith("{{")) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

export function getTodayDateString() {
  const now = new Date();
  now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
  return now.toISOString().slice(0, 10);
}

export function formatFileSize(bytes) {
  if (!Number.isFinite(bytes) || bytes < 0) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function isAllowedFile(file) {
  if (!file || !file.name) return false;
  const dotIdx = file.name.lastIndexOf(".");
  if (dotIdx === -1) return false;
  const ext = file.name.slice(dotIdx).toLowerCase();
  return ALLOWED_EXTENSIONS.includes(ext);
}

export function isAudioFile(filename) {
  if (!filename) return true;
  const ext = filename.split(".").pop()?.toLowerCase() || "";
  return AUDIO_EXTENSIONS.has(ext);
}

export function getExportUrl(kind) {
  return `/export/${kind}`;
}

export function getMediaUrl(filename) {
  return `/media/${encodeURIComponent(filename)}`;
}

export async function getHistory(search = "", mode = "") {
  const params = new URLSearchParams();

  if (search) params.set("search", search);
  if (mode) params.set("mode", mode);

  const response = await fetch(`/api/history?${params}`);

  if (!response.ok) {
    throw new Error("Failed to load search history.");
  }

  return response.json();
}

export async function openHistory(id) {
  const response = await fetch(`/api/history/${id}`);

  if (!response.ok) {
    throw new Error("Failed to open this report.");
  }

  return response.json();
}

export async function deleteHistory(id) {
  const response = await fetch(`/api/history/${id}`, {
    method: "DELETE",
  });

  if (!response.ok) {
    throw new Error("Failed to delete this report.");
  }

  return response.json();
}

export async function clearHistory() {
  const response = await fetch("/api/history", {
    method: "DELETE",
  });

  if (!response.ok) {
    throw new Error("Failed to clear history.");
  }

  return response.json();
}

/**
 * Submit recording or transcript to the existing Flask POST /process route.
 * Uses XMLHttpRequest to track real upload progress and parses the updated
 * #initial-state embedded in the redirected GET / response.
 */


export function submitProcessForm({
  mode,
  meetingDate,
  transcript,
  mediaFile,
  speakers,
  numSpeakers,
  speakerNames,
  onUploadProgress,
}) {
  return new Promise((resolve, reject) => {
    const formData = new FormData();
    formData.append("mode", mode === "lecture" ? "lecture" : "meeting");

    if (meetingDate) {
      formData.append("meeting_date", meetingDate);
    }

    formData.append("transcript", transcript || "");

    if (mediaFile) {
      formData.append("media_file", mediaFile);
    }

    if (mode === "meeting") {
      formData.append("speakers", speakers ? "1" : "0");

      if (speakers) {
        formData.append("num_speakers", String(numSpeakers || 2));

        if (speakerNames?.trim()) {
          formData.append("speaker_names", speakerNames.trim());
        }
      }
    }

    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/process", true);

    if (xhr.upload && typeof onUploadProgress === "function") {
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable) {
          onUploadProgress(Math.round((event.loaded / event.total) * 100));
        }
      };
    }

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 400) {
        try {
          const doc = new DOMParser().parseFromString(
            xhr.responseText,
            "text/html"
          );
          const stateEl = doc.getElementById("initial-state");

          if (stateEl && stateEl.textContent) {
            const raw = stateEl.textContent.trim();

            if (raw && !raw.startsWith("{{")) {
              resolve(JSON.parse(raw));
              return;
            }
          }
        } catch {
          // Fallback to full reload if HTML parsing fails
        }

        window.location.href = "/";
        resolve(null);
      } else if (xhr.status === 413) {
        reject(new Error("File exceeds the 200 MB server upload limit."));
      } else {
        reject(
          new Error(
            `Server returned status ${xhr.status}. Please try again.`
          )
        );
      }
    };

    xhr.onerror = () => {
      reject(
        new Error(
          "Network error while contacting the Flask backend. Ensure python app.py is running."
        )
      );
    };

    xhr.send(formData);
  });
}
