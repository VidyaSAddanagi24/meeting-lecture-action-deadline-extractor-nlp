# MeetLens

MeetLens is an intelligent meeting and lecture summarization web application powered by Flask, Whisper Speech-to-Text (STT), spaCy NLP, and dateparser. Running locally on CPU, MeetLens transcribes audio/video recordings into structured summaries, key decisions, key concepts, and action items with owners, resolved deadlines, and priority levels.

---

## Features

- **Dual-Mode Processing**:
  - **Meeting Mode**: Extracts key decisions and action items assigned to individuals with calculated deadlines and priority ratings.
  - **Lecture Mode**: Extracts key academic concepts and assignment/exam deadlines for students.
- **AI LLM & Hybrid Summarization**:
  - **Local Rules (spaCy)**: Fast, 100% offline rule-based extractive summarization and NER.
  - **Ollama Local LLM**: Run private, local open-source models (`llama3.2`, `mistral`) completely offline.
  - **Google Gemini & OpenAI Cloud AI**: Abstractive executive summaries and intelligent decision/action item extraction (`gemini-1.5-flash`, `gpt-4o-mini`).
  - **Graceful Auto-Fallback**: If cloud API quota or connectivity is interrupted, MeetLens automatically falls back to local rules without interrupting user workflow.
- **Whisper Speech-to-Text**: Converts spoken audio/video into timestamped transcripts.
- **Rule-Based & Entity Extraction**:
  - Named Entity Recognition (NER) for owner identification (`spaCy`).
  - Relative and absolute date resolution anchored to the meeting date (`dateparser`).
  - Heuristic urgency detection (keywords and proximity to deadline).
- **Interactive Action Items Table**: Edit tasks, owners, deadlines, and priorities directly from the browser with auto-saving.
- **Real Google Calendar Sync**:
  - 1-click OAuth 2.0 PKCE synchronization to your primary Google Calendar or a dedicated "MeetLens" calendar.
  - Deduplication via deterministic `meetlensId` private event properties.
  - Priority-based color-coding (High=Red, Medium=Yellow, Low=Green).
- **Multi-Format Export**:
  - PDF document with formatted sections (`fpdf2`).
  - Word document (`.docx` via `python-docx`).
  - Plain Text Summary (`.txt`).
  - iCalendar file (`.ics`) for one-click calendar import.

---

## Windows Setup

1. **Activate Virtual Environment**:
   ```powershell
   .venv\Scripts\activate
   ```

2. **Install Dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```

3. **Download spaCy English Model**:
   ```powershell
   python -m spacy download en_core_web_sm
   ```

4. **Install FFmpeg**:
   Ensure `ffmpeg` is installed and added to your system `PATH`:
   ```powershell
   ffmpeg -version
   ```

5. **Run the Flask Web Application**:
   ```powershell
   python app.py
   ```
   Open your browser and navigate to: [http://127.0.0.1:5000](http://127.0.0.1:5000)

---

## Evaluation

MeetLens includes benchmarking and evaluation suites for speech recognition and NLP extraction.

### 1. Automatic Speech Recognition (ASR) Benchmarking
Benchmark `faster-whisper` models (`tiny`, `base`, `small`) on CPU:
- **Prepare Data**:
  Place audio or video clips (e.g., `recording1.wav`, `sample.mp3`) into `data/asr_eval/`.
  In the same directory, provide an exact ground-truth reference text file with the same filename (e.g., `recording1.txt`, `sample.txt`).
- **Run Benchmark**:
  ```powershell
  python benchmark_asr.py
  ```
  CLI options:
  - `--dir data/asr_eval`: Target directory for evaluation pairs.
  - `--models tiny base small`: Models to benchmark.
  - `--beam 5`: Beam search size.
  - `--no-vad`: Disable Voice Activity Detection filter.
- **Outputs**:
  - `reports/asr_summary.csv`: Aggregated WER, CER, RTF (Real-Time Factor), model confidence, and load times.
  - `reports/asr_per_clip.csv`: Per-clip breakdown of substitutions, deletions, and insertions.
  - Console summary table and automated model recommendation based on lowest WER with RTF < 1.0.

### 2. NLP Extraction Evaluation
Evaluate action item extraction, owner identification, deadline resolution, and summarization against gold-standard annotated samples:
- **Run Evaluation**:
  ```powershell
  python eval_nlp.py data/nlp_gold.json
  ```
- **Metrics Computed**:
  - Task Detection Precision, Recall, and F1 Score (one-to-one fuzzy matching with SequenceMatcher >= 0.70).
  - Owner accuracy on matched tasks.
  - Exact-date deadline accuracy (including null matching).
  - Priority accuracy and a 3x3 Priority Confusion Matrix (`High`, `Medium`, `Low`).
  - ROUGE-1, ROUGE-2, and ROUGE-L F1 scores for extractive summaries.
- **Outputs**:
  - `reports/nlp_eval.md`: Comprehensive Markdown report with metric tables and missed/extra item diagnostics.
  - `reports/nlp_eval.csv`: Per-sample performance metrics.

---

## Tests

Run the test suite using `pytest`:
```powershell
pytest
```
The test suite verifies:
- Key decision detection.
- Owner entity extraction (`John`, `Sarah`, `Mike`).
- Relative date resolution ("tomorrow", "by Friday") and explicit calendar dates.
- Urgent keyword and deadline proximity priority categorization.
- Rejection of non-person sentences.
- Boundary conditions (empty inputs, zero-sentence summaries).
- Reusable fuzzy task matching and WER computation.

---

## Limitations

- **English Only**: STT and spaCy pipeline are currently configured for English (`en_core_web_sm`).
- **Rule-Based Extraction**: Action cues, assignment indicators, and priority detection rely on heuristics and grammatical patterns.
- **No Speaker Diarization**: Whisper transcribes continuous audio as a single stream; it cannot distinguish between different speakers in multi-party conversations.
- **Small Evaluation Gold Set**: The default `data/nlp_gold.json` contains demo samples intended for validation rather than large-scale statistical guarantees.

---

## Future Work

- **Speaker Diarization**: Integration with PyAnnote or Whisper diarization pipelines to automatically assign speech turns to identified speakers.
- **Multilingual & Hinglish Support**: Support code-switched audio and regional Indian languages.
- **Automated Alerts**: Email and Telegram reminder integration for tasks approaching deadlines.
- **Searchable Meeting History**: Vector database or SQLite persistent storage for searching past transcripts and action items.
- **Fully Offline Mode**: Pre-cached Whisper weights and offline web UI assets for air-gapped environments.
