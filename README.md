# AI-Based Meeting and Lecture Summarization with Automated Action-Item and Deadline Extraction Using NLP

A mini project that takes meeting/lecture audio, transcribes it, generates a summary, and automatically extracts action items with owners and deadlines — displayed through a simple web interface.

## Overview

This project is split into three core modules:

1. **Speech Processing** – Converts audio/video recordings into clean text using ASR (Whisper)
2. **Summarization** – Generates a concise summary of the transcript using NLP
3. **Action Item & Deadline Extraction** – Identifies tasks, owners, and deadlines from the transcript and displays results via a Flask web app

## Team

| Module | Owner |
|---|---|
| Speech Processing & Transcription | Person A |
| Summarization | Person B |
| Action Item Extraction + Integration/UI | Person C |

## Tech Stack

- **Speech-to-Text:** OpenAI Whisper
- **Summarization:** Pretrained transformer model / LLM prompting
- **NLP (Action Items):** spaCy (NER) + dateparser
- **Web App:** Flask
- **Language:** Python 3

