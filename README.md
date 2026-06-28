# Provenance Guard — Project Planning

## 1. Project Overview

Provenance Guard is a backend attribution analysis system designed for platforms where users share original creative work, such as poems, short stories, blog posts, song lyrics, and other text-based content.

The system accepts submitted text, evaluates it using multiple detection signals, produces an attribution result with a confidence score, generates a reader-facing transparency label, and stores the full decision in an audit log.

Creators who believe their work has been incorrectly classified can submit an appeal. The appeal is recorded alongside the original decision, and the submission status is changed to `under_review`.

Provenance Guard is not intended to prove authorship or punish creators. AI-generated text detection is uncertain and can produce false positives. Therefore, the system presents its result as an attribution estimate rather than a definitive fact.

---

## 2. Project Goals

The main goals of the system are to:

1. Accept text-based creative work through an API endpoint.
2. Analyze content using at least two distinct detection signals.
3. Return an attribution result and a meaningful confidence score.
4. Generate a plain-language transparency label for readers.
5. Allow creators to appeal a decision.
6. Protect the submission endpoint through rate limiting.
7. Record every decision and appeal in a structured audit log.
8. Clearly represent uncertainty instead of forcing every submission into a definite AI or human classification.

---

## 3. Non-Goals

This project will not:

* Prove with certainty who created a piece of content.
* Automatically punish or remove submitted content.
* Automatically reject appeals.
* Automatically retrain the detection system.
* Analyze images, audio, or video.
* Perform plagiarism detection.
* Identify which specific AI model generated the text.

The first version will only analyze text-based content.

---

## 4. Proposed Technology Stack

| Component             | Technology                                         | Reason                                                                                          |
| --------------------- | -------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| API framework         | FastAPI                                            | Provides typed request validation, automatic API documentation, and simple endpoint development |
| Data validation       | Pydantic                                           | Validates request and response structures                                                       |
| Database              | SQLite                                             | Lightweight and appropriate for a local course project                                          |
| ORM / database access | SQLAlchemy or Python `sqlite3`                     | Stores submissions and appeals                                                                  |
| Audit log             | JSON Lines (`audit.jsonl`)                         | Human-readable and easy to inspect one event per line                                           |
| Rate limiting         | SlowAPI                                            | Integrates with FastAPI and supports IP-based limits                                            |
| Testing               | Pytest and FastAPI TestClient                      | Tests endpoints, scoring, appeals, and rate limits                                              |
| Text analysis         | Python standard library and optional NLP utilities | Keeps the detection pipeline explainable and inexpensive                                        |

---

## 5. High-Level System Architecture

```mermaid
flowchart TD
    A[Client submits text] --> B[POST /api/v1/submissions]
    B --> C[Request validation]
    C --> D[Rate limit check]
    D --> E[Text preprocessing]

    E --> F[Signal 1: Stylometric Analysis]
    E --> G[Signal 2: Pattern and Repetition Analysis]

    F --> H[Score Aggregator]
    G --> H

    H --> I[Attribution Result]
    H --> J[Confidence Score]
    I --> K[Transparency Label Generator]
    J --> K

    K --> L[Save Submission Decision]
    L --> M[Write Audit Log]
    M --> N[Return API Response]

    O[Creator submits appeal] --> P[POST /api/v1/submissions/id/appeals]
    P --> Q[Save Appeal Reason]
    Q --> R[Change Status to Under Review]
    R --> S[Write Appeal Audit Event]
```

---

## 6. Core Processing Flow

When content is submitted, the system will perform the following steps:

1. Validate the submitted title and content.
2. Check whether the requester has exceeded the rate limit.
3. Normalize the content for analysis.
4. Run the content through each detection signal.
5. Convert each signal result into a score between `0.0` and `1.0`.
6. Combine the signal scores into one AI-likelihood score.
7. Determine whether the result is:

   * `likely_ai`
   * `likely_human`
   * `uncertain`
8. Calculate a confidence score.
9. Select the appropriate reader-facing transparency label.
10. Store the decision in the database.
11. Append the decision to the structured audit log.
12. Return the complete attribution response.

---

## 7. Detection Pipeline

The system will use at least two distinct signals. Each signal captures a different characteristic of the submitted text.

### 7.1 Signal One: Stylometric Consistency

The stylometric signal examines the statistical structure of the writing.

It may measure:

* Average sentence length
* Sentence-length variance
* Vocabulary diversity
* Ratio of unique words to total words
* Punctuation frequency
* Paragraph-length consistency

#### What This Signal Captures

Some machine-generated text may have highly consistent sentence structures, predictable paragraph sizes, or unusually uniform writing patterns. Human creative writing may contain more irregular sentence lengths and stylistic variation.

However, this signal cannot independently determine authorship. Some humans write consistently, while AI can be prompted to produce irregular writing.

#### Example Output

```json
{
  "signal_name": "stylometric_consistency",
  "ai_likelihood": 0.68,
  "details": {
    "average_sentence_length": 18.4,
    "sentence_length_variance": 3.2,
    "lexical_diversity": 0.46
  }
}
```

A higher `ai_likelihood` means the observed writing style more closely matches the patterns defined by this signal as potentially AI-like.

---

### 7.2 Signal Two: Pattern and Repetition Analysis

The pattern signal examines repetitive and formulaic language.

It may measure:

* Repeated phrases
* Repeated sentence openings
* Overuse of transition phrases
* Repeated grammatical structures
* Repeated conclusion patterns
* Excessively balanced lists or paragraphs

Example transition phrases may include:

* “Furthermore”
* “In conclusion”
* “It is important to note”
* “On the other hand”
* “Ultimately”

The presence of one phrase will not automatically make content AI-like. The system will consider the frequency and combination of patterns.

#### What This Signal Captures

Machine-generated writing may contain formulaic transitions, repeated sentence structures, or highly organized paragraph patterns. This signal focuses on textual repetition rather than general writing statistics.

This makes it distinct from the stylometric signal.

#### Example Output

```json
{
  "signal_name": "pattern_repetition",
  "ai_likelihood": 0.74,
  "details": {
    "repeated_phrase_count": 4,
    "repeated_sentence_openings": 3,
    "formulaic_transition_count": 5
  }
}
```

---

### 7.3 Why Multiple Signals Are Required

A single signal can be misleading.

For example:

* A poem may have short, repetitive lines intentionally.
* A professional human writer may use very consistent grammar.
* AI-generated text may be prompted to contain mistakes and irregular sentences.
* A short submission may not contain enough information for reliable analysis.

Using multiple signals allows the system to compare different types of evidence.

If both signals point in the same direction, confidence can increase. If the signals disagree, the result should be treated as more uncertain.

---

## 8. Score Aggregation

Each signal returns an AI-likelihood score between `0.0` and `1.0`.

The first implementation will combine the signals using a weighted average:

```text
combined_ai_score =
    stylometric_score × 0.50
    + pattern_score × 0.50
```

Example:

```text
Stylometric score: 0.70
Pattern score:     0.80

Combined AI score:
0.70 × 0.50 + 0.80 × 0.50 = 0.75
```

Both signals initially receive equal weight because there is not yet enough evaluation data to justify giving one signal more influence.

The weights may be adjusted later if testing shows that one signal is consistently more reliable.

---

## 9. Attribution Classification

The combined AI score will be converted into one of three attribution results.

| Combined AI Score | Attribution Result |
| ----------------: | ------------------ |
|       `0.70–1.00` | `likely_ai`        |
|       `0.31–0.69` | `uncertain`        |
|       `0.00–0.30` | `likely_human`     |

The uncertain range is intentionally wide because AI-text detection is not sufficiently reliable to force borderline content into a binary category.

These thresholds will be tested against sample human-written, AI-generated, and edited content.

---

## 10. Confidence Scoring

The attribution result and confidence score represent different concepts:

* **AI likelihood** indicates the direction of the evidence.
* **Confidence** indicates how strongly the available signals support the result.

Confidence will consider:

1. How far the combined AI score is from the uncertain center.
2. How closely the two detection signals agree.
3. Whether the submitted content is long enough for meaningful analysis.

A possible confidence calculation is:

```text
distance_confidence = abs(combined_ai_score - 0.50) × 2

signal_agreement = 1 - abs(signal_one_score - signal_two_score)

length_factor = min(content_word_count / 100, 1.0)

confidence =
    distance_confidence × 0.50
    + signal_agreement × 0.30
    + length_factor × 0.20
```

The final value will be limited to the range `0.0–1.0`.

### Example A: Strong Agreement

```text
Stylometric score: 0.94
Pattern score: 0.90
Combined score: 0.92
```

Both signals agree and the score is far from `0.50`, so confidence should be high.

### Example B: Signal Disagreement

```text
Stylometric score: 0.82
Pattern score: 0.35
Combined score: 0.585
```

The signals disagree, so the system should return an uncertain result with lower confidence.

### Example C: Very Short Content

```text
Content: "The moon remembers."
```

Even if the signals produce a score, the submission is too short for reliable analysis. The length factor will reduce the confidence.

---

## 11. Transparency Labels

The transparency label is the text displayed to readers of the creative platform.

The label must avoid presenting the result as proven fact.

### 11.1 High-Confidence AI Label

Internal classification:

```text
likely_ai
```

Exact reader-facing text:

> **Likely AI-assisted:** Our automated analysis found strong signals that AI tools may have been used to create or substantially revise this content. This result is an estimate, not proof of authorship.

This label is used when:

* The combined AI score is at least `0.70`.
* Confidence is at least `0.75`.

---

### 11.2 High-Confidence Human Label

Internal classification:

```text
likely_human
```

Exact reader-facing text:

> **Likely human-created:** Our automated analysis found strong signals consistent with human-written content. This result is an estimate and does not verify authorship.

This label is used when:

* The combined AI score is at most `0.30`.
* Confidence is at least `0.75`.

---

### 11.3 Uncertain Label

Internal classification:

```text
uncertain
```

Exact reader-facing text:

> **Attribution uncertain:** Our automated analysis could not confidently determine whether AI tools were involved. This content should not be treated as confirmed AI-generated or confirmed human-created.

This label is used when:

* The combined AI score is between `0.31` and `0.69`.
* The two detection signals strongly disagree.
* The content is too short.
* The calculated confidence is below `0.75`.

---

## 12. Submission API

### Endpoint

```http
POST /api/v1/submissions
```

### Purpose

Accept a piece of text-based creative content and return an attribution analysis.

### Request Body

```json
{
  "title": "The Midnight Owl",
  "content": "Deep in the forest, an owl waited beneath the silver moon.",
  "creator_id": "creator_123"
}
```

### Request Fields

| Field        | Type   | Required | Description                         |
| ------------ | ------ | -------: | ----------------------------------- |
| `title`      | String |       No | Title of the submitted content      |
| `content`    | String |      Yes | Text to be analyzed                 |
| `creator_id` | String |       No | Platform identifier for the creator |

### Validation Rules

* `content` cannot be empty.
* `content` must contain at least 10 characters.
* `content` cannot exceed 20,000 characters.
* Leading and trailing whitespace will be removed.
* Empty titles will be stored as `null`.

### Successful Response

```json
{
  "submission_id": "sub_7f21c8",
  "status": "analyzed",
  "attribution": {
    "result": "uncertain",
    "ai_likelihood": 0.58,
    "confidence": 0.61
  },
  "transparency_label": {
    "variant": "uncertain",
    "text": "Attribution uncertain: Our automated analysis could not confidently determine whether AI tools were involved. This content should not be treated as confirmed AI-generated or confirmed human-created."
  },
  "signals": [
    {
      "name": "stylometric_consistency",
      "ai_likelihood": 0.72
    },
    {
      "name": "pattern_repetition",
      "ai_likelihood": 0.44
    }
  ],
  "created_at": "2026-06-24T20:30:00Z"
}
```

### Possible Errors

| HTTP Status | Situation                                  |
| ----------: | ------------------------------------------ |
|       `400` | Empty or invalid content                   |
|       `422` | Request does not match the expected schema |
|       `429` | Rate limit exceeded                        |
|       `500` | Unexpected analysis or storage failure     |

---

## 13. Submission Statuses

Each submission will have one of the following statuses:

| Status             | Meaning                                   |
| ------------------ | ----------------------------------------- |
| `analyzed`         | Initial analysis is complete              |
| `under_review`     | The creator submitted an appeal           |
| `review_completed` | A human reviewer completed the appeal     |
| `analysis_failed`  | The detection pipeline could not complete |

The required implementation will support at least `analyzed` and `under_review`.

---

## 14. Appeals Workflow

### Endpoint

```http
POST /api/v1/submissions/{submission_id}/appeals
```

### Purpose

Allow a creator to contest an attribution result.

### Request Body

```json
{
  "creator_id": "creator_123",
  "reason": "I wrote this poem myself over several drafts. The repeated structure is an intentional stylistic choice."
}
```

### Appeal Requirements

The system will:

1. Verify that the original submission exists.
2. Validate that an appeal reason was provided.
3. Save the creator's appeal reasoning.
4. Record the original attribution result and confidence.
5. Change the submission status to `under_review`.
6. Write an appeal event to the audit log.
7. Return the appeal ID and updated status.

### Successful Response

```json
{
  "appeal_id": "app_9c4012",
  "submission_id": "sub_7f21c8",
  "status": "under_review",
  "message": "Your appeal has been recorded and the submission is now under review.",
  "created_at": "2026-06-24T20:45:00Z"
}
```

### Appeal Errors

| HTTP Status | Situation                       |
| ----------: | ------------------------------- |
|       `404` | Submission does not exist       |
|       `400` | Appeal reason is empty          |
|       `409` | An active appeal already exists |
|       `500` | Appeal could not be stored      |

Automated reclassification will not be included in the first version. The purpose of the workflow is to preserve the creator's objection and mark the case for human review.

---

## 15. Optional Read Endpoints

The following endpoints may be added to make the project easier to demonstrate.

### Retrieve One Submission

```http
GET /api/v1/submissions/{submission_id}
```

Returns the original decision, signal scores, transparency label, current status, and appeal information.

### Retrieve Audit Events

```http
GET /api/v1/log
```

Returns recent audit events.

For privacy and performance, the endpoint may return only the most recent 100 entries.

---

## 16. Rate Limiting

The submission endpoint will use the following limits:

```text
10 submissions per minute per IP address
100 submissions per day per IP address
```

### Reasoning

The `10 per minute` limit allows normal users and developers to test several submissions without unnecessary blocking, while reducing rapid automated abuse.

The `100 per day` limit provides a second layer of protection against sustained high-volume requests.

The appeal endpoint will use a lower limit:

```text
5 appeals per hour per IP address
```

Appeals are less frequent than submissions, and a lower limit helps prevent repeated or abusive appeal creation.

### Rate-Limit Response

```json
{
  "detail": "Rate limit exceeded. Please try again later."
}
```

HTTP status:

```text
429 Too Many Requests
```

In a production system, rate limits would ideally be based on authenticated account IDs in addition to IP addresses.

---

## 17. Database Design

### 17.1 Submissions Table

| Field           | Type          | Description                                 |
| --------------- | ------------- | ------------------------------------------- |
| `submission_id` | String        | Unique submission identifier                |
| `creator_id`    | String / Null | Optional creator identifier                 |
| `title`         | String / Null | Content title                               |
| `content`       | Text          | Original submitted text                     |
| `result`        | String        | `likely_ai`, `likely_human`, or `uncertain` |
| `ai_likelihood` | Float         | Combined AI score                           |
| `confidence`    | Float         | Confidence in the result                    |
| `label_variant` | String        | Transparency-label variant                  |
| `label_text`    | Text          | Exact displayed transparency label          |
| `signals_json`  | JSON/Text     | Individual signal outputs                   |
| `status`        | String        | Current submission status                   |
| `created_at`    | DateTime      | Initial analysis time                       |
| `updated_at`    | DateTime      | Last status update                          |

### 17.2 Appeals Table

| Field                 | Type          | Description                   |
| --------------------- | ------------- | ----------------------------- |
| `appeal_id`           | String        | Unique appeal identifier      |
| `submission_id`       | String        | Related submission            |
| `creator_id`          | String / Null | Creator submitting the appeal |
| `reason`              | Text          | Creator's explanation         |
| `original_result`     | String        | Classification at appeal time |
| `original_confidence` | Float         | Confidence at appeal time     |
| `status`              | String        | Appeal review status          |
| `created_at`          | DateTime      | Appeal creation time          |

---

## 18. Audit Log Design

The audit log will use JSON Lines format.

File:

```text
data/audit.jsonl
```

Each line will contain one complete JSON object. This format makes the log append-only, structured, and easy to inspect.

### Decision Event Example

```json
{"timestamp":"2026-06-24T20:30:00Z","event_type":"attribution_decision","submission_id":"sub_7f21c8","result":"uncertain","ai_likelihood":0.58,"confidence":0.61,"signals":[{"name":"stylometric_consistency","ai_likelihood":0.72},{"name":"pattern_repetition","ai_likelihood":0.44}],"status":"analyzed"}
```

### High-Confidence AI Event Example

```json
{"timestamp":"2026-06-24T20:35:00Z","event_type":"attribution_decision","submission_id":"sub_a214ff","result":"likely_ai","ai_likelihood":0.91,"confidence":0.89,"signals":[{"name":"stylometric_consistency","ai_likelihood":0.88},{"name":"pattern_repetition","ai_likelihood":0.94}],"status":"analyzed"}
```

### Appeal Event Example

```json
{"timestamp":"2026-06-24T20:45:00Z","event_type":"appeal_submitted","appeal_id":"app_9c4012","submission_id":"sub_7f21c8","original_result":"uncertain","original_confidence":0.61,"creator_reason":"I wrote this poem myself over several drafts. The repeated structure is intentional.","new_status":"under_review"}
```

### Required Audit Information

Every attribution-decision log entry will include:

* Timestamp
* Event type
* Submission ID
* Attribution result
* AI-likelihood score
* Confidence score
* Signals used
* Individual signal scores
* Submission status

Every appeal log entry will include:

* Timestamp
* Appeal ID
* Submission ID
* Original result
* Original confidence
* Creator's reasoning
* Updated submission status

The raw content should not be written to the audit log because creative submissions may contain private or copyrighted material. The full content will remain in the submission database.

---

## 19. Proposed Project Structure

```text
provenance-guard/
│
├── app/
│   ├── __init__.py
│   ├── main.py
│   │
│   ├── api/
│   │   ├── submissions.py
│   │   ├── appeals.py
│   │   └── logs.py
│   │
│   ├── models/
│   │   ├── requests.py
│   │   ├── responses.py
│   │   └── database.py
│   │
│   ├── services/
│   │   ├── detection.py
│   │   ├── confidence.py
│   │   ├── labels.py
│   │   ├── appeals.py
│   │   └── audit.py
│   │
│   ├── signals/
│   │   ├── stylometric.py
│   │   └── pattern_repetition.py
│   │
│   └── database/
│       ├── connection.py
│       └── repository.py
│
├── data/
│   ├── provenance_guard.db
│   └── audit.jsonl
│
├── tests/
│   ├── test_submissions.py
│   ├── test_signals.py
│   ├── test_confidence.py
│   ├── test_labels.py
│   ├── test_appeals.py
│   ├── test_rate_limit.py
│   └── test_audit.py
│
├── planning.md
├── README.md
├── requirements.txt
└── .gitignore
```

A smaller implementation may combine some modules, but the detection, confidence, transparency-label, appeal, and audit responsibilities should remain logically separated.

---

## 20. Error Handling and Graceful Degradation

### Invalid Content

If the submitted content is empty or too short, return a clear validation error or an uncertain result with low confidence.

### Signal Failure

If one detection signal fails:

1. Record the failure in the audit log.
2. Do not silently treat the failed signal as `0`.
3. Use the remaining signal only if the system can clearly indicate reduced confidence.
4. Prefer an `uncertain` classification.
5. Include which signal failed in the internal response data.

Example:

```json
{
  "result": "uncertain",
  "confidence": 0.32,
  "warning": "One analysis signal was unavailable."
}
```

### Database Failure

Return a `500` response and avoid presenting an unstored attribution decision as successfully completed.

### Audit-Log Failure

The database remains the primary record. If the audit log cannot be written, the system should record an internal error and return a failure rather than silently losing the audit event.

---

## 21. Testing Plan

### 21.1 API Tests

Test that:

* A valid submission returns HTTP `200` or `201`.
* The response contains attribution, confidence, signals, and label text.
* Empty content is rejected.
* Oversized content is rejected.
* Unknown submission IDs return `404`.
* Rate-limit violations return `429`.

### 21.2 Signal Tests

Create controlled text examples for each signal.

Stylometric tests:

* Text with highly uniform sentence lengths
* Text with varied sentence lengths
* Text with high lexical diversity
* Text with low lexical diversity

Pattern tests:

* Text with repeated sentence openings
* Text with repeated transition phrases
* Text with minimal repetition
* Creative poetry with intentional repetition

The poetry case is important because it demonstrates a possible false positive.

### 21.3 Confidence Tests

Test that:

* Two high and similar signal scores produce high AI confidence.
* Two low and similar signal scores produce high human confidence.
* Conflicting signal scores produce lower confidence.
* A `0.51` score produces an uncertain label.
* A `0.95` score produces a high-confidence AI label.
* Very short content receives lower confidence.

### 21.4 Transparency-Label Tests

Confirm that:

* High-confidence AI results use the exact AI label text.
* High-confidence human results use the exact human label text.
* Borderline and low-confidence results use the uncertain label.
* Labels do not claim the analysis is proof.

### 21.5 Appeal Tests

Test that:

* A valid appeal is stored.
* The creator's reason is preserved.
* The original result and confidence are preserved.
* Submission status changes to `under_review`.
* An audit event is created.
* Appeals for nonexistent submissions return `404`.
* Duplicate active appeals return `409`.

### 21.6 Audit-Log Tests

Confirm that:

* Every decision produces one audit entry.
* Every appeal produces one audit entry.
* The log is valid JSONL.
* Signal names and scores are included.
* Raw submitted content is not included in the log.
* At least three entries are visible in the final README demonstration.

---

## 22. Confidence Evaluation Plan

To determine whether confidence scores are meaningful, I will prepare several groups of test content:

1. Clearly human-written samples
2. Clearly AI-generated samples
3. Human-written text edited by AI
4. AI-generated text heavily edited by a human
5. Very short samples
6. Creative writing with deliberate repetition
7. Samples designed to make the two signals disagree

For each sample, I will record:

* Expected category
* Stylometric score
* Pattern score
* Combined AI score
* Confidence
* Final transparency label

I will specifically compare examples around:

```text
0.51 confidence
0.70 confidence
0.95 confidence
```

The goal is not only to check whether the classification is correct. The goal is also to confirm that uncertain or conflicting evidence produces lower confidence than strong, consistent evidence.

A useful score should behave monotonically in clear cases: stronger agreement and stronger evidence should generally produce higher confidence.

---

## 23. Ethical and Fairness Considerations

AI-content detection may incorrectly flag:

* Non-native English writers
* Writers using simple vocabulary
* Writers following formal templates
* Writers with highly structured styles
* Poets using deliberate repetition
* People who use grammar or editing tools
* Very short submissions

For this reason:

* The system will not describe its output as proof.
* Borderline cases will receive an uncertain label.
* Creators will have access to an appeal workflow.
* Audit records will preserve how the decision was made.
* The transparency label will explain that the result is an estimate.
* The system will not automatically delete or punish content.

---

## 24. Security and Privacy Considerations

* Request content will be validated and length-limited.
* Rate limiting will reduce automated abuse.
* Raw creative content will not be copied into the audit log.
* Submission and appeal IDs will use UUIDs or random identifiers.
* Error responses will not expose stack traces.
* Database queries will use parameterized statements or an ORM.
* A production version would require authentication for appeals and log access.
* A production audit-log endpoint would be restricted to authorized administrators.

---

## 25. Implementation Order

### Milestone 1: Project Foundation

* Create the FastAPI application.
* Define request and response models.
* Add a health-check endpoint.
* Configure SQLite storage.

### Milestone 2: Detection Signals

* Implement stylometric analysis.
* Implement pattern and repetition analysis.
* Test each signal independently.

### Milestone 3: Aggregation and Confidence

* Combine signal scores.
* Implement classification thresholds.
* Implement confidence calculation.
* Test signal agreement and disagreement.

### Milestone 4: Submission Endpoint

* Implement `POST /api/v1/submissions`.
* Store the decision.
* Return signal details and transparency label.

### Milestone 5: Transparency Labels

* Add the three exact label variants.
* Test the label-selection rules.
* Confirm that labels communicate uncertainty.

### Milestone 6: Audit Logging

* Implement JSONL event logging.
* Record attribution decisions.
* Add a log-reading endpoint if time permits.

### Milestone 7: Appeals Workflow

* Implement the appeals table.
* Implement the appeal endpoint.
* Change submission status to `under_review`.
* Add appeal audit events.

### Milestone 8: Rate Limiting

* Add submission and appeal limits.
* Test HTTP `429` responses.

### Milestone 9: Evaluation and Documentation

* Run test samples through the pipeline.
* Save at least three audit-log entries.
* Document confidence behavior.
* Add endpoint examples to the README.
* Discuss limitations and false-positive risks.

---

## 26. README Requirements Checklist

The final README will include:

* [ ] Project overview
* [ ] Installation instructions
* [ ] Run instructions
* [ ] API endpoint documentation
* [ ] Example request and response
* [ ] Explanation of both detection signals
* [ ] Explanation of signal aggregation
* [ ] Explanation of confidence scoring
* [ ] Testing approach for confidence scores
* [ ] Exact high-confidence AI label text
* [ ] Exact high-confidence human label text
* [ ] Exact uncertain label text
* [ ] Appeals-workflow explanation
* [ ] Rate-limit values and reasoning
* [ ] At least three structured audit-log entries
* [ ] Known limitations
* [ ] Ethical and fairness considerations

---

## 27. Definition of Done

The project will be considered complete when:

1. A client can submit text to the API.
2. At least two distinct signals analyze every valid submission.
3. The API returns an attribution result.
4. The API returns an AI-likelihood score.
5. The API returns a confidence score.
6. The response contains a plain-language transparency label.
7. High-confidence and uncertain results produce different labels.
8. Every attribution decision is stored.
9. Every attribution decision is written to the audit log.
10. A creator can submit an appeal with a reason.
11. The appeal changes the submission status to `under_review`.
12. The appeal is recorded in the audit log.
13. Submission rate limits are active.
14. Tests cover normal cases, uncertainty, failures, appeals, and rate limiting.
15. The README documents all required features and includes at least three audit entries.

---

## 28. Signal Design Reflection

### Core Problem

Both detection signals are too narrow in their original form:

- **Signal 1** measures surface statistical structure — sentence-length variance and type-token ratio — but does not capture *semantic register*. It cannot distinguish between a human who writes formally and an AI that writes with varied sentence lengths and rich vocabulary.
- **Signal 2** detects obvious surface patterns — formulaic transitions and repeated openings — but misses subtler AI-generated patterns like mid-sentence hedging ("while X has benefits, it is important to consider Y") and balanced framing structures.

Because of this, the system performs well on clearly informal human writing (low Signal 1 and Signal 2 scores) but underperforms on short polished AI text, formal human writing, and lightly AI-assisted output — all cases where neither signal fires at high confidence.

### Improvements Implemented

Two targeted sub-signals were added without restructuring the existing architecture:

**Signal 1 — Abstraction / AI Vocabulary Density (20% weight)**

A curated set of 45+ words strongly associated with AI-generated prose: abstract nouns (`paradigm`, `framework`, `implications`, `stakeholders`, `deployment`), corporate/AI-discourse verbs (`utilize`, `leverage`, `facilitate`, `ensure`, `collaborate`), hedging amplifiers (`essentially`, `fundamentally`, `critically`), and AI-style descriptors (`transformative`, `comprehensive`, `robust`, `scalable`).

The sub-signal measures the fraction of total words that appear in this set. At or above 15% density the sub-signal score reaches 1.0. The three original sub-signals (variance, diversity, paragraph consistency) are scaled to 80% of their prior weights, keeping the total at 1.0.

**Signal 2 — Balanced Framing Detection (15% weight)**

A list of qualifying connectors — `while`, `although`, `even though`, `despite`, `nevertheless`, `nonetheless`, `whereas`, `in contrast`, `admittedly` — marks AI's pattern of acknowledging a counterpoint within a single sentence. The score measures the fraction of sentences containing at least one such connector. At or above 40% of sentences the sub-signal score reaches 1.0. The original four sub-signals are scaled to 85% of prior weights.

The transition phrase list was also extended with hedging obligation phrases: `it is essential to`, `it is crucial to`, `broadly speaking`, `as such`, `plays a crucial role`, `plays a key role`.

### Before / After on the Observed False Negative

The text from §29 that scored near `likely_human` despite being clearly AI-generated:

> *"Artificial intelligence represents a transformative paradigm shift in modern society. It is important to note that while the benefits of AI are numerous, it is equally essential to consider the ethical implications. Furthermore, stakeholders across various sectors must collaborate to ensure responsible deployment."*

| Metric | Before | After |
|---|---|---|
| Signal 1 | 0.310 | **0.448** (10 abstract words: paradigm, implications, stakeholders, ethical, deployment, …) |
| Signal 2 | 0.350 | **0.425** (balanced framing: "while the benefits… it is equally essential") |
| Combined | 0.330 | **0.437** |
| Result | uncertain | uncertain |
| Direction | near `likely_human` boundary | center of `uncertain` range |

The combined score moved from 0.33 (very close to the `likely_human` threshold of 0.30) to 0.44, which is now comfortably in the middle of the `uncertain` zone. The system still correctly refrains from issuing a high-confidence AI label — the text is 43 words with no structural repetition — but no longer mis-signals the text as close to human.

### Scope of Remaining Limitations

The implemented sub-signals are heuristic wordlists and pattern rules. They catch AI-typical vocabulary and hedging structures but cannot address:

| Gap | What it would require |
|---|---|
| Semantic density (abstract framing without buzzwords) | Embedding similarity to AI corpora |
| Perplexity scoring | Full language model at inference time |
| AI text that avoids all known patterns by prompt | Adversarial robustness testing |
| Short content (< 50 words) | Fundamentally insufficient signal data |

These improvements shift the operating point but do not eliminate the fundamental trade-off documented in §29: the signals measure surface-structural features, and any AI that avoids those features evades detection. The confidence scorer and `uncertain` label remain the system's primary safeguard against false high-confidence classifications.

---

## 29. Known Signal Limitations — Why Confident AI Text Can Score Low

### Observed False Negative

The following text was submitted and returned `result: uncertain` with `ai_likelihood: 0.33` despite reading as clearly AI-generated:

```
Artificial intelligence represents a transformative paradigm shift in modern society.
It is important to note that while the benefits of AI are numerous, it is equally
essential to consider the ethical implications. Furthermore, stakeholders across
various sectors must collaborate to ensure responsible deployment.
```

Actual signal output:
```
stylometric_consistency:  0.31
pattern_repetition:       0.35
combined ai_likelihood:   0.33  →  result: uncertain
confidence:               0.544
```

### Why Each Signal Missed

**Signal 1 (Stylometric Consistency) scored 0.31 — nearly human-like**

Signal 1 detects AI by penalizing low lexical diversity and uniform sentence lengths.
This text does the opposite of both:

| Metric | Value | What Signal 1 Expected |
|---|---|---|
| Lexical diversity (TTR) | **0.8837** — very high | Low TTR, e.g. 0.45, flags AI |
| Sentence length variance | **29.56** — high | Near-zero variance flags AI |

Modern GPT-style output routinely uses rich, varied vocabulary ("transformative paradigm shift", "ethical implications", "responsible deployment") which reads as *human-like* by Signal 1's diversity metric. The three sentences are also unequal lengths (≈ 13, 23, 12 words), so the variance sub-signal does not fire either.

**Signal 2 (Pattern and Repetition) scored 0.35 — partially detected**

Signal 2 has four sub-signals weighted 35% / 35% / 20% / 10%:

| Sub-signal | Weight | Score | Reason |
|---|---|---|---|
| Formulaic transitions | 35% | 1.00 | "It is important to note", "Furthermore" — density well above cap |
| Repeated sentence openings | 35% | 0.00 | Each sentence starts differently |
| Repeated 3-word phrases | 20% | 0.00 | No repeated n-grams in 43 words |
| List structure | 10% | 0.00 | No bullet / numbered structure |

The transition sub-signal maxes out, but the opening-repeat sub-signal (equal weight) returns zero because the three sentences begin with "Artificial…", "It is…", and "Furthermore…". Zero on a 35%-weight sub-signal cancels the 1.0 transition score.

**Short content compounds both problems**

At 43 words, the length factor in the confidence formula is only `43/100 = 0.43`. Even if both signals had leaned higher, the confidence ceiling for a 43-word submission is structurally limited.

### Root Cause: Signal Design Assumptions vs. Modern AI Output

Both signals were built around stylometric heuristics that held for earlier AI text generators:

| Assumption | Reality for modern LLMs |
|---|---|
| AI produces low lexical diversity | GPT-4-class models use sophisticated, varied vocabulary |
| AI produces uniform sentence lengths | LLMs vary sentence length naturally; explicit prompts make it worse |
| AI repeats sentence openings | Only true for templated or list-style outputs |
| AI overuses transition phrases | True — but only catches one of the four sub-signals |

The text in this example is "AI-sounding" to a human reader for semantic and conceptual reasons (the framing, the hedging language, the abstract register) — none of which the current signals measure. Both signals measure *surface structure*, not *semantic style*.

### Implications for the Confidence Score

A `confidence: 0.544` result means the system had only moderate support for its classification. The `uncertain` transparency label is technically correct behavior — the system correctly identified that its evidence was weak. The problem is not a confidence-scoring bug; it is that the signals themselves did not fire strongly enough on this input.

### The Result / Label Split

One visible symptom of this limitation is that the `result` field and the `transparency_label.variant` can disagree:

```json
"attribution": { "result": "likely_human", "ai_likelihood": 0.33 },
"transparency_label": { "variant": "uncertain", "text": "Attribution uncertain: ..." }
```

This is not a bug. `result` records which zone the combined score fell into (≥ 0.70 → `likely_ai`, ≤ 0.30 → `likely_human`, middle → `uncertain`). `transparency_label.variant` is gated by confidence ≥ 0.75. When confidence is below that threshold — which short or signal-weak text frequently causes — the label always falls back to `uncertain` regardless of the `result` direction. The design is intentional: it prevents the system from showing a confident label when the underlying evidence is weak.

### What Would Need to Change to Detect This Text

1. **Semantic density signal**: measure the ratio of abstract / hedging language ("it is important to", "may", "must", "suggests that") per sentence — a feature that lexical diversity does not capture.
2. **Formal register detector**: cosine similarity or n-gram overlap against a corpus of known-AI output — more reliable than heuristic pattern matching.
3. **Perplexity scoring**: low perplexity under a language model is the strongest known predictor of AI authorship, but requires a large model at inference time.
4. **Lower the Signal 2 opening-repeat weight**: the 35% / 35% split between transitions and openings means one zero-scoring sub-signal cuts the total score nearly in half. Rebalancing toward transitions would help for formally structured AI text.

Until those improvements are made, the system will under-detect AI text that uses rich vocabulary, unequal sentence lengths, and varied sentence openings — a profile that describes most current GPT-4-class output.

---

## 29. Known Signal Limitations — Why Formal Human Writing Scores Unexpectedly Low

### Observed Case

A piece of formal human writing — two sentences, 43 words, no transition phrases — returned:

```json
"attribution": { "result": "likely_human", "ai_likelihood": 0.2444, "confidence": 0.6 },
"transparency_label": { "variant": "uncertain", ... },
"signals": [
    { "name": "stylometric_consistency", "ai_likelihood": 0.3138 },
    { "name": "pattern_repetition",      "ai_likelihood": 0.175  }
]
```

The intuitive expectation for formal writing is a mid-to-high AI score. The actual score was low — close to the `likely_human` floor. Understanding why reveals the inverse of the §28 false-negative problem.

### Why Both Signals Scored Low

**Signal 1 (Stylometric Consistency): 0.31**

Signal 1 is calibrated to detect AI by looking for *low* lexical diversity and *uniform* sentence lengths.
Formal human writing has neither:

| Metric | Value | Effect on Signal 1 |
|---|---|---|
| Lexical diversity (TTR) | **0.8605** | High diversity → reads as human-like |
| Sentence length variance | **30.25** | High variance (2 very unequal sentences) → reads as human-like |
| Sentence count | 2 | Too few sentences for variance to be meaningful |

A professional human writer typically uses sophisticated vocabulary and varied sentence rhythm. Both characteristics actively suppress Signal 1's AI score, which was designed around an older assumption that AI produces repetitive, uniform text.

**Signal 2 (Pattern and Repetition): 0.175**

With only 2 sentences and no transition phrases, no repeated openings, and no repeated 3-word n-grams, all four of Signal 2's sub-signals score near zero. The 43-word length is also at the edge of what the phrase-repeat sub-signal requires for reliable measurement.

### Why the Label Shows "Uncertain" When the Result Says "Likely Human"

The `result` field records which zone the combined score (0.2444) fell into: since 0.2444 ≤ 0.30, the system classified the direction as `likely_human`.

The `transparency_label.variant` is a separate decision gated by confidence ≥ 0.75. With confidence at 0.60 — limited by the short text (length factor = 43/100 = 0.43) and moderate signal distance — the label selector falls back to `uncertain` regardless of the result direction:

```
distance_confidence = abs(0.2444 − 0.50) × 2  = 0.511
signal_agreement    = 1 − |0.3138 − 0.175|    = 0.861
length_factor       = min(43 / 100, 1.0)       = 0.43

raw_confidence = 0.50 × 0.511 + 0.30 × 0.861 + 0.20 × 0.43
              = 0.256 + 0.258 + 0.086
              = 0.600
```

No disagreement penalty applies (signal difference = 0.14 < 0.30), so confidence stays at 0.60. The system correctly identifies that 2 sentences of formal prose is not enough data to issue a high-confidence human label. The design is intentional: the label communicates to the reader what the confidence score means, not just which side of the threshold the score fell on.

### The Structural Limitation

Formal human writing sits in the gap the current signals cannot measure well:

| What formal writing has | What each signal measures | Result |
|---|---|---|
| Rich, precise vocabulary | Signal 1 penalizes low diversity | High diversity → low AI score |
| Varied sentence rhythm | Signal 1 penalizes uniform lengths | High variance → low AI score |
| Few transition phrases | Signal 2 counts transitions | 0 transitions → low AI score |
| No anaphora | Signal 2 counts repeated openings | 0 repeats → low AI score |

The system scores it low-AI for the right structural reasons — the writing genuinely lacks the surface patterns the signals target. The deeper limitation is that these signals cannot distinguish between "formal human writing" and "AI text that also lacks these patterns." Both score low. The confidence score acknowledges this by staying below the 0.75 threshold, keeping the label `uncertain` rather than committing to `likely_human`.

### When to Expect This Pattern

Any submission with these characteristics is likely to score in the 0.15–0.40 AI-likelihood range regardless of actual authorship:

- High unique-word ratio (TTR ≥ 0.75)
- Unequal sentence lengths (variance ≥ 20)
- No formulaic transition phrases
- Fewer than ~80 words (limits phrase-repeat detection)

This includes most short academic writing, formal correspondence, and careful human prose — which are also the categories at highest false-positive risk if the signals were inverted. The `uncertain` label is the system's honest acknowledgment that the heuristic evidence is insufficient.

---

## 30. Main Project Risk

The largest project risk is presenting an uncertain detection method as an objective truth.

The system should therefore be designed around uncertainty, transparency, and contestability. The most important success criterion is not perfect AI detection. It is whether the system clearly explains its estimate, preserves the evidence used to make the decision, and gives creators a fair way to challenge the result.

## 31. Known Limitation - Lightly Edited AI Can Still Score Human-Like

### Observed Case

A lightly edited, blog-style submission that a human might reasonably expect to land in the middle of the score range instead returned:

```json
"attribution": { "result": "likely_human", "ai_likelihood": 0.1811, "confidence": 0.3902 },
"transparency_label": { "variant": "uncertain", ... },
"signals": [
    { "name": "stylometric_consistency", "ai_likelihood": 0.3622 },
    { "name": "pattern_repetition", "ai_likelihood": 0.0 }
]
```

### Why This Happens

This is not a bug in the API contract. It is a limitation of the current heuristic signals:

* `stylometric_consistency` focuses on sentence uniformity, lexical diversity, and punctuation patterns.
* `pattern_repetition` focuses on repeated openings, repeated phrases, transitions, and list-like structure.

Lightly edited AI text often removes the obvious repetition that would trigger `pattern_repetition`, while still keeping varied vocabulary and natural-looking sentence rhythm. That can make it look human-like to the current signals even if a person suspects it was AI-assisted.

In this case, the combined score fell into the `likely_human` range because the two signal scores were both low enough that the equal-weight average landed at `0.1811`. The confidence score stayed below the `0.75` threshold because:

* the signals were not strong enough to support an AI label,
* the signal difference triggered a disagreement penalty, and
* the submission was not long enough to fully stabilize the confidence score.

### What This Means

The system is intentionally conservative. It is designed to avoid overclaiming AI authorship, even when the text feels borderline to a human reviewer. If the goal is to catch lightly edited AI more reliably, the project would need additional signals, such as:

* semantic-style features,
* edit-history or provenance metadata,
* model-based perplexity scoring,
* or labeled training data from edited AI examples.

Until then, borderline AI-edited text may still be classified as `likely_human` or `uncertain` when the surface-level heuristics do not fire strongly enough.


##### EXEC
```
curl -i -X POST http://127.0.0.1:5000/api/v1/submissions \
  -H "Content-Type: application/json" \
  -d '{"creator_id": "test-user-1", "content_type": "poem", "content": "The sun dipped below the horizon, painting the sky in hues of amber and rose. I sat on the porch, coffee in hand, watching the neighborhood slowly go quiet."}'
```

---

## 32. Future Features — Signal Improvements

### Observed Gap

The following clearly AI-generated text scores only `0.4365` (`uncertain`) when it should score much higher:

```
"Artificial intelligence represents a transformative paradigm shift in modern society.
It is important to note that while the benefits of AI are numerous, it is equally
essential to consider the ethical implications. Furthermore, stakeholders across
various sectors must collaborate to ensure responsible deployment."
```

**Actual output:**

```json
"attribution": { "result": "uncertain", "ai_likelihood": 0.4365, "confidence": 0.4426 },
"signals": [
    { "name": "stylometric_consistency", "ai_likelihood": 0.4481 },
    { "name": "pattern_repetition",      "ai_likelihood": 0.4250 }
]
```

### Root Cause Breakdown

**Signal 1 sub-scores for this text:**

| Sub-signal | Raw value | Score | Weight | Contribution |
|---|---|---|---|---|
| Sentence-length variance | 29.56 | 0.409 | 0.32 | +0.131 |
| Lexical diversity (TTR) | 0.884 | **0.116** | 0.32 | **+0.037** |
| Paragraph consistency | — (1 para) | 0.500 | 0.16 | +0.080 |
| Abstract word density | 0.233 | 1.000 | 0.20 | +0.200 |
| **Signal 1 total** | | | | **0.448** |

**Signal 2 sub-scores:**

| Sub-signal | Raw value | Score | Weight | Contribution |
|---|---|---|---|---|
| Transition phrases | 2 of 3 sentences | 1.000 | 0.30 | +0.300 |
| Repeated openings | 0 | 0.000 | 0.30 | **+0.000** |
| Phrase repeats | 0 | 0.000 | 0.15 | **+0.000** |
| List structure | 0 | 0.000 | 0.10 | +0.000 |
| Balanced framing | 1 of 3 sentences | 0.833 | 0.15 | +0.125 |
| **Signal 2 total** | | | | **0.425** |

**Why the scores are too low:**

1. **TTR sub-signal is wrong for modern AI.** The current assumption is "low TTR = repetitive vocabulary = AI-like." Modern LLMs (GPT-4, Claude) do the opposite — they produce richly varied vocabulary (TTR = 0.88). The diversity score of 0.116 reads the text as highly human-like, costing Signal 1 roughly 0.12 points.

2. **Signal 2's 30% repeated-openings and 15% phrase-repeat sub-signals both fire at zero** because competent AI does not repeat sentence openers or exact 3-grams. Those three slots together account for 45% of Signal 2's total weight and contribute nothing here, capping the signal near 0.43 even when transitions and balanced framing are fully detected.

3. **Short text (43 words) depresses confidence.** `length_factor = 43/100 = 0.43` means the confidence formula gives reduced credit regardless of how clearly the content reads.

---

### Proposed Future Signal Improvements

The following features are not currently implemented. Each one addresses a specific gap exposed by the analysis above.

---

#### Future Feature 1: Replace TTR with Vocabulary Formality Score

**What:** Instead of measuring type-token ratio (unique words / total words), measure the fraction of words drawn from a formal or academic word list. A text dense with Tier 2/3 academic vocabulary (`paradigm`, `implications`, `deployment`, `ethical`) is more AI-like than one with everyday informal words — regardless of how diverse the vocabulary is.

**Why this fixes the gap:** The current TTR sub-signal penalises AI text because modern LLMs write with high lexical diversity. A formality score would correctly detect the formal, abstract register that characterises nearly all GPT/Claude output without being misled by vocabulary richness.

**Implementation sketch:**
- Maintain a reference word list of ~500 Tier 2/3 academic words (expandable from the existing `_ABSTRACT_AI_WORDS` set).
- Score = `min(1.0, formal_word_fraction / cap)` where cap ≈ 0.25.
- Replace the TTR sub-signal with this score in Signal 1 (same 0.32 weight).

**Expected impact on the observed case:** `formal_word_fraction` ≈ 11/43 ≈ 0.256, giving a score near 1.0. Signal 1 would jump from 0.448 to roughly 0.65.

---

#### Future Feature 2: Structural Template Detection in Signal 2

**What:** Detect the macro-structure of the text — whether it follows a rigid mini-essay skeleton (`claim → qualification → elaboration → conclusion`) that AI reliably produces even in short passages. This is independent of whether individual sentence openings repeat.

**Why this fixes the gap:** The current opening-repeat and phrase-repeat sub-signals require verbatim repetition, which a competent AI deliberately avoids. But AI almost always imposes a structural template at the paragraph level: a topic sentence, a hedged middle, and a call-to-action or summary finale. A structural detector would fire on this pattern without needing any lexical overlap.

**Implementation sketch:**
- Split the text into segments (first third, middle, last third of sentences).
- Check for obligatory hedging keywords in the middle segment (`while`, `although`, `however`, `on the other hand`).
- Check for a concluding/imperative keyword in the final segment (`ensure`, `must`, `ultimately`, `therefore`).
- Score = fraction of structural slots filled.

**Expected impact on the observed case:** The text has a clear topic sentence, a hedged middle ("while the benefits… it is equally essential"), and an imperative close ("must collaborate to ensure"). All three structural slots fire, contributing a meaningful boost to Signal 2.

---

#### Future Feature 3: Sentence Perplexity Uniformity

**What:** Measure how consistent the per-sentence "difficulty" or "predictability" is across the text. Human writing alternates between simple and complex sentences (high burstiness). AI text tends toward uniform complexity throughout.

**Why this fixes the gap:** This is the burstiness signal discussed in NLP research on AI detection. It does not require a language model — a proxy can be computed from syllable count per word, average dependency depth (if a parser is available), or simply the coefficient of variation of words-per-clause across sentences.

**Implementation sketch:**
- Compute syllable counts per word per sentence (sum as a complexity proxy).
- Measure the coefficient of variation (std / mean) of per-sentence complexity.
- Low CoV → uniform complexity → AI-like. Map onto [0,1] with an appropriate cap.

**Dependency:** Requires either a syllable counter library (`pyphen`) or an NLP parser (`spaCy`). No external API needed.

---

#### Future Feature 4: Model-Based Perplexity Scoring

**What:** Pass the submitted text through a small open-weight reference language model (e.g., GPT-2) and measure the average log-probability of each token. AI-generated text tends to be "easy" for language models — i.e., low perplexity — because it was itself produced by a model that samples from similar high-probability regions.

**Why this fixes the gap:** Perplexity scoring is the basis of tools like DetectGPT and GPTZero. It is fundamentally different from surface heuristics because it measures whether a model would have predicted this exact text, not just whether it uses AI vocabulary patterns.

**Tradeoff:**
- More accurate for longer texts, weaker on texts under 100 words.
- Requires a model inference call (~100ms on CPU for small models).
- Adds a dependency (`transformers`, `torch`).
- Out-of-scope for the current heuristic-based milestone, but the most impactful single improvement available.

---

#### Summary Table

| Feature | Signal | Fixes | Dependency |
|---|---|---|---|
| Vocabulary formality score | Signal 1 | TTR blindspot for modern AI | Expanded word list |
| Structural template detection | Signal 2 | Structural uniformity missed by repetition sub-signals | None |
| Sentence perplexity uniformity | New Signal 3 | Burstiness — uniform complexity in AI text | `pyphen` or `spaCy` |
| Model-based perplexity scoring | New Signal 4 | Fundamental LLM probability signature | `transformers`, GPU optional |

The formality score and structural template detection can be implemented within the existing heuristic framework. Perplexity uniformity is a medium-cost addition. Model-based scoring is the highest-impact but highest-cost improvement and is best treated as a v2 milestone.

---

## 33. Rate Limiting

Rate limiting is enforced per client IP address using [SlowAPI](https://github.com/laurentS/slowapi), the FastAPI equivalent of Flask-Limiter. Limits are applied at the endpoint level and stored in in-process memory (suitable for a single-worker server; swap in a Redis backend for multi-worker deployments).

### Limits in Effect

| Endpoint | Limit | Window |
|---|---|---|
| `POST /api/v1/submissions` | 10 requests | per minute |
| `POST /api/v1/submissions` | 100 requests | per day |
| `POST /api/v1/submissions/{id}/appeals` | 5 requests | per hour |

When a limit is exceeded the server returns:

```
HTTP 429 Too Many Requests
{"error": "Rate limit exceeded: 10 per 1 minute"}
```

### Reasoning

**Submissions — 10 per minute**

A writer submitting their own work would rarely click "submit" more than once or twice a minute. Ten requests per minute gives generous headroom for rapid iteration (paste → edit → resubmit) while stopping a script that floods the endpoint in a tight loop. A typical automated scraper running at maximum speed would hit this limit within the first second; a real user would never notice it.

**Submissions — 100 per day**

Even a very active creator revising and resubmitting a piece dozens of times across a full day would stay well under 100. The daily cap is the second line of defence: it catches slow-burn abuse that stays under the per-minute limit by spacing requests out, and it bounds the number of audit log entries any single IP can generate in a 24-hour period.

**Appeals — 5 per hour**

An appeal is a deliberate, human action — a creator who genuinely disagrees with a result would typically write one appeal, not five. Five per hour is permissive enough to allow testing and edge-case scenarios while making bulk appeal creation from a script expensive. A lower limit was considered (1 per hour) but rejected because it would frustrate developers iterating during testing. The appeals endpoint uses a **shared limit scope** so that the 5/hour budget is counted across all submission IDs for a given IP — without this, the per-URL keying used by SlowAPI would give each unique submission URL its own independent 5/hour bucket, effectively removing the limit for a client submitting many appeals against different submissions.

### Implementation Notes

- The shared `Limiter` instance lives in `app/services/limiter.py` and is imported by both routers and registered on `app.state` in `main.py`.
- `@limiter.limit("10/minute")` and `@limiter.limit("100/day")` are stacked on the submission handler; SlowAPI enforces both simultaneously.
- `@limiter.shared_limit("5/hour", scope="appeals")` is used on the appeal handler instead of `@limiter.limit()` to ensure all appeal URLs share one bucket per IP.
- Both handlers declare `request: Request` as their first parameter, which is required by SlowAPI to inspect the incoming request.
- Tests reset the in-memory storage before each test via a `conftest.py` autouse fixture so that rate-limit counters do not bleed between test cases.

---

## 34. Rate Limiting — Live Verification

The following output was captured by sending 12 rapid POST requests to a running server while the 10-per-minute limit was active. Requests 1–10 succeed; requests 11 and 12 are rejected.

**Note:** macOS reserves port 5000 for AirPlay. The server was started on port 8000:

```
uvicorn app.main:app --port 8000
```

**Command run:**

```bash
for i in $(seq 1 12); do
  STATUS=$(curl -s -o /dev/null -w "%{http_code}" -X POST http://localhost:8000/api/v1/submissions \
    -H "Content-Type: application/json" \
    -d '{"creator_id": "ratelimit-test", "content_type": "blog_post",
         "content": "This is a test submission for rate limit testing purposes only, sent to verify the ten per minute cap is enforced."}')
  echo "Request $i: $STATUS"
done
```

**Output:**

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

**429 response body:**

```json
{"error": "Rate limit exceeded: 10 per 1 minute"}
```

Requests 1–10 return `201 Created`. Request 11 triggers the limit and returns `429 Too Many Requests`. Request 12 is also rejected. The limit resets after 60 seconds, at which point new submissions are accepted again.

---

## 35. Audit Log — Complete Format and Sample Entries

### Format

The audit log is written to `data/audit.jsonl` as newline-delimited JSON (one JSON object per line). Every entry is structured and machine-readable — no free-form console output. Two event types are written:

| Event type | When written |
|---|---|
| `attribution_decision` | Every time a submission is analyzed |
| `appeal_submitted` | Every time a creator files an appeal |

### Fields Captured Per Event

**`attribution_decision`**

| Field | Description |
|---|---|
| `timestamp` | ISO 8601 UTC timestamp |
| `event_type` | `"attribution_decision"` |
| `submission_id` | Unique content identifier (`sub_xxxxxxxx`) |
| `result` | Attribution result: `likely_ai`, `uncertain`, or `likely_human` |
| `ai_likelihood` | Combined AI score (0.0–1.0) |
| `confidence` | Confidence in the result (0.0–1.0) |
| `signal_difference` | Absolute difference between S1 and S2 scores |
| `disagreement_penalty` | Penalty applied when signal difference > 0.30 |
| `signals` | Array with both individual signal scores and full sub-signal details |
| `status` | Submission status at write time (`"analyzed"`) |

**`appeal_submitted`**

| Field | Description |
|---|---|
| `timestamp` | ISO 8601 UTC timestamp |
| `event_type` | `"appeal_submitted"` |
| `appeal_id` | Unique appeal identifier (`app_xxxxxx`) |
| `submission_id` | Links back to the original `attribution_decision` entry |
| `original_result` | The result at the time of the appeal |
| `original_confidence` | The confidence score at the time of the appeal |
| `creator_reason` | Creator's explanation verbatim |
| `new_status` | `"under_review"` |

**Whether an appeal was filed:** Because the log is append-only, appeal status is tracked by looking for an `appeal_submitted` entry with the same `submission_id` as the original `attribution_decision`. The `submission_id` is the join key between the two events.

---

### Sample Entries (4 submissions + 1 appeal)

The following entries were generated by submitting the four reference texts and filing one appeal. All fields were verified present by an automated checker.

---

**Entry 1 — Clearly AI-generated text**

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

*Note: This text scores `uncertain` rather than `likely_ai` — a known limitation documented in §29 and §32. The short length (43 words) keeps confidence at 0.44, below the 0.75 threshold.*

---

**Entry 2 — Clearly human-written text**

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

*High sentence-length variance (44.56), zero abstract vocabulary, zero transitions — both signals agree it reads as human-written. Confidence 0.79 ≥ 0.75 → label `likely_human`.*

---

**Entry 3 — Borderline: formal human writing**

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

*Result is `likely_human` but label is `uncertain` — confidence 0.66 < 0.75, so the gate prevents committing to a strong human label on only 43 words.*

---

**Entry 4 — Borderline: lightly edited AI output**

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

*Lightly edited AI loses the formulaic transitions and repetition that Signal 2 detects. S2 = 0.0, S1 = 0.29. The edit removed the patterns without adding natural stylistic irregularity. Documented as a known limitation in §31.*

---

**Entry 5 — Appeal filed against Entry 1**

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

*The `submission_id` links this appeal back to Entry 1. The original result and confidence are preserved verbatim. The submission status changed to `under_review` in the in-memory store.*
