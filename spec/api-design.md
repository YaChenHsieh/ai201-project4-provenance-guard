# Provenance Guard — API Design

This document defines the API contract for **Provenance Guard**, a backend attribution-analysis system for creative-sharing platforms. The system accepts text-based creative work, analyzes the content with multiple detection signals, returns an attribution result with confidence, generates a reader-facing transparency label, stores the decision, and writes the event to a structured audit log.

Provenance Guard does **not** prove authorship. Its output is an automated estimate. Because AI-text detection can produce false positives and false negatives, the API is designed to communicate uncertainty clearly and support a creator appeal workflow.

---

## 1. API Overview

The first version of the API supports three main workflows:

1. Submit creative text for attribution analysis.
2. Appeal a classification decision.
3. Optionally retrieve a previous submission or recent audit events for demonstration and review.

The core submission endpoint returns:

- a unique submission ID,
- the current submission status,
- the final attribution result,
- the combined AI-likelihood score,
- the confidence score,
- the reader-facing transparency label,
- the individual detection signal outputs,
- and a timestamp.

---

## 2. Core Endpoints

| Method | Endpoint | Purpose | Required for first version |
| :--- | :--- | :--- | :---: |
| `POST` | `/api/v1/submissions` | Submit text for attribution analysis | Yes |
| `POST` | `/api/v1/submissions/{submission_id}/appeals` | Submit a creator appeal | Yes |
| `GET` | `/api/v1/submissions/{submission_id}` | Retrieve one stored submission decision | Optional |
| `GET` | `/api/v1/log` | Retrieve recent audit events | Optional |

---

## 3. Content Submission Endpoint

### HTTP Request

```http
POST /api/v1/submissions
```

### Purpose

Accept a piece of text-based creative content, analyze it with two detection signals, calculate an AI-likelihood score and confidence score, select a transparency label, store the decision, write an audit event, and return the full attribution response.

### Authentication

The first course-project version does not require a finalized authentication system. The endpoint may be protected later with platform authentication or account-based limits, but the planned first implementation focuses on request validation, IP-based rate limiting, detection, storage, labels, appeals, and audit logging.

### Content Type

```http
Content-Type: application/json
```

### Success Status Code

```http
201 Created
```

`201 Created` is recommended because a successful request creates a new submission record and attribution decision.

---

## 4. Request Headers

| Header Name | Required | Description | Example Value |
| :--- | :---: | :--- | :--- |
| `Content-Type` | Yes | Indicates that the request body contains JSON. | `application/json` |

Optional production versions may add an `Authorization` header, but it is not required by the current planning document.

---

## 5. Request Body

### Request Body Schema

| Field | Type | Required | Description | Example Value |
| :--- | :--- | :---: | :--- | :--- |
| `title` | string or null | No | Optional title of the submitted creative work. Empty titles are stored as `null`. | `"The Midnight Owl"` |
| `content` | string | Yes | Full text content to be analyzed. | `"Deep in the forest, an owl waited beneath the silver moon."` |
| `creator_id` | string or null | No | Optional platform identifier for the creator. | `"creator_123"` |

### Important Design Choice

The request body does **not** require a `content_type` field in the first version because the planning document defines the system broadly for poems, short stories, blog posts, song lyrics, essays, and other text-based content without making content type part of the required API contract.

### Validation Rules

- `content` is required.
- `content` cannot be empty after trimming whitespace.
- `content` must contain at least 10 characters.
- `content` cannot exceed 20,000 characters.
- Leading and trailing whitespace will be removed.
- Empty or whitespace-only `title` values will be stored as `null`.
- `creator_id` is optional.

---

## 6. Request Example

```http
POST /api/v1/submissions HTTP/1.1
Host: localhost:8000
Content-Type: application/json
```

```json
{
  "title": "The Midnight Owl",
  "content": "Deep in the forest, an owl waited beneath the silver moon.",
  "creator_id": "creator_123"
}
```

### cURL Example

```bash
curl -X POST "http://localhost:8000/api/v1/submissions" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "The Midnight Owl",
    "content": "Deep in the forest, an owl waited beneath the silver moon.",
    "creator_id": "creator_123"
  }'
```

---

## 7. Submission Processing Flow

When the submission endpoint receives a request, the backend performs these steps:

1. Validate the submitted `title`, `content`, and optional `creator_id`.
2. Check whether the requester has exceeded the IP-based rate limit.
3. Normalize the content for analysis.
4. Run Signal 1: `stylometric_consistency`.
5. Run Signal 2: `pattern_repetition`.
6. Convert each signal result into an AI-likelihood score from `0.0` to `1.0`.
7. Combine the two scores into one `ai_likelihood` score.
8. Classify the result as `likely_ai`, `likely_human`, or `uncertain`.
9. Calculate a separate confidence score.
10. Select the appropriate reader-facing transparency label.
11. Store the decision in the database.
12. Append the attribution decision to `data/audit.jsonl`.
13. Return the complete API response.

---

## 8. Detection Signal Output

Each detection signal returns an AI-likelihood score between `0.0` and `1.0`.

A higher `ai_likelihood` means the signal found stronger evidence associated with AI-like writing patterns. A higher score does **not** prove AI authorship.

### Signal 1: Stylometric Consistency

This signal measures statistical writing characteristics such as average sentence length, sentence-length variance, lexical diversity, ratio of unique words to total words, punctuation frequency, and paragraph-length consistency.

Example signal output:

```json
{
  "name": "stylometric_consistency",
  "ai_likelihood": 0.68,
  "details": {
    "average_sentence_length": 18.4,
    "sentence_length_variance": 3.2,
    "lexical_diversity": 0.46
  }
}
```

### Signal 2: Pattern and Repetition Analysis

This signal measures repetitive or formulaic language, such as repeated phrases, repeated sentence openings, overused transition phrases, repeated grammatical structures, repeated conclusion patterns, and overly balanced lists or paragraphs.

Example signal output:

```json
{
  "name": "pattern_repetition",
  "ai_likelihood": 0.74,
  "details": {
    "formulaic_transition_count": 5,
    "repeated_phrase_count": 4,
    "repeated_sentence_openings": 3
  }
}
```

---

## 9. Signal Aggregation

The first implementation combines the two signal scores using an equal-weight average:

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

Both signals initially receive equal weight because there is not enough evaluation data yet to justify giving one signal more influence.

---

## 10. Attribution Classification

The combined AI score is converted into one of three attribution results.

| Combined AI Score | Attribution Result |
| ---: | :--- |
| `0.70–1.00` | `likely_ai` |
| `0.31–0.69` | `uncertain` |
| `0.00–0.30` | `likely_human` |

The uncertain range is intentionally wide because automated AI-text detection should not force borderline content into a binary AI/human label.

---

## 11. Confidence Scoring

The `ai_likelihood` score and the `confidence` score represent different ideas:

- `ai_likelihood` shows the direction of the evidence.
- `confidence` shows how strongly the available signals support the returned result.

Confidence considers:

1. How far the combined AI score is from the uncertain center of `0.50`.
2. How closely the two detection signals agree.
3. Whether the content is long enough for meaningful analysis.
4. Whether the two signals strongly conflict.

Planned calculation:

```text
distance_confidence = abs(combined_ai_score - 0.50) × 2

signal_difference = abs(stylometric_score - pattern_score)

signal_agreement = 1 - signal_difference

length_factor = min(content_word_count / 100, 1.0)

if signal_difference > 0.30:
    disagreement_penalty = 0.20
else:
    disagreement_penalty = 0.00

confidence =
    distance_confidence × 0.50
    + signal_agreement × 0.30
    + length_factor × 0.20
    - disagreement_penalty
```

The final confidence value is limited to the range `0.0–1.0`.

### Confidence Behavior

- Strong agreement between both signals should increase confidence.
- Strong disagreement between signals should reduce confidence.
- Very short content should reduce confidence.
- A borderline score such as `0.51` should not receive the same label as a strong score such as `0.95`.
- A result with confidence below `0.75` should usually receive the uncertain transparency label or be treated cautiously.

---

## 12. Transparency Labels

The transparency label is the plain-language text displayed to readers. It must not claim that the system has proven authorship.

### Label Selection Rules

| Internal Result | Additional Requirement | Label Variant |
| :--- | :--- | :--- |
| `likely_ai` | `ai_likelihood >= 0.70` and `confidence >= 0.75` | `likely_ai` |
| `likely_human` | `ai_likelihood <= 0.30` and `confidence >= 0.75` | `likely_human` |
| `uncertain` | Score is between `0.31–0.69`, signals disagree, content is too short, or confidence is below `0.75` | `uncertain` |

### High-Confidence AI Label

Used when the internal classification is `likely_ai` and confidence is at least `0.75`.

```text
Possible AI assistance detected: Our automated analysis found strong signals that AI tools may have been used to create or substantially revise this content. This result is an estimate, not proof of authorship.
```

### High-Confidence Human Label

Used when the internal classification is `likely_human` and confidence is at least `0.75`.

```text
Likely human-created: Our automated analysis found strong signals consistent with human-written content. This result is an estimate and does not verify authorship.
```

### Uncertain Label

Used for borderline, low-confidence, short-content, or signal-disagreement cases.

```text
Attribution uncertain: Our automated analysis could not confidently determine whether AI tools were involved. This content should not be treated as confirmed AI-generated or confirmed human-created.
```

---

## 13. Successful Submission Response

### Response Body Schema

| Field | Type | Description |
| :--- | :--- | :--- |
| `submission_id` | string | Unique identifier created for the submitted content. |
| `status` | string | Current submission status. |
| `attribution` | object | Final result, AI-likelihood score, and confidence score. |
| `transparency_label` | object | Reader-facing label variant and exact label text. |
| `signals` | array | Individual detection signal outputs. |
| `created_at` | string | ISO 8601 timestamp for the attribution decision. |

### Possible `attribution.result` Values

| Value | Meaning |
| :--- | :--- |
| `likely_ai` | The combined signals strongly lean toward AI involvement. |
| `likely_human` | The combined signals strongly lean toward human-written content. |
| `uncertain` | The signals do not provide enough support for a strong attribution. |

### Possible Submission Status Values

| Status | Meaning |
| :--- | :--- |
| `analyzed` | Initial analysis is complete. |
| `under_review` | The creator submitted an appeal. |
| `review_completed` | A human reviewer completed the appeal. |
| `analysis_failed` | The detection pipeline could not complete. |

The required first implementation should support at least `analyzed` and `under_review`.

---

## 14. Successful Submission Response Example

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
      "ai_likelihood": 0.72,
      "details": {
        "average_sentence_length": 18.4,
        "sentence_length_variance": 3.2,
        "lexical_diversity": 0.46
      }
    },
    {
      "name": "pattern_repetition",
      "ai_likelihood": 0.44,
      "details": {
        "formulaic_transition_count": 2,
        "repeated_phrase_count": 1,
        "repeated_sentence_openings": 1
      }
    }
  ],
  "created_at": "2026-06-24T20:30:00Z"
}
```

---

## 15. Additional Submission Response Examples

### High-Confidence AI Example

```json
{
  "submission_id": "sub_a214ff",
  "status": "analyzed",
  "attribution": {
    "result": "likely_ai",
    "ai_likelihood": 0.91,
    "confidence": 0.89
  },
  "transparency_label": {
    "variant": "likely_ai",
    "text": "Possible AI assistance detected: Our automated analysis found strong signals that AI tools may have been used to create or substantially revise this content. This result is an estimate, not proof of authorship."
  },
  "signals": [
    {
      "name": "stylometric_consistency",
      "ai_likelihood": 0.88,
      "details": {
        "average_sentence_length": 19.1,
        "sentence_length_variance": 2.7,
        "lexical_diversity": 0.43
      }
    },
    {
      "name": "pattern_repetition",
      "ai_likelihood": 0.94,
      "details": {
        "formulaic_transition_count": 7,
        "repeated_phrase_count": 5,
        "repeated_sentence_openings": 4
      }
    }
  ],
  "created_at": "2026-06-24T20:35:00Z"
}
```

### High-Confidence Human Example

```json
{
  "submission_id": "sub_b818aa",
  "status": "analyzed",
  "attribution": {
    "result": "likely_human",
    "ai_likelihood": 0.18,
    "confidence": 0.84
  },
  "transparency_label": {
    "variant": "likely_human",
    "text": "Likely human-created: Our automated analysis found strong signals consistent with human-written content. This result is an estimate and does not verify authorship."
  },
  "signals": [
    {
      "name": "stylometric_consistency",
      "ai_likelihood": 0.20,
      "details": {
        "average_sentence_length": 12.6,
        "sentence_length_variance": 11.8,
        "lexical_diversity": 0.72
      }
    },
    {
      "name": "pattern_repetition",
      "ai_likelihood": 0.16,
      "details": {
        "formulaic_transition_count": 0,
        "repeated_phrase_count": 0,
        "repeated_sentence_openings": 0
      }
    }
  ],
  "created_at": "2026-06-24T20:36:00Z"
}
```

---

## 16. Appeal Endpoint

### HTTP Request

```http
POST /api/v1/submissions/{submission_id}/appeals
```

### Purpose

Allow a creator to contest an attribution decision. The system records the appeal reason, preserves the original result and confidence score, changes the submission status to `under_review`, and writes a separate appeal event to the audit log.

Automated reclassification is not included in the first version. The appeal workflow exists to preserve the creator's objection and mark the case for human review.

### Request Body Schema

| Field | Type | Required | Description | Example Value |
| :--- | :--- | :---: | :--- | :--- |
| `creator_id` | string or null | No | Optional identifier for the creator submitting the appeal. | `"creator_123"` |
| `reason` | string | Yes | Creator's explanation for why the decision should be reviewed. | `"The repeated structure is intentional and part of the poem's style."` |

### Appeal Request Example

```json
{
  "creator_id": "creator_123",
  "reason": "I wrote this poem myself over several drafts. The repeated structure is an intentional stylistic choice."
}
```

### Appeal Processing Steps

1. Verify that the original submission exists.
2. Validate that the appeal reason is not empty.
3. Save the creator's appeal reason.
4. Preserve the original attribution result and confidence score.
5. Preserve the individual signal scores for review.
6. Change the submission status to `under_review`.
7. Write an `appeal_submitted` event to the audit log.
8. Return the appeal ID and updated submission status.

### Successful Appeal Response

```json
{
  "appeal_id": "app_9c4012",
  "submission_id": "sub_7f21c8",
  "status": "under_review",
  "message": "Your appeal has been recorded and the submission is now under review.",
  "created_at": "2026-06-24T20:45:00Z"
}
```

---

## 17. Optional Read Endpoints

### Retrieve One Submission

```http
GET /api/v1/submissions/{submission_id}
```

Returns the original decision, signal scores, transparency label, current status, and appeal information.

### Retrieve Recent Audit Events

```http
GET /api/v1/log
```

Returns recent audit events. For privacy and performance, the endpoint may return only the most recent 100 entries.

---

## 18. Rate Limiting

The submission endpoint uses IP-based rate limiting:

```text
10 submissions per minute per IP address
100 submissions per day per IP address
```

The appeal endpoint uses a lower limit:

```text
5 appeals per hour per IP address
```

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

In a production system, rate limits should ideally use authenticated account IDs in addition to IP addresses.

---

## 19. Error Response Format

FastAPI and Pydantic may return validation errors in their default format. For custom application errors, the project can use this simple structure:

```json
{
  "detail": "Human-readable explanation of the error."
}
```

For endpoints that need more detail, this expanded structure may be used:

```json
{
  "error": "error_code",
  "message": "Human-readable explanation of the error.",
  "details": {}
}
```

---

## 20. HTTP Status Codes

### Submission Endpoint Errors

| Status Code | Situation |
| ---: | :--- |
| `400` | Empty or invalid content |
| `422` | Request does not match the expected schema |
| `429` | Rate limit exceeded |
| `500` | Unexpected analysis, storage, or audit-log failure |

### Appeal Endpoint Errors

| Status Code | Situation |
| ---: | :--- |
| `400` | Appeal reason is empty |
| `404` | Submission does not exist |
| `409` | An active appeal already exists |
| `429` | Appeal rate limit exceeded |
| `500` | Appeal could not be stored or logged |

---

## 21. Error Examples

### Empty Content

```json
{
  "detail": "Content cannot be empty."
}
```

### Validation Error

```json
{
  "error": "validation_error",
  "message": "The submitted request contains invalid fields.",
  "details": {
    "content": "Content must contain at least 10 characters."
  }
}
```

### Rate Limit Exceeded

```json
{
  "detail": "Rate limit exceeded. Please try again later."
}
```

### Submission Not Found

```json
{
  "detail": "Submission does not exist."
}
```

### Duplicate Active Appeal

```json
{
  "detail": "An active appeal already exists for this submission."
}
```

---

## 22. Audit Log Design

The audit log uses JSON Lines format.

File:

```text
data/audit.jsonl
```

Each line contains one complete JSON object. The raw submitted content should **not** be written to the audit log because creative submissions may contain private or copyrighted material.

### Attribution Decision Event Example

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

### Required Decision Log Fields

Every attribution-decision log entry should include:

- timestamp,
- event type,
- submission ID,
- attribution result,
- AI-likelihood score,
- confidence score,
- signal names,
- individual signal scores,
- and submission status.

### Required Appeal Log Fields

Every appeal log entry should include:

- timestamp,
- appeal ID,
- submission ID,
- original result,
- original confidence,
- creator's reasoning,
- and updated submission status.

---

## 23. Graceful Degradation Rules

### Invalid or Too-Short Content

If the submitted content is empty or below the minimum length, the API should return a validation error. If the content is technically valid but too short for meaningful analysis, the detection pipeline should reduce confidence and usually return `uncertain`.

### Signal Failure

If one detection signal fails:

1. Record the failure in the audit log.
2. Do not silently treat the failed signal as `0`.
3. Use the remaining signal only if the response clearly indicates reduced confidence.
4. Prefer an `uncertain` classification.
5. Include which signal failed in internal response data or logs.

Example reduced-confidence response:

```json
{
  "submission_id": "sub_failed_signal",
  "status": "analyzed",
  "attribution": {
    "result": "uncertain",
    "ai_likelihood": 0.52,
    "confidence": 0.32
  },
  "transparency_label": {
    "variant": "uncertain",
    "text": "Attribution uncertain: Our automated analysis could not confidently determine whether AI tools were involved. This content should not be treated as confirmed AI-generated or confirmed human-created."
  },
  "signals": [
    {
      "name": "stylometric_consistency",
      "ai_likelihood": 0.52
    }
  ],
  "warning": "One analysis signal was unavailable.",
  "created_at": "2026-06-24T20:50:00Z"
}
```

### Database Failure

If the database write fails, return a `500` response. The API should not present an unstored attribution decision as successfully completed.

### Audit-Log Failure

The database is the primary record, but the project requires a structured audit log. If the audit log cannot be written, the system should return a failure rather than silently losing the audit event.

---

## 24. Database Fields Reflected by the API

### Submissions Table

| Field | Type | Description |
| :--- | :--- | :--- |
| `submission_id` | string | Unique submission identifier |
| `creator_id` | string or null | Optional creator identifier |
| `title` | string or null | Content title |
| `content` | text | Original submitted text |
| `result` | string | `likely_ai`, `likely_human`, or `uncertain` |
| `ai_likelihood` | float | Combined AI score |
| `confidence` | float | Confidence in the result |
| `label_variant` | string | Transparency-label variant |
| `label_text` | text | Exact displayed transparency label |
| `signals_json` | JSON/text | Individual signal outputs |
| `status` | string | Current submission status |
| `created_at` | datetime | Initial analysis time |
| `updated_at` | datetime | Last status update |

### Appeals Table

| Field | Type | Description |
| :--- | :--- | :--- |
| `appeal_id` | string | Unique appeal identifier |
| `submission_id` | string | Related submission |
| `creator_id` | string or null | Creator submitting the appeal |
| `reason` | text | Creator's explanation |
| `original_result` | string | Classification at appeal time |
| `original_confidence` | float | Confidence at appeal time |
| `status` | string | Appeal review status |
| `created_at` | datetime | Appeal creation time |

---

## 25. FastAPI Documentation Target

If implemented with FastAPI, the OpenAPI documentation will be generated automatically.

### Swagger UI

```text
http://localhost:8000/docs
```

### ReDoc

```text
http://localhost:8000/redoc
```

### OpenAPI JSON

```text
http://localhost:8000/openapi.json
```

The FastAPI implementation should define:

- Pydantic request models,
- Pydantic response models,
- field descriptions,
- example request bodies,
- example response bodies,
- endpoint summaries,
- success status codes,
- and documented error responses.

Swagger is useful for testing and demonstration, but the canonical project documentation should still be committed in `api-design.md`, `planning.md`, `README.md`, source code, tests, and the structured audit log.

---

## 26. Open Design Decisions

The planning document already fixes the major API contract. The remaining implementation details are:

- whether to use SQLAlchemy or Python `sqlite3`,
- whether optional read endpoints will be implemented,
- whether custom error objects or FastAPI default errors will be used consistently,
- whether production authentication will be added later,
- and whether signal weights should be adjusted after evaluation.

The API should not reintroduce required fields or labels that conflict with the planning document.
