# NLP evaluation

Samples: 3   Match threshold: 0.7

## Action items

| Metric | Value |
|---|---|
| Precision | 1.000 |
| Recall | 0.875 |
| F1 | 0.933 |
| Owner accuracy (matched items) | 1.000 |
| Deadline accuracy (exact date) | 0.857 |
| Priority accuracy | 1.000 |

### Priority confusion (gold to predicted)

| Gold | Predicted | Count |
|---|---|---|
| High | High | 3 |
| Low | Low | 1 |
| Medium | Medium | 3 |

## Summaries (ROUGE F1, mean)

| Metric | Score |
|---|---|
| rouge1 | 0.533 |
| rouge2 | 0.372 |
| rougeL | 0.533 |

## Missed and extra items

```
sample_01: matched 3, missed 0, extra 0
sample_02: matched 3, missed 0, extra 0
sample_03: matched 1, missed 1, extra 0
    MISSED: Students: Please prepare for the mid-term quiz next Monday.
```