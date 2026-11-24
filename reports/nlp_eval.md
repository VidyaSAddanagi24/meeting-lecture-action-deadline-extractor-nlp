# MeetLens NLP Evaluation Report

- **Gold Dataset:** `data\nlp_gold.json`
- **Evaluated Samples:** 3
- **Evaluation Timestamp:** 2026-11-24 20:59:46

## Overall Metrics

| Metric | Value | Details |
|---|---|---|
| **Task Precision** | `1.0000` | 7 / 7 predicted |
| **Task Recall** | `0.8750` | 7 / 8 gold |
| **Task F1 Score** | `0.9333` | Harmonic mean |
| **Owner Accuracy** | `1.0000` | 7 / 7 matched |
| **Deadline Accuracy** | `0.8571` | 6 / 7 matched |
| **Priority Accuracy** | `1.0000` | 7 / 7 matched |
| **ROUGE-1 F1** | `0.7059` | Summary unigram overlap |
| **ROUGE-2 F1** | `0.6122` | Summary bigram overlap |
| **ROUGE-L F1** | `0.7059` | Longest common subsequence |

## Priority Confusion Table

| Gold \ Predicted | High | Medium | Low |
|---|---|---|---|
| **High** | 3 | 0 | 0 |
| **Medium** | 0 | 3 | 0 |
| **Low** | 0 | 0 | 1 |

## Per-Sample Breakdown

| Sample ID | Title | Mode | Gold | Pred | Matched | Missed | Extra | ROUGE-1 | ROUGE-L |
|---|---|---|---|---|---|---|---|---|---|
| `sample_01` | Product Launch Meeting | meeting | 3 | 3 | 3 | 0 | 0 | 0.706 | 0.706 |
| `sample_02` | Database & Security Sync | meeting | 3 | 3 | 3 | 0 | 0 | N/A | N/A |
| `sample_03` | Neural Networks Lecture | lecture | 2 | 1 | 1 | 1 | 0 | N/A | N/A |

## Extraction Diagnostics (Missed & Extra Items)

### sample_01: Product Launch Meeting
- *No missed items.*
- *No extra items.*

### sample_02: Database & Security Sync
- *No missed items.*
- *No extra items.*

### sample_03: Neural Networks Lecture
**Missed Gold Items:**
- `Please prepare for the mid-term quiz next Monday.` (Owner: Students, Deadline: 2026-11-23, Priority: Medium)
- *No extra items.*

