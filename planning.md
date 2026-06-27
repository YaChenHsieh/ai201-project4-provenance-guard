# Provenance Guard — Project Planning

## 1. Project Overview

Provenance Guard is a backend attribution analysis system designed for platforms where users share original creative work, such as poems, short stories, blog posts, song lyrics, essays, and other text-based content.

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

## 3. Proposed Technology Stack

| Component | Technology | Reason |
| :--- | :--- | :--- |
| API framework | FastAPI | Provides typed request validation, automatic API documentation, and simple endpoint development |
| Data validation | Pydantic | Validates request and response structures |
| Database | SQLite | Lightweight and appropriate for a local course project |
| ORM / database access | SQLAlchemy or Python `sqlite3` | Stores submissions and appeals |
| Audit log | JSON Lines (`audit.jsonl`) | Human-readable and easy to inspect one event per line |
| Rate limiting | SlowAPI | Integrates with FastAPI and supports IP-based limits |
| Testing | Pytest and FastAPI TestClient | Tests endpoints, scoring, appeals, and rate limits |
| Text analysis | Python standard library and optional NLP utilities | Keeps the detection pipeline explainable and inexpensive |

---

## 4. High-Level System Architecture

```mermaid
flowchart TD
    A[Client submits text] --> B[POST /api/v1/submissions]
    B --> C[Request validation]
    C --> D[Rate limit check]
    D --> E[Text preprocessing]

    E --> F[Signal 1: Stylometric Consistency]
    E --> G[Signal 2: Pattern and Repetition Analysis]

    F --> H[Score Aggregator]
    G --> H

    H --> I[Combined AI Likelihood]
    H --> J[Confidence Score]

    I --> K[Final Attribution Result]
    J --> K

    K --> L[Transparency Label Generator]
    L --> M[Save Submission Decision]
    M --> N[Write Audit Log]
    N --> O[Return API Response]

    P[Creator submits appeal] --> Q[POST /api/v1/submissions/id/appeals]
    Q --> R[Save Appeal Reason]
    R --> S[Change Status to under_review]
    S --> T[Write Appeal Audit Event]
```

When a creator submits text, the request first passes through validation and rate limiting before the content is preprocessed and analyzed by two detection signals: stylometric consistency and pattern/repetition analysis. The signal outputs are combined into an AI-likelihood score, converted into a confidence-aware attribution result, translated into a reader-facing transparency label, saved in the database, and written to the audit log.

If a creator disagrees with the result, they can submit an appeal through the appeal endpoint. The system records the appeal reason, preserves the original result and confidence score, changes the submission status to under_review, and writes a separate appeal event to the audit log.

---

## 5. Core Processing Flow

When content is submitted, the system will perform the following steps:

1. Validate the submitted title, content, and optional creator ID.
2. Check whether the requester has exceeded the rate limit.
3. Normalize the content for analysis.
4. Run the content through each detection signal.
5. Convert each signal result into a score between `0.0` and `1.0`.
6. Combine the signal scores into one AI-likelihood score.
7. Determine whether the result is:
   - `likely_ai`
   - `likely_human`
   - `uncertain`
8. Calculate a confidence score.
9. Select the appropriate reader-facing transparency label.
10. Store the decision in the database.
11. Append the decision to the structured audit log.
12. Return the complete attribution response.

---

## 6. Multi-Signal Detection Pipeline

The detection pipeline will analyze each submitted text using two distinct signals before producing a final attribution result. A single signal is not enough because any one writing feature can be misleading. The goal is not to prove authorship, but to collect multiple pieces of evidence and represent uncertainty clearly.

### 6.1 Signal One: Stylometric Consistency

#### What This Signal Measures

The stylometric consistency signal examines statistical writing characteristics, including:

- Average sentence length
- Sentence-length variance
- Lexical diversity
- Ratio of unique words to total words
- Punctuation frequency
- Paragraph-length consistency

#### Why This Property May Differ Between Human and AI Writing

Some machine-generated text may have highly consistent sentence structures, predictable paragraph sizes, or unusually uniform writing patterns. Human creative writing often contains more irregular sentence lengths, varied rhythms, and stylistic shifts, especially in poems, stories, and personal essays.

This signal was chosen because it captures broad statistical patterns in writing style rather than looking for specific words or phrases.

#### Blind Spots and Limitations

This signal cannot independently determine authorship. Some human writers use very consistent sentence structures, especially in formal essays, instructional writing, or polished professional work. Non-native English writers may also use simpler or more consistent sentence patterns. At the same time, AI-generated text can be prompted to include irregular sentence lengths, unusual punctuation, or more varied vocabulary.

Because of these limitations, stylometric consistency should only be treated as one piece of evidence. It should not be used by itself to label content as AI-generated.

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

### 6.2 Signal Two: Pattern and Repetition Analysis

#### What This Signal Measures

The pattern and repetition signal examines repetitive or formulaic language, including:

- Repeated phrases
- Repeated sentence openings
- Overuse of transition phrases
- Repeated grammatical structures
- Repeated conclusion patterns
- Excessively balanced lists or paragraphs

Example transition phrases may include:

- “Furthermore”
- “In conclusion”
- “It is important to note”
- “On the other hand”
- “Ultimately”

The presence of one phrase will not automatically make content AI-like. The system will consider frequency, density, and combination of patterns.

#### Why This Property May Differ Between Human and AI Writing

Generated text may contain repetitive or template-like language even when its sentence-length statistics appear natural. It may reuse similar transitions, sentence openings, or balanced paragraph structures because language models often produce fluent, organized, and predictable text.

This signal captures a different type of evidence from the stylometric signal. Stylometric consistency focuses on statistical writing structure, while pattern and repetition analysis focuses on repeated textual patterns.

#### Blind Spots and Limitations

This signal cannot determine whether repetition is caused by AI generation or by an intentional human writing choice. Poetry, speeches, song lyrics, instructional writing, and formal academic writing may deliberately use repeated phrases, parallel sentence structures, or standard transition words.

In addition, AI-generated text can be prompted to avoid repetition and formulaic transitions. Therefore, a high pattern-repetition score should be treated only as supporting evidence and not as proof of AI involvement.

#### Example Output

```json
{
  "signal_name": "pattern_repetition",
  "ai_likelihood": 0.74,
  "details": {
    "formulaic_transition_count": 5,
    "repeated_phrase_count": 4,
    "repeated_sentence_openings": 3
  }
}
```

---

### 6.3 Why Multiple Signals Are Required

A single signal can be misleading.

For example:

- A poem may have short, repetitive lines intentionally.
- A professional human writer may use very consistent grammar.
- AI-generated text may be prompted to contain mistakes and irregular sentences.
- A short submission may not contain enough information for reliable analysis.
- A non-native English writer may use simpler sentence patterns that could look statistically “regular.”

Using multiple signals allows the system to compare different types of evidence.

If both signals point in the same direction, confidence can increase. If the signals disagree, the result should be treated as more uncertain.

---

## 7. Signal Aggregation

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

Both signals initially receive equal weight because there is not yet enough evaluation data to justify giving one signal more influence. The weights may be adjusted later if testing shows that one signal is consistently more reliable.

The system will also measure agreement between the two signals. When both signals point strongly in the same direction, confidence may increase. When the signals disagree, the system will reduce confidence and may return an `uncertain` classification.

---

## 8. Attribution Classification

The combined AI score will be converted into one of three attribution results.

| Combined AI Score | Attribution Result |
| ----------------: | :--- |
| `0.70–1.00` | `likely_ai` |
| `0.31–0.69` | `uncertain` |
| `0.00–0.30` | `likely_human` |

The uncertain range is intentionally wide because AI-text detection is not sufficiently reliable to force borderline content into a binary category.

These thresholds will be tested against sample human-written, AI-generated, and edited content.

---

## 9. Confidence Scoring

The attribution result and confidence score represent different concepts:

- **AI likelihood** indicates the direction of the evidence.
- **Confidence** indicates how strongly the available signals support the result.

The system should not treat the combined AI score as equally reliable in every case. A combined score based on two signals that strongly agree is more reliable than the same combined score based on two signals that strongly disagree.

Confidence will consider:

1. How far the combined AI score is from the uncertain center.
2. How closely the two detection signals agree.
3. Whether the submitted content is long enough for meaningful analysis.

A possible confidence calculation is:

```text
distance_confidence = abs(combined_ai_score - 0.50) × 2

signal_difference = abs(stylometric_score - pattern_score)

signal_agreement = 1 - signal_difference

length_factor = min(content_word_count / 100, 1.0)

The system will also apply an explicit disagreement penalty when the two signals strongly conflict:

if signal_difference > 0.30: 
    disagreement_penalty = 0.20 
else: 
    disagreement_penalty = 0.00

The final confidence score can be calculated as:

confidence =
    distance_confidence × 0.50
    + signal_agreement × 0.30
    + length_factor × 0.20
    - disagreement_penalty
```

The final value will be limited to the range `0.0–1.0`.

### Example A: Strong Agreement

```text
Stylometric score: 0.94
Pattern score:     0.90
Combined score:    0.92
Signal difference: 0.04
```

Both signals agree and the score is far from `0.50`, so confidence should be high.

### Example B: Signal Disagreement

```text
Stylometric score: 0.82
Pattern score:     0.35
Combined score:    0.585
Signal difference: 0.47
```

The combined score slightly leans toward AI involvement, but the two signals strongly disagree. Because the signal difference is greater than 0.30, the system applies a disagreement penalty. The final result should likely be uncertain rather than a high-confidence AI label.

### Example C: Very Short Content

```text
Content: "The moon remembers."
```

Even if the signals produce a score, the submission is too short for reliable analysis. The length factor will reduce the confidence.

A confidence score of `0.60` means the system has only moderate support for its attribution result. The signals may lean in one direction, but the evidence is not strong enough to treat the classification as high confidence. In this system, a result with confidence below `0.75` should usually receive an `uncertain` transparency label or be treated cautiously.

---

## 10. Anticipated Edge Cases

The system will handle some types of content poorly because the detection signals are based on writing patterns rather than verified authorship. These edge cases are important to identify before implementation because they should affect how the signals are tested and how confidence is calculated.

### Edge Case 1: Poetry with Repetition and Simple Vocabulary

A human-written poem may use repeated lines, repeated sentence openings, and simple vocabulary as an intentional artistic choice.

For example, a poem might repeat the phrase “I remember” at the beginning of every stanza. The pattern-and-repetition signal may treat this as formulaic language, and the stylometric signal may also see the simple vocabulary as low lexical diversity. Together, these signals could incorrectly push the content toward an AI-like score.

This case should not automatically produce a high-confidence AI label. The system should reduce confidence when the text is short, creative, or when the signals do not provide enough strong evidence.

### Edge Case 2: Formal or Template-Based Human Writing

A human writer may submit a formal essay, announcement, application statement, or instructional article that follows a predictable structure.

For example, a student essay may use phrases like “In conclusion,” “It is important to note,” and “On the other hand.” The pattern-and-repetition signal may detect these as formulaic transitions, while the stylometric signal may find consistent paragraph and sentence structure.

This could make human-written formal text appear more AI-like than it really is. To handle this, the system should avoid treating common transition phrases as strong evidence unless they appear frequently and in combination with other signals.

### Edge Case 3: AI-Generated Text Prompted to Sound Human

AI-generated text may be prompted to include irregular sentence lengths, casual wording, mistakes, or unusual punctuation.

For example, a user could ask an AI model to write a story that sounds messy, emotional, and personal. This may lower the stylometric AI score because the text no longer looks uniform or polished. It may also reduce obvious repetition.

In this case, the system may incorrectly classify AI-generated text as human-written or uncertain. This limitation shows why the system should not claim to prove authorship.

### Edge Case 4: Very Short Submissions

Very short submissions may not provide enough evidence for either signal.

For example:

```text
The moon remembers.
```

This text is too short to reliably measure sentence-length variance, lexical diversity, or repeated patterns. The system may still calculate a score, but the confidence should be low. Very short content should usually receive an `uncertain` label rather than a high-confidence AI or human label.

---

## 11. False Positive Scenario

A false positive occurs when the system incorrectly classifies human-written work as AI-assisted or AI-generated. This is one of the most important risks in this project because the system is dealing with creative work and attribution.

### Scenario

A human writer submits a poem that intentionally uses repeated lines and similar sentence openings. The repetition is part of the poem’s artistic style.

The pattern-and-repetition signal may assign a relatively high AI-likelihood score because it detects repeated phrases and regular structure. However, the stylometric signal may produce a lower score because the poem contains irregular sentence lengths, unusual punctuation, and varied vocabulary.

Example signal scores:

```text
Stylometric score: 0.38
Pattern score:     0.82
Combined AI score: 0.60
```

Although the combined score leans toward AI involvement, the two signals strongly disagree. This disagreement reduces the confidence score. Because the result is within the uncertain range and confidence is below the high-confidence threshold, the system returns:

```text
result: uncertain
```

The reader-facing label says:

> **Attribution uncertain:** Our automated analysis could not confidently determine whether AI tools were involved. This content should not be treated as confirmed AI-generated or confirmed human-created.

The system does not delete the content, penalize the creator, or claim that AI use has been proven.

### Creator Appeal

If the creator believes the classification is incorrect, they may submit an appeal through:

```http
POST /api/v1/submissions/{submission_id}/appeals
```

The creator can explain that the repetition was an intentional artistic choice. The system preserves the original result, confidence score, and individual signal scores, records the creator's explanation, changes the submission status to `under_review`, and creates an appeal event in the audit log.

Example appeal reason:

```text
I wrote this poem myself over several drafts. The repeated structure is intentional and part of the poem's style.
```

### How This Affects Milestone 2

This false-positive risk affects the detection-signal design in several ways:

- Neither signal may independently determine the final attribution.
- A single repeated phrase must not automatically produce a high AI score.
- Signal disagreement must lower confidence.
- Poetry, song lyrics, formal writing, and intentionally repetitive human writing must be included in signal tests.
- Short or insufficient content should produce an uncertain result rather than a high-confidence AI label.
- Signal outputs must include supporting measurements so reviewers can understand why the classification occurred.

---

## 12. Transparency Labels

The transparency label is the text displayed to readers of the creative platform.

The label must avoid presenting the result as proven fact. Because AI-text detection can produce false positives and false negatives, all labels should describe the result as an automated estimate rather than a verified authorship claim.

### 12.1 High-Confidence AI Label

Internal classification:

```text
likely_ai
```

Exact reader-facing text:

> **Possible AI assistance detected:** Our automated analysis found strong signals that AI tools may have been used to create or substantially revise this content. This result is an estimate, not proof of authorship.

This label is used when:

* The combined AI score is at least `0.70`.
* Confidence is at least `0.75`.

---

### 12.2 High-Confidence Human Label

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

### 12.3 Uncertain Label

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

## 13. Submission API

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

| Field | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `title` | String | No | Title of the submitted content |
| `content` | String | Yes | Text to be analyzed |
| `creator_id` | String | No | Platform identifier for the creator |

### Validation Rules

- `content` cannot be empty.
- `content` must contain at least 10 characters.
- `content` cannot exceed 20,000 characters.
- Leading and trailing whitespace will be removed.
- Empty titles will be stored as `null`.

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

| HTTP Status | Situation |
| ---: | :--- |
| `400` | Empty or invalid content |
| `422` | Request does not match the expected schema |
| `429` | Rate limit exceeded |
| `500` | Unexpected analysis or storage failure |

---

## 14. Submission Statuses

Each submission will have one of the following statuses:

| Status | Meaning |
| :--- | :--- |
| `analyzed` | Initial analysis is complete |
| `under_review` | The creator submitted an appeal |
| `review_completed` | A human reviewer completed the appeal |
| `analysis_failed` | The detection pipeline could not complete |

The required implementation will support at least `analyzed` and `under_review`.

---

## 15. Appeals Workflow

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

| HTTP Status | Situation |
| ---: | :--- |
| `404` | Submission does not exist |
| `400` | Appeal reason is empty |
| `409` | An active appeal already exists |
| `500` | Appeal could not be stored |

Automated reclassification will not be included in the first version. The purpose of the workflow is to preserve the creator's objection and mark the case for human review.

---

## 16. Optional Read Endpoints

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

## 17. Rate Limiting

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

## 18. Database Design

### 18.1 Submissions Table

| Field | Type | Description |
| :--- | :--- | :--- |
| `submission_id` | String | Unique submission identifier |
| `creator_id` | String / Null | Optional creator identifier |
| `title` | String / Null | Content title |
| `content` | Text | Original submitted text |
| `result` | String | `likely_ai`, `likely_human`, or `uncertain` |
| `ai_likelihood` | Float | Combined AI score |
| `confidence` | Float | Confidence in the result |
| `label_variant` | String | Transparency-label variant |
| `label_text` | Text | Exact displayed transparency label |
| `signals_json` | JSON/Text | Individual signal outputs |
| `status` | String | Current submission status |
| `created_at` | DateTime | Initial analysis time |
| `updated_at` | DateTime | Last status update |

### 18.2 Appeals Table

| Field | Type | Description |
| :--- | :--- | :--- |
| `appeal_id` | String | Unique appeal identifier |
| `submission_id` | String | Related submission |
| `creator_id` | String / Null | Creator submitting the appeal |
| `reason` | Text | Creator's explanation |
| `original_result` | String | Classification at appeal time |
| `original_confidence` | Float | Confidence at appeal time |
| `status` | String | Appeal review status |
| `created_at` | DateTime | Appeal creation time |

---

## 19. Audit Log Design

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

- Timestamp
- Event type
- Submission ID
- Attribution result
- AI-likelihood score
- Confidence score
- Signals used
- Individual signal scores
- Submission status

Every appeal log entry will include:

- Timestamp
- Appeal ID
- Submission ID
- Original result
- Original confidence
- Creator's reasoning
- Updated submission status

The raw content should not be written to the audit log because creative submissions may contain private or copyrighted material. The full content will remain in the submission database.

---

## 20. Proposed Project Structure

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

## 21. Error Handling and Graceful Degradation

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

## 22. Testing Plan

### 22.1 API Tests

Test that:

- A valid submission returns HTTP `200` or `201`.
- The response contains attribution, confidence, signals, and label text.
- Empty content is rejected.
- Oversized content is rejected.
- Unknown submission IDs return `404`.
- Rate-limit violations return `429`.

### 22.2 Signal Tests

Create controlled text examples for each signal.

Stylometric tests:

- Text with highly uniform sentence lengths
- Text with varied sentence lengths
- Text with high lexical diversity
- Text with low lexical diversity
- Human formal writing with consistent sentence structure

Pattern tests:

- Text with repeated sentence openings
- Text with repeated transition phrases
- Text with minimal repetition
- Creative poetry with intentional repetition
- Song lyrics or speeches with deliberate repeated structure

The poetry and song lyric cases are important because they demonstrate possible false positives.

### 22.3 Confidence Tests

Test that:

- Two high and similar signal scores produce high AI confidence.
- Two low and similar signal scores produce high human confidence.
- Conflicting signal scores produce lower confidence.
- A `0.51` score produces an uncertain label.
- A `0.95` score produces a high-confidence AI label.
- Very short content receives lower confidence.
- A false-positive-style poem receives lower confidence or an uncertain label instead of a high-confidence AI label.

### 22.4 Transparency-Label Tests

Confirm that:

- High-confidence AI results use the exact AI label text.
- High-confidence human results use the exact human label text.
- Borderline and low-confidence results use the uncertain label.
- Labels do not claim the analysis is proof.
- False-positive-risk cases avoid language that accuses the creator of dishonesty.

### 22.5 Appeal Tests

Test that:

- A valid appeal is stored.
- The creator's reason is preserved.
- The original result and confidence are preserved.
- Individual signal scores are preserved for review.
- Submission status changes to `under_review`.
- An audit event is created.
- Appeals for nonexistent submissions return `404`.
- Duplicate active appeals return `409`.

### 22.6 Audit-Log Tests

Confirm that:

- Every decision produces one audit entry.
- Every appeal produces one audit entry.
- The log is valid JSONL.
- Signal names and scores are included.
- Raw submitted content is not included in the log.
- At least three entries are visible in the final README demonstration.

---

## 23. Confidence Evaluation Plan

To determine whether confidence scores are meaningful, I will prepare several groups of test content:

1. Clearly human-written samples
2. Clearly AI-generated samples
3. Human-written text edited by AI
4. AI-generated text heavily edited by a human
5. Very short samples
6. Creative writing with deliberate repetition
7. Samples designed to make the two signals disagree
8. Human-written formal or template-based writing that could trigger false positives

For each sample, I will record:

- Expected category
- Stylometric score
- Pattern score
- Combined AI score
- Confidence
- Final transparency label

I will specifically compare examples around:

```text
0.51 confidence
0.70 confidence
0.95 confidence
```

The goal is not only to check whether the classification is correct. The goal is also to confirm that uncertain or conflicting evidence produces lower confidence than strong, consistent evidence.

A useful score should behave monotonically in clear cases: stronger agreement and stronger evidence should generally produce higher confidence.

---

## 24. Ethical and Fairness Considerations

AI-content detection may incorrectly flag:

- Non-native English writers
- Writers using simple vocabulary
- Writers following formal templates
- Writers with highly structured styles
- Poets using deliberate repetition
- Songwriters using repeated hooks or choruses
- People who use grammar or editing tools
- Very short submissions

For this reason:

- The system will not describe its output as proof.
- Borderline cases will receive an uncertain label.
- Creators will have access to an appeal workflow.
- Audit records will preserve how the decision was made.
- The transparency label will explain that the result is an estimate.
- The system will not automatically delete or punish content.
- Human review should be available for appealed cases.

---

## 25. AI Tool Plan

AI tools will be used as implementation support, not as the source of final project decisions. I will provide the AI tool with the relevant planning sections before each implementation milestone, ask it to generate a focused piece of code, and then test the output manually before integrating it into the full system.

### M3: Submission Endpoint and First Detection Signal

For Milestone 3, I will provide the AI tool with the following planning sections:

* `## 4. High-Level System Architecture`
* `## 5. Core Processing Flow`
* `## 6. Multi-Signal Detection Pipeline`
* `## 6.1 Signal One: Stylometric Consistency`
* `## 13. Submission API`

I will ask the AI tool to generate the basic web application skeleton and the first detection signal function. Since this planning document uses FastAPI as the proposed framework, I will ask for a FastAPI app skeleton. If the course starter code requires Flask instead, I will ask for the same structure using Flask and update the technology stack consistently.

The generated code should include:

* A basic app entry point
* A `POST /api/v1/submissions` endpoint
* Request validation for submitted text
* A `stylometric_consistency` function
* A response format that includes the first signal score and supporting measurements

Before wiring the signal fully into the endpoint, I will test the stylometric function directly with a few sample inputs:

* A text with very uniform sentence lengths
* A text with varied sentence lengths
* A short creative text
* A simple human-written paragraph

I will check whether the function returns a score between `0.0` and `1.0`, whether the supporting measurements are understandable, and whether the function does not crash on short or unusual input.

---

### M4: Second Detection Signal and Confidence Scoring

For Milestone 4, I will provide the AI tool with the following planning sections:

* `## 4. High-Level System Architecture`
* `## 6. Multi-Signal Detection Pipeline`
* `## 6.2 Signal Two: Pattern and Repetition Analysis`
* `## 7. Signal Aggregation`
* `## 8. Attribution Classification`
* `## 9. Confidence Scoring`
* `## 10. Anticipated Edge Cases`

I will ask the AI tool to generate the second detection signal function and the scoring logic. The generated code should include:

* A `pattern_repetition` function
* A signal aggregation function
* Confidence scoring logic
* Signal disagreement handling
* Classification into `likely_ai`, `likely_human`, or `uncertain`

I will verify the output by running several controlled examples through the scoring logic:

* Clearly AI-like text with repeated transitions and regular structure
* Clearly human-like text with varied sentence structure
* A poem with intentional repetition
* A very short submission
* A case where the two signals strongly disagree

I will check whether the scores vary meaningfully between clearly AI-like and clearly human-like samples. I will also confirm that disagreement between signals lowers confidence and that borderline cases return `uncertain` instead of a high-confidence label.

---

### M5: Production Layer, Labels, and Appeals

For Milestone 5, I will provide the AI tool with the following planning sections:

* `## 4. High-Level System Architecture`
* `## 11. False Positive Scenario`
* `## 12. Transparency Labels`
* `## 15. Appeals Workflow`
* `## 18. Database Design`
* `## 19. Audit Log Design`

I will ask the AI tool to generate the production-layer logic around labels, appeals, status updates, and audit logging. The generated code should include:

* Transparency label generation logic
* The exact three label variants from the planning document
* A `POST /api/v1/submissions/{submission_id}/appeals` endpoint
* Logic to preserve the original result and confidence score
* Logic to update the submission status to `under_review`
* Audit-log entries for attribution decisions and appeals

I will verify this milestone by testing that all three transparency label variants are reachable:

* High-confidence AI result
* High-confidence human result
* Uncertain result

I will also test the appeal workflow by submitting an appeal for an existing submission and checking that:

* The appeal reason is stored
* The original result and confidence are preserved
* The submission status changes to `under_review`
* An appeal event is written to the audit log
* Invalid submission IDs return an appropriate error

---

## 26. Implementation Order

### Milestone 1: Project Foundation

- Create the FastAPI application.
- Define request and response models.
- Add a health-check endpoint.
- Configure SQLite storage.

### Milestone 2: Detection Signals

- Implement stylometric analysis.
- Implement pattern and repetition analysis.
- Make each signal return a score and supporting measurements.
- Add tests for normal cases and false-positive-risk cases.
- Confirm that neither signal alone can force a high-confidence AI label.

### Milestone 3: Aggregation and Confidence

- Combine signal scores.
- Implement classification thresholds.
- Implement confidence calculation.
- Test signal agreement and disagreement.
- Test short-content uncertainty.

### Milestone 4: Submission Endpoint

- Implement `POST /api/v1/submissions`.
- Store the decision.
- Return signal details and transparency label.

### Milestone 5: Transparency Labels

- Add the three exact label variants.
- Test the label-selection rules.
- Confirm that labels communicate uncertainty.

### Milestone 6: Audit Logging

- Implement JSONL event logging.
- Record attribution decisions.
- Add a log-reading endpoint if time permits.

### Milestone 7: Appeals Workflow

- Implement the appeals table.
- Implement the appeal endpoint.
- Change submission status to `under_review`.
- Add appeal audit events.

### Milestone 8: Rate Limiting

- Add submission and appeal limits.
- Test HTTP `429` responses.

### Milestone 9: Evaluation and Documentation

- Run test samples through the pipeline.
- Save at least three audit-log entries.
- Document confidence behavior.
- Add endpoint examples to the README.
- Discuss limitations and false-positive risks.
