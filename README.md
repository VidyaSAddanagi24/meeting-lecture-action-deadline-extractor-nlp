# MeetLens – AI-Based Meeting and Lecture Summarizer

MeetLens is an AI-powered application that converts meeting recordings, lecture audio, and text transcripts into structured summaries. It uses speech recognition, natural language processing, machine learning, and speaker diarization to identify important discussions, decisions, action items, deadlines, and speaker contributions.

The application provides separate Meeting and Lecture modes to help users manage discussions, understand lectures, and organize important information.

**MeetLens is designed for fully offline processing.** Its core AI functionalities use locally downloaded models and locally executed processing pipelines, allowing users to process recordings and generate results without depending on cloud-based AI services or external APIs.

## Features

### 1. Meeting and Lecture Modes

**Meeting Mode**
- Generates meeting summaries.
- Identifies important discussion points.
- Extracts decisions and action items.
- Identifies task owners when speaker information is available.
- Detects deadlines and priorities.

**Lecture Mode**
- Generates structured lecture summaries.
- Extracts important concepts and key points.
- Identifies relevant deadlines.
- Organizes lecture information for easier revision.

### 2. Audio Transcription

- Converts audio recordings into text using Faster-Whisper.
- Supports timestamped transcription.
- Supports different Whisper model sizes, including Base and Small.
- Supports multilingual audio transcription depending on the selected model.
- Performs transcription locally without requiring cloud-based speech recognition services.

### 3. Speaker Identification and Diarization

- Identifies different speakers in meeting recordings using Pyannote Audio.
- Supports specifying the expected number of speakers.
- Allows users to provide custom speaker names.
- Organizes transcript segments by speaker.
- Helps associate action items with the corresponding speakers.
- Runs speaker diarization locally using downloaded models.

### 4. AI-Powered Summarization

- Generates structured summaries from transcripts.
- Extracts important discussion points.
- Identifies decisions and key concepts.
- Supports local summarization and processing options.
- Keeps core summarization workflows independent of external cloud AI services.

### 5. Action Item Extraction

- Identifies tasks, requests, and commitments.
- Detects action items using rule-based NLP and a trained machine learning classifier.
- Identifies task owners when speaker information is available.
- Extracts deadlines using date and time expressions.
- Supports priority identification.
- Uses locally stored models for action-item classification.

### 6. Searchable Meeting History

- Maintains meeting information for future reference.
- Supports searching and retrieving previously processed meeting information.
- Organizes meeting summaries, transcripts, decisions, and action items for easier access.
- Supports persistent storage and retrieval using the configured database approach, such as SQLite or vector-based storage.

### 7. Evaluation and Performance Analysis

MeetLens includes evaluation workflows for measuring the performance of its major components.

**ASR Evaluation**
- Evaluates speech-to-text transcription.
- Compares Whisper model performance.
- Generates per-clip and summary evaluation reports.

Files:
- `benchmark_asr.py`
- `compare_whisper.py`
- `reports/asr_per_clip.csv`
- `reports/asr_summary.csv`
- `reports/asr_summary.md`

**NLP Evaluation**
- Evaluates action-item extraction.
- Compares rule-based extraction with the trained classifier.
- Uses real and synthetic datasets.
- Generates classification evaluation reports.

Files:
- `eval_nlp.py`
- `compare_rules_vs_model.py`
- `train_classifier.py`
- `reports/nlp_eval.csv`
- `reports/nlp_eval.md`
- `reports/classifier_report.txt`

**Speaker Diarization Evaluation**
- Tests speaker segmentation and speaker assignment.
- Uses audio recordings to evaluate speaker identification performance.

Files:
- `test_diarization.py`
- `diarize.py`

### 8. Fully Offline Processing and Model Optimization

MeetLens is designed to perform its core AI processing locally without requiring an active internet connection after the required models and dependencies have been downloaded.

- Supports local speech recognition using Faster-Whisper models.
- Supports local speaker diarization using Pyannote models.
- Uses a locally trained action-item classification model.
- Performs NLP and transcript processing locally.
- Supports local summarization workflows.
- Reduces dependence on external APIs and cloud-based AI services.
- Provides different model sizes to balance processing speed and accuracy.
- Keeps audio and transcript processing on the local machine for supported workflows.

**Offline capability:** Once setup and model downloads are complete, the supported core processing workflows can run without an internet connection.

### 9. Export Options

Processed results can be exported in different formats:

- TXT
- PDF
- DOCX
- ICS calendar format

### 10. Additional Integrations

- Google Calendar integration for scheduling extracted tasks.
- Available LLM integrations for enhanced summarization.
- Swagger UI for API documentation.

Optional external integrations may require an internet connection. They are separate from the core offline processing pipeline.

## Technology Stack

| Component | Technologies |
|---|---|
| Backend | Python, Flask |
| Frontend | React, Vite |
| Styling | Tailwind CSS |
| Speech Recognition | Faster-Whisper |
| Speaker Diarization | Pyannote Audio |
| NLP | spaCy, dateparser |
| Machine Learning | Scikit-learn |
| Classifier Storage | Joblib |
| Database / Retrieval | SQLite or vector database, depending on configuration |
| API Documentation | Flasgger, Swagger UI |
| Audio Processing | FFmpeg |
| Version Control | Git, GitHub |

## Project Structure

```text
miniproject/
│
├── app.py
├── calendar_google.py
├── llm_summarizer.py
├── diarize.py
│
├── benchmark_asr.py
├── compare_whisper.py
├── eval_nlp.py
├── compare_rules_vs_model.py
├── train_classifier.py
├── clf_text.py
│
├── check_data.py
├── make_seed_data.py
├── prepare_labels.py
├── study.py
│
├── download_models.py
├── download_diarization.py
├── status_check.py
├── test_diarization.py
├── test_hf.py
├── make_tts_clips.py
│
├── data/
│   ├── asr_eval/
│   ├── chatgpt/
│   │   ├── batch_1.txt
│   │   └── import_chagtpt.py
│   ├── raw_text/
│   ├── labeling_examples.csv
│   ├── nlp_gold.json
│   ├── test_real.csv
│   ├── to_label.csv
│   ├── train_real.csv
│   └── train_synthetic.csv
│
├── models/
│   ├── faster-whisper-base/
│   ├── faster-whisper-small/
│   └── action_clf.joblib
│
├── reports/
│   ├── asr_per_clip.csv
│   ├── asr_summary.csv
│   ├── asr_summary.md
│   ├── classifier_report.txt
│   ├── model_comparison.md
│   ├── nlp_eval.csv
│   └── nlp_eval.md
│
├── frontend/
├── static/
│   └── assets/
├── templates/
│   └── index.html
├── tests/
├── uploads/
│
├── requirements.txt
├── requirements_diarization.txt
├── pytest.ini
├── transcript_base.txt
├── transcript_small.txt
├── .env.example
├── .gitignore
└── README.md
```

## Installation and Setup

### 1. Clone the Repository

```bash
git clone <your-repository-url>
cd miniproject
```

### 2. Create a Virtual Environment

```powershell
python -m venv .venv
```

Activate it:

```powershell
.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```powershell
pip install -r requirements.txt
```

For additional speaker diarization dependencies, if required:

```powershell
pip install -r requirements_diarization.txt
```

### 4. Install the spaCy Model

```powershell
python -m spacy download en_core_web_sm
```

### 5. Install and Configure FFmpeg

Install FFmpeg and add its `bin` directory to the system PATH.

Verify:

```powershell
ffmpeg -version
```

### 6. Configure Environment Variables

Create a `.env` file using `.env.example` as a reference.

For Pyannote:
- Configure a Hugging Face access token for the initial model download.
- Accept the required model terms.
- Keep access tokens private.

Never upload `.env` or API credentials to GitHub.

### 7. Download Required Models

Download the required Faster-Whisper models:

```powershell
python download_models.py
```

Download diarization models if required:

```powershell
python download_diarization.py
```

The initial setup requires an internet connection to install dependencies and download models. Once the required files are available locally, supported core processing can run offline.

### 8. Build the Frontend

```powershell
cd frontend
npm install
npm run build
cd ..
```

### 9. Run the Application

```powershell
python app.py
```

Open the application:

```text
http://127.0.0.1:5000
```

## How to Use MeetLens

1. Open MeetLens in your browser.
2. Select Meeting Mode or Lecture Mode.
3. Upload an audio recording or provide a transcript.
4. For meetings, enable speaker identification if required.
5. Select the expected number of speakers.
6. Enter custom speaker names if needed.
7. Start processing.
8. Review the generated transcript and summary.
9. Check extracted decisions, action items, owners, and deadlines.
10. Access previous meeting information through the history feature, where configured.
11. Export the results in your preferred format.

## Evaluation and Testing

### ASR Benchmark

```powershell
python benchmark_asr.py
```

### Whisper Model Comparison

```powershell
python compare_whisper.py
```

### NLP Evaluation

```powershell
python eval_nlp.py
```

### Rule-Based and Classifier Comparison

```powershell
python compare_rules_vs_model.py
```

### Speaker Diarization Test

```powershell
python test_diarization.py "uploads\57000933_two_person_meeting_1.wav"
```

### Automated Tests

```powershell
pytest
```

Evaluation outputs are available in the `reports/` directory.

## Limitations

- NLP-based action-item extraction and deadline detection are primarily designed for English.
- Multilingual transcription does not automatically guarantee multilingual NLP processing.
- Speaker diarization accuracy depends on recording quality, background noise, and overlapping speech.
- Custom speaker names are labels provided by users and do not verify real-world identities.
- Offline processing performance depends on available CPU, GPU, memory, and model size.
- Search and history functionality depends on the configured storage implementation.
- Initial installation, dependency setup, and model downloads require internet access.
- Optional external integrations, including online calendar or cloud-based LLM services, require connectivity.

## Future Enhancements

- Improved multilingual NLP support for Kannada, Hindi, and Hinglish.
- More advanced action-item ownership and responsibility detection.
- Notifications and reminders for pending tasks.
- Enhanced visualization of meeting insights and speaker contributions.
- Improved user experience and interface customization.

## Objective

The objective of MeetLens is to simplify meeting and lecture management by combining speech recognition, speaker diarization, natural language processing, machine learning, searchable meeting information, and AI-powered summarization in a single application.

**MeetLens aims to provide a privacy-conscious, locally processed meeting and lecture management solution that can perform its core AI workflows without depending on cloud-based services.**