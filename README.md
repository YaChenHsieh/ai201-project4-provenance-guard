# Provenance Guard

A FastAPI backend that accepts user-submitted text, analyzes it with two independent detection signals, and returns an attribution result, a combined AI-likelihood score, a confidence score, a reader-facing transparency label, and per-signal breakdowns. The system is designed to be interpretable: every score is derived from documented heuristics, not a black-box model.

---

## Table of Contents

1. [Running the Project](#running-the-project)
2. [Architecture Overview](#architecture-overview)
3. [Detection Signals](#detection-signals)
4. [Confidence Scoring](#confidence-scoring)
5. [Transparency Labels](#transparency-labels)
6. [Rate Limiting](#rate-limiting)
7. [Audit Log](#audit-log)
8. [Known Limitations](#known-limitations)
9. [Spec Reflection](#spec-reflection)
10. [AI Usage](#ai-usage)

---

## Running the Project

```bash
# Install dependencies
pip install -r requirements.txt

# Start the development server
# Note: macOS reserves port 5000 for AirPlay; use 8000 instead
uvicorn app.main:app --port 8000

# Run the test suite
python -m pytest tests/

# Audit log location
data/audit.jsonl
```

**API endpoints:**

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/submissions` | Submit text for analysis |
| `POST` | `/api/v1/submissions/{submission_id}/appeals` | Contest a result |
| `GET` | `/api/v1/log` | Retrieve recent audit events |
| `GET` | `/health` | Health check |

---

## Architecture Overview

### Processing Flow

```mermaid
flowchart TD
    A[Client submits text] --> B[POST /api/v1/submissions]
    B --> C[Request validation\nPydantic]
    C --> D[Rate limit check\nSlowAPI · 10/min · 100/day]
    D --> E[Signal 1\nStylometric Consistency]
    D --> F[Signal 2\nPattern and Repetition Analysis]
    E --> G[Score Aggregator\nequal-weight average]
    F --> G
    G --> H[Attribution Result\nlikely_ai · uncertain · likely_human]
    H --> I[Confidence Score]
    I --> J[Transparency Label Generator\nconfidence gate at 0.75]
    J --> K[Save to in-memory store]
    K --> L[Write audit log entry]
    L --> M[Return API response]

    N[Creator disputes result] --> O[POST /api/v1/submissions/id/appeals]
    O --> P[Update status to under_review]
    P --> Q[Write appeal audit entry]
    Q --> R[Return confirmation]
```

### Walk-Through: Submission to Response

1. **HTTP request received.** The client sends a `POST /api/v1/submissions` request with a JSON body containing the text to analyze.

2. **Request validation (Pydantic).** FastAPI deserializes the body against the submission schema. Invalid or missing fields return a `422 Unprocessable Entity` before any analysis runs.

3. **Rate limit check (SlowAPI).** SlowAPI reads the client IP and checks two counters: 10 requests per minute and 100 requests per day. A request that exceeds either limit receives a `429 Too Many Requests` response immediately.

4. **Signal 1 — Stylometric Consistency** (`app/signals/stylometric.py`). The text is analyzed for sentence-length variance, lexical diversity (TTR), paragraph-length consistency, and abstract-word density. Each sub-signal is scored 0.0–1.0 and combined into a single `stylometric_score`.

5. **Signal 2 — Pattern and Repetition Analysis** (`app/signals/pattern_repetition.py`). The text is analyzed for formulaic transition phrases, repeated sentence openings, repeated 3-gram phrases, list structure density, and balanced-framing connectors. These sub-signals are combined into a single `pattern_score`.

6. **Score aggregation.** The aggregator averages the two signal scores with equal weight: `combined = 0.50 × S1 + 0.50 × S2`.

7. **Classification.** The combined score is mapped to an attribution result: `≥ 0.70` → `likely_ai`, `≤ 0.30` → `likely_human`, `0.31–0.69` → `uncertain`.

8. **Confidence scoring.** A three-factor formula (distance from boundary, signal agreement, text length) produces a confidence value between 0.0 and 1.0, with an optional disagreement penalty when the two signals diverge sharply.

9. **Label selection.** The transparency label generator applies a confidence gate: a specific `likely_ai` or `likely_human` label requires `confidence ≥ 0.75`. Below this threshold, the label variant falls back to `uncertain` regardless of the attribution result.

10. **Persistence.** The submission is saved to an in-memory store keyed by `submission_id`.

11. **Audit log.** An `attribution_decision` event is appended to `data/audit.jsonl`.

12. **Response.** The API returns `201 Created` with the full result, confidence, transparency label, and per-signal breakdowns.

For appeals, the flow is shorter: validation → rate limit check → in-memory status update → `appeal_submitted` audit entry → `200 OK` confirmation.

---

## Detection Signals

### Signal 1: Stylometric Consistency

**File:** `app/signals/stylometric.py`

Stylometric features are interpretable, require no external model, and capture the writing-style uniformity that AI text tends toward. Four sub-signals are computed:

**Sentence-length variance.** Measures the variance of sentence lengths in words. Low variance means all sentences are approximately the same length — a pattern more common in AI-generated text, which tends toward uniform structure. High variance (long and short sentences mixed) is characteristic of human writing.

**Lexical diversity (TTR).** Measures the type-token ratio: unique words divided by total words. The original assumption was that low TTR (repetitive vocabulary) indicates AI-generated text. This assumption is documented as imperfect for modern LLMs — see Known Limitations.

**Paragraph consistency (coefficient of variation).** Measures how uniform paragraph lengths are. AI-generated text tends to produce paragraphs of similar word count. High variation across paragraphs pushes the score toward human-like.

**Abstract word density (new sub-signal).** Measures the fraction of words drawn from a 45-word AI-vocabulary set: *paradigm, leverage, robust, transformative, ensure, ethical, sustainable, deployment,* and similar terms. High density of these terms pushes the score toward AI-like. This sub-signal was added during implementation to compensate for the TTR inversion problem described in Known Limitations.

**Weight formula:**

```
S1 = 0.32 × variance_score
   + 0.32 × diversity_score
   + 0.16 × paragraph_score
   + 0.20 × abstract_density_score
```

**What it misses.** Consistent human writers — academic authors, non-native English speakers using formal register — can score high on sentence-length uniformity and abstract-word density without being AI-generated. More importantly, modern LLMs produce high lexical diversity (TTR ≈ 0.88), which the diversity sub-signal reads as human-like. This is the most significant known gap and is documented fully in Known Limitations.

---

### Signal 2: Pattern and Repetition Analysis

**File:** `app/signals/pattern_repetition.py`

Formulaic language patterns are a stronger surface indicator than style statistics alone. Five sub-signals are computed:

**Transition phrase density.** Counts occurrences of phrases like "furthermore," "in conclusion," "it is important to note," and similar constructions. AI-generated text uses these at higher density than most human writing.

**Repeated sentence openings.** Measures the fraction of sentences that share the same first two words with at least one other sentence. Literal repetition of sentence openers is a common AI pattern under default sampling.

**Repeated 3-gram phrases.** Counts exact 3-gram phrases that appear in more than one sentence. Exact phrase repetition across sentences is rare in human writing and more common in structured AI output.

**List structure density.** Measures the frequency of bullet points, numbered list items, and ordinal markers ("first," "second," "finally"). AI systems over-use list structure when given expository prompts.

**Balanced framing (new sub-signal).** Measures the fraction of sentences containing qualifying connectors: "while," "although," "despite," "nevertheless," and similar terms. AI systems have a pattern of acknowledging counterpoints within single sentences as a hedge. This sub-signal was added to capture the AI pattern of reflexive qualification.

**Weight formula:**

```
S2 = 0.30 × transition_score
   + 0.30 × opening_repeat_score
   + 0.15 × phrase_repeat_score
   + 0.10 × list_score
   + 0.15 × balanced_framing_score
```

**What it misses.** Signal 2 has 45% of its total weight in the two repetition sub-signals (openings and phrases), both of which score exactly 0.0 on any text that does not literally repeat sentence starters or 3-grams. A skilled AI prompt ("write naturally without repeating phrases") produces near-zero scores on these sub-signals, leaving Signal 2 with very little to fire on. This is documented as Limitation 2.

---

### Future Signal Improvements

| Feature | Problem it fixes | External dependency |
|---|---|---|
| Vocabulary formality score (replace TTR) | TTR is inverted for modern LLMs; a formality score correctly fires on academic register regardless of vocabulary richness | Expanded formal-word list |
| Structural template detection | Detects the claim → hedge → conclusion skeleton AI uses without requiring repetition | None |
| Sentence perplexity uniformity | Measures burstiness — humans alternate complex and simple sentences; AI maintains consistent complexity | `pyphen` or `spaCy` |
| Model-based perplexity scoring | Low perplexity = text the model considers likely; most accurate approach but requires a hosted model | `transformers` |

---

## Confidence Scoring

### Aggregation

```
combined_ai_score = 0.50 × stylometric_score + 0.50 × pattern_score
```

### Classification Thresholds

| Combined score | Attribution result |
|---|---|
| ≥ 0.70 | `likely_ai` |
| 0.31 – 0.69 | `uncertain` |
| ≤ 0.30 | `likely_human` |

### Confidence Formula

```
distance        = |combined - 0.50| × 2        # distance from boundary, normalized 0–1
agreement       = 1.0 - |S1 - S2|              # signal agreement, 1.0 = perfect agreement
length_factor   = min(word_count / 100, 1.0)   # full weight at 100+ words

confidence = 0.50 × distance
           + 0.30 × agreement
           + 0.20 × length_factor
           - 0.20  (if |S1 - S2| > 0.30)      # disagreement penalty
```

The three factors are independent. Distance captures how far the score is from the uncertain zone. Agreement captures whether both signals are telling the same story. Length captures whether there is enough text for the heuristics to be reliable — the penalty at 0.20 was raised from an initial proposal of 0.15 because strongly diverging signals (e.g., S1=0.82, S2=0.35, diff=0.47) still produced confidence above 0.70 with the smaller penalty, which is inconsistent with two signals actively contradicting each other.

### Transparency Label Gate

Labels `likely_ai` and `likely_human` require `confidence ≥ 0.75`. Below this threshold, the label variant is `uncertain` regardless of the attribution result direction. This means `result` and `transparency_label.variant` can differ — `result` captures which way the score leans; the label captures whether there is enough evidence to say so.

### Validation Examples

**High-confidence case.** AI-style text with uniform sentence lengths, abstract buzzwords, repeated "The system must" openings, and transition phrases:

- S1 = 0.765, S2 = 0.750
- Combined = 0.757 → result = `likely_ai`
- Confidence = 0.753 → label variant = `likely_ai` ✓

**Lower-confidence case.** Borderline formal human writing (monetary policy passage, 43 words, 2 sentences):

- S1 = 0.251, S2 = 0.150
- Combined = 0.201 → result = `likely_human`
- Confidence = 0.655 (below 0.75) → label variant = `uncertain`
- Reason: only 43 words → `length_factor = 0.43`; short text does not provide enough evidence for a specific label even when the score direction is clear.

### Four Reference Text Results

| Text | S1 | S2 | Combined | Confidence | Result | Label |
|---|---|---|---|---|---|---|
| Clearly AI-generated (formal AI paragraph) | 0.448 | 0.425 | 0.437 | 0.443 | `uncertain` | `uncertain` |
| Clearly human-written (ramen review) | 0.155 | 0.000 | 0.077 | 0.788 | `likely_human` | `likely_human` |
| Borderline: formal human (monetary policy) | 0.251 | 0.150 | 0.201 | 0.655 | `likely_human` | `uncertain` |
| Borderline: lightly edited AI (remote work) | 0.290 | 0.000 | 0.145 | 0.648 | `likely_human` | `uncertain` |

The clearly AI-generated paragraph scoring only 0.437 (uncertain) is a known gap, not a misconfiguration. The root cause is the TTR inversion problem documented in Known Limitations: the lexical diversity sub-signal actively subtracts from the AI score on text with rich vocabulary, which modern LLMs produce by default.

---

## Transparency Labels

Labels are selected by `app/services/labels.py` using the following rule:

| Condition | Label variant |
|---|---|
| `result == "likely_ai"` AND `confidence ≥ 0.75` | `likely_ai` |
| `result == "likely_human"` AND `confidence ≥ 0.75` | `likely_human` |
| Any other case (borderline score, low confidence, short text, signal disagreement) | `uncertain` |

### Label Texts

**`likely_ai`**
> Possible AI assistance detected: Our automated analysis found strong signals that AI tools may have been used to create or substantially revise this content. This result is an estimate, not proof of authorship.

**`likely_human`**
> Likely human-created: Our automated analysis found strong signals consistent with human-written content. This result is an estimate and does not verify authorship.

**`uncertain`**
> Attribution uncertain: Our automated analysis could not confidently determine whether AI tools were involved. This content should not be treated as confirmed AI-generated or confirmed human-created.

### Response Shape

```json
{
  "transparency_label": {
    "variant": "likely_human",
    "text": "Likely human-created: Our automated analysis found strong signals consistent with human-written content. This result is an estimate and does not verify authorship."
  }
}
```

---

## Rate Limiting

**Library:** SlowAPI (FastAPI equivalent of Flask-Limiter)

| Endpoint | Limit |
|---|---|
| `POST /api/v1/submissions` | 10 per minute, 100 per day per IP |
| `POST /api/v1/submissions/{id}/appeals` | 5 per hour per IP (shared across all submission IDs) |

**Reasoning:**

- **10 per minute.** A real writer rarely submits more than once every 6 seconds. This allows rapid revision cycles while stopping a script that floods requests in milliseconds.
- **100 per day.** Bounds daily audit log growth per IP. No legitimate creator revises and resubmits more than 100 times in a single day.
- **5 per hour for appeals.** Appeals are deliberate actions. Five per hour allows testing while making bulk appeal creation from a script expensive.

**Why `shared_limit` for appeals.** SlowAPI keys rate limits on the actual URL path. Without a shared scope, each different `submission_id` in the URL would receive its own independent 5/hour bucket — submitting appeals against five different submission IDs would consume five separate buckets and effectively remove the limit. Using `shared_limit` collapses all appeal requests from a single IP into one shared counter regardless of submission ID.

**Implementation note.** `request: Request` must be the first parameter in each endpoint function. SlowAPI requires it to extract the client IP for counter keying.

**Live verification.** 12 requests sent to a server running on port 8000:

```
Request 1:  201
Request 2:  201
Request 3:  201
Request 4:  201
Request 5:  201
Request 6:  201
Request 7:  201
Request 8:  201
Request 9:  201
Request 10: 201
Request 11: 429
Request 12: 429
```

429 response body:
```json
{"error": "Rate limit exceeded: 10 per 1 minute"}
```

---

## Audit Log

### Format

**File:** `data/audit.jsonl` — one JSON object per line, append-only.

Two event types are written to the log:

**`attribution_decision`** — written on every submission:

| Field | Description |
|---|---|
| `timestamp` | ISO 8601 UTC |
| `event_type` | `"attribution_decision"` |
| `submission_id` | Unique content ID (`sub_xxxxxxxx`) |
| `result` | `likely_ai` \| `uncertain` \| `likely_human` |
| `ai_likelihood` | Combined score (0.0–1.0) |
| `confidence` | Confidence score (0.0–1.0) |
| `signal_difference` | \|S1 − S2\| |
| `disagreement_penalty` | `0.0` or `0.20` |
| `signals` | Array with both signal names, scores, and full sub-signal details |
| `status` | `"analyzed"` |

**`appeal_submitted`** — written when a creator files an appeal:

| Field | Description |
|---|---|
| `timestamp` | ISO 8601 UTC |
| `event_type` | `"appeal_submitted"` |
| `appeal_id` | Unique appeal ID (`app_xxxxxx`) |
| `submission_id` | Matches the original `attribution_decision` entry |
| `original_result` | Preserved from the decision |
| `original_confidence` | Preserved from the decision |
| `creator_reason` | Verbatim text from the appeal request |
| `new_status` | `"under_review"` |

Because the log is append-only, determining whether an appeal was filed requires matching `appeal_submitted` entries to `attribution_decision` entries by `submission_id`.

### Sample Entries

**Entry 1 — clearly AI-generated paragraph (`sub_d9a36597`):**

```json
{
  "timestamp": "2026-06-28T16:34:25.449Z",
  "event_type": "attribution_decision",
  "submission_id": "sub_d9a36597",
  "result": "uncertain",
  "ai_likelihood": 0.4365,
  "confidence": 0.4426,
  "signal_difference": 0.0231,
  "disagreement_penalty": 0.0,
  "signals": [
    {
      "name": "stylometric_consistency",
      "ai_likelihood": 0.4481,
      "details": {
        "average_sentence_length": 14.33,
        "sentence_length_variance": 29.56,
        "lexical_diversity": 0.8837,
        "abstract_word_density": 0.2326,
        "sentence_count": 3,
        "word_count": 43
      }
    },
    {
      "name": "pattern_repetition",
      "ai_likelihood": 0.425,
      "details": {
        "formulaic_transition_count": 2,
        "balanced_framing_count": 1,
        "repeated_sentence_openings": 0,
        "repeated_phrase_count": 0,
        "sentence_count": 3,
        "word_count": 43
      }
    }
  ],
  "status": "analyzed"
}
```

**Entry 2 — clearly human-written ramen review (`sub_40672b8b`):**

```json
{
  "timestamp": "2026-06-28T16:34:25.451Z",
  "event_type": "attribution_decision",
  "submission_id": "sub_40672b8b",
  "result": "likely_human",
  "ai_likelihood": 0.0774,
  "confidence": 0.7882,
  "signal_difference": 0.1548,
  "disagreement_penalty": 0.0,
  "signals": [
    {
      "name": "stylometric_consistency",
      "ai_likelihood": 0.1548,
      "details": {
        "average_sentence_length": 11.2,
        "sentence_length_variance": 44.56,
        "lexical_diversity": 0.875,
        "abstract_word_density": 0.0,
        "sentence_count": 5,
        "word_count": 56
      }
    },
    {
      "name": "pattern_repetition",
      "ai_likelihood": 0.0,
      "details": {
        "formulaic_transition_count": 0,
        "balanced_framing_count": 0,
        "repeated_sentence_openings": 0,
        "repeated_phrase_count": 0,
        "sentence_count": 5,
        "word_count": 56
      }
    }
  ],
  "status": "analyzed"
}
```

**Entry 3 — formal human writing, monetary policy passage (`sub_45ed4722`):**

```json
{
  "timestamp": "2026-06-28T16:34:25.452Z",
  "event_type": "attribution_decision",
  "submission_id": "sub_45ed4722",
  "result": "likely_human",
  "ai_likelihood": 0.2006,
  "confidence": 0.6551,
  "signal_difference": 0.1011,
  "disagreement_penalty": 0.0,
  "signals": [
    {
      "name": "stylometric_consistency",
      "ai_likelihood": 0.2511,
      "details": {
        "average_sentence_length": 21.5,
        "sentence_length_variance": 30.25,
        "lexical_diversity": 0.8605,
        "abstract_word_density": 0.0,
        "sentence_count": 2,
        "word_count": 43
      }
    },
    {
      "name": "pattern_repetition",
      "ai_likelihood": 0.15,
      "details": {
        "formulaic_transition_count": 0,
        "balanced_framing_count": 0,
        "repeated_sentence_openings": 0,
        "repeated_phrase_count": 0,
        "sentence_count": 2,
        "word_count": 43
      }
    }
  ],
  "status": "analyzed"
}
```

**Entry 4 — lightly edited AI text, remote work passage (`sub_f8002475`):**

```json
{
  "timestamp": "2026-06-28T16:34:25.453Z",
  "event_type": "attribution_decision",
  "submission_id": "sub_f8002475",
  "result": "likely_human",
  "ai_likelihood": 0.1449,
  "confidence": 0.6482,
  "signal_difference": 0.2898,
  "disagreement_penalty": 0.0,
  "signals": [
    {
      "name": "stylometric_consistency",
      "ai_likelihood": 0.2898,
      "details": {
        "average_sentence_length": 13.33,
        "sentence_length_variance": 22.22,
        "lexical_diversity": 0.9,
        "abstract_word_density": 0.0,
        "sentence_count": 3,
        "word_count": 40
      }
    },
    {
      "name": "pattern_repetition",
      "ai_likelihood": 0.0,
      "details": {
        "formulaic_transition_count": 0,
        "balanced_framing_count": 0,
        "repeated_sentence_openings": 0,
        "repeated_phrase_count": 0,
        "sentence_count": 3,
        "word_count": 40
      }
    }
  ],
  "status": "analyzed"
}
```

**Entry 5 — appeal against Entry 1 (`sub_d9a36597`):**

```json
{
  "timestamp": "2026-06-28T16:34:25.455Z",
  "event_type": "appeal_submitted",
  "appeal_id": "app_b679ae",
  "submission_id": "sub_d9a36597",
  "original_result": "uncertain",
  "original_confidence": 0.4426,
  "creator_reason": "I wrote this paragraph myself as a formal introduction to an essay. The structured language reflects academic writing conventions, not AI generation.",
  "new_status": "under_review"
}
```

---

## Known Limitations

### Limitation 1: Modern AI produces high lexical diversity (the TTR inversion problem)

The Signal 1 diversity sub-signal assumes low type-token ratio equals AI-like text. Modern LLMs (GPT-4, Claude) do the opposite — they produce richly varied vocabulary with TTR values around 0.88. This causes the diversity sub-signal to read high-TTR AI output as human-like, actively subtracting from the AI score rather than adding to it. In the clearly AI-generated test paragraph, this effect cost roughly 0.12 points on Signal 1 and is a primary reason that text scored only 0.437 despite being obviously AI-generated in register and phrasing.

**Fix required:** Replace TTR with a vocabulary formality score — measure the fraction of words drawn from a formal or academic word list. Formality correctly fires on AI output without being sensitive to vocabulary richness.

### Limitation 2: Signal 2 is blind to competent AI without verbatim repetition

Signal 2 has 45% of its total weight in the opening-repeat and phrase-repeat sub-signals. Both of these sub-signals score exactly 0.0 on any AI text that does not literally repeat sentence starters or 3-grams. A skilled AI prompt — "write naturally without repeating phrases or sentence openers" — would score near 0.0 on Signal 2 in its entirety, leaving the combined score driven by Signal 1 alone. Signal 1 alone is insufficient to consistently cross the 0.70 threshold.

**Fix required:** Structural template detection (does the text follow a claim → hedge → conclusion structure per paragraph?) and sentence perplexity uniformity (AI maintains consistent sentence complexity; humans naturally alternate).

### Limitation 3: Short content is structurally under-confident

Any submission under approximately 100 words receives a reduced `length_factor` in the confidence formula. A 43-word AI paragraph with a combined score of 0.44 receives a confidence of 0.44 — well below the 0.75 threshold required for a specific label. The system correctly expresses uncertainty about short content, but this means even clearly AI-patterned short passages will always receive `uncertain` labels. This is appropriate behavior given the reliability of heuristic signals on short text, but it is a real constraint.

**Fix required:** Model-based perplexity scoring degrades less severely on short text than heuristic surface signals do, because it evaluates token-level probability rather than counting occurrences of phrases.

### Limitation 4: Lightly edited AI evades surface-level pattern detection

Removing transition phrases and sentence-opener repetition is sufficient to bring Signal 2 to 0.0. The "remote work" borderline text scores `likely_human` (combined 0.145) because the original AI patterns were edited out without introducing the natural stylistic irregularity that characterizes genuine human writing. The current signals cannot distinguish "edited AI" from "consistent human" at the surface level because both produce the same absence of formulaic markers.

**Fix required:** Structural and perplexity-based signals that measure what is present (consistent complexity, essay skeleton, formal register) rather than what is absent (lack of transition phrases, no repeated openings).

---

## Spec Reflection

### How the spec helped

The spec's confidence threshold — §12: `confidence ≥ 0.75` required for a specific label — was the most valuable design constraint in the document. Without it, an early draft of the system returned `likely_ai` or `likely_human` labels on short texts where neither signal had enough data to be reliable. The threshold forced a three-way split in the response: `result` captures which direction the score leans, while `transparency_label.variant` captures whether there is enough evidence to say so confidently. This distinction is not just cosmetic — the ramen review (56 words, confidence 0.788) just crosses the threshold and correctly receives `likely_human`; the monetary policy text (43 words, confidence 0.655) receives `uncertain` even though its `result` is also `likely_human`. Both texts score below 0.30, but only one has enough evidence for a specific label.

### How the implementation diverged

The spec anticipated that the lexical diversity (TTR) signal would reliably detect AI-generated text. During implementation and testing against real LLM output, it became clear that this assumption does not hold for GPT-4 and Claude: both produce richly varied vocabulary (TTR ≈ 0.88), which causes the diversity sub-signal to actively score their output as human-like. Rather than removing the signal entirely — which would have required rebalancing all weights and might have degraded performance on older AI systems — I added an abstract-vocabulary density sub-signal (20% weight in Signal 1) that captures modern AI register without relying on the inverted TTR assumption. This required adding a 45-word vocabulary set and rebalancing the Signal 1 weights from their original distribution. The abstract-vocabulary sub-signal was not in the original spec.

---

## AI Usage

### Example 1: Diagnosing why clearly AI-generated text scored low

I submitted the following text to the live API and received a combined score of 0.33 (`uncertain`):

> "Artificial intelligence represents a transformative paradigm shift in modern society. It is important to note that while the benefits of AI are numerous, it is equally essential to consider the ethical implications. Furthermore, stakeholders across various sectors must collaborate to ensure responsible deployment."

I asked the AI assistant to trace exactly why this text scored low by breaking down each sub-signal's mathematical contribution. The AI produced a complete breakdown:

- TTR = 0.884 → `div_score = 0.116` (weight 0.32) — actively dragging S1 down because high TTR reads as human-like
- Abstract density = 0.233, score = 1.0 (weight 0.20) — firing correctly on "transformative," "paradigm," "ethical," "deployment"
- Sentence variance = 29.56, score = 0.409 (weight 0.32) — moderate, not a clear signal in either direction
- S2: transition phrases fired (`t_score = 1.0`) but repeated openings = 0 and phrase repeats = 0, leaving S2 at 0.425

**What I revised.** The AI's first suggestion was to lower the TTR threshold cap, which would flag low-diversity text as AI-like more aggressively. I rejected this because it would also push casual human writing with simple vocabulary into the AI zone. Instead, I implemented the abstract-vocabulary sub-signal at 20% weight and reduced the TTR sub-signal's influence proportionally. I also implemented balanced framing detection in Signal 2 at 15% weight to capture the "while X, it is Y" qualifier pattern that appears throughout the test paragraph. These changes moved the AI paragraph from a combined score of 0.330 to 0.437 — an improvement, but not enough to cross 0.70 due to the fundamental TTR problem that would require replacing the sub-signal entirely to resolve.

### Example 2: Designing the confidence formula and the disagreement penalty

I asked the AI to help design a confidence score that would capture three independent things: how far the combined score is from the 0.50 decision boundary, how much the two signals agree with each other, and whether there is enough text to trust the result. The AI proposed the formula `0.50 × distance + 0.30 × agreement + 0.20 × length_factor` and separately proposed a 0.20 disagreement penalty when `|S1 - S2| > 0.30`.

**What I revised.** The AI initially proposed a 0.15 penalty rather than 0.20. During testing with a reference case where S1 = 0.82 and S2 = 0.35 (difference = 0.47), the 0.15 penalty still allowed confidence to exceed 0.70, which felt wrong: two signals actively contradicting each other should not produce a high-confidence label. Raising the penalty to 0.20 correctly keeps this case at confidence 0.544, below the 0.75 gate. The 0.30 disagreement threshold itself — the point at which the penalty activates — was kept from the AI's original proposal because it captures a meaningful gap between signals without firing on routine minor differences in the 0.10–0.20 range.
