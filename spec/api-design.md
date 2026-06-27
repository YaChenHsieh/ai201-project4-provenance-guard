# Provenance Guard — API Design

This document defines the core API contract for **Provenance Guard**, a backend system that creative-sharing platforms can use to analyze user-submitted text, estimate whether the content is likely human-created or AI-generated, and return a reader-facing transparency label.

Provenance Guard provides probabilistic attribution analysis rather than definitive proof of authorship. The system is designed to support transparency, auditability, and appeal workflows while avoiding overly absolute claims.

---

## 1. Overview

The main API endpoint accepts text-based creative content, such as poems, short story excerpts, blog posts, or other written submissions.

For each submission, the system returns:

* a unique submission identifier,
* the creator identifier,
* the final attribution result,
* a confidence score,
* the reader-facing transparency label,
* the internal label variant,
* the individual detection signals used in the decision,
* the current decision status,
* and a timestamp for audit logging.

---

## 2. Content Submission Endpoint

### HTTP Request

```http
POST /api/v1/submissions
```

### Purpose

Submit text-based content for attribution analysis.

The endpoint validates the request, authenticates the caller, checks rate limits, runs the submitted text through the multi-signal detection pipeline, calculates a confidence score, selects the appropriate transparency label, stores the decision, writes the result to the audit log, and returns a structured response.

### Authentication

```http
Authorization: Bearer <JWT_TOKEN>
```

The bearer token is used to authenticate the calling platform or user.

### Content Type

```http
Content-Type: application/json
```

### Success Status Code

```http
201 Created
```

`201 Created` is used because a successful request creates a new submission record and a new attribution decision.

---

## 3. Request Headers

| Header Name     | Required | Description                                    | Example Value          |
| :-------------- | :------: | :--------------------------------------------- | :--------------------- |
| `Authorization` |    Yes   | Bearer token used to authenticate the caller.  | `Bearer eyJhbGciOi...` |
| `Content-Type`  |    Yes   | Indicates that the request body contains JSON. | `application/json`     |

---

## 4. Request Body

### Request Body Schema

| Field          | Type           | Required | Description                                               | Example Value                             |
| :------------- | :------------- | :------: | :-------------------------------------------------------- | :---------------------------------------- |
| `creator_id`   | string         |    Yes   | Unique identifier for the creator submitting the content. | `"creator_123"`                           |
| `content_type` | string         |    Yes   | Type of submitted text content.                           | `"poem"`                                  |
| `content`      | string         |    Yes   | Full text content to be analyzed for attribution signals. | `"The rain arrived without a warning..."` |
| `title`        | string or null |    No    | Optional title of the submitted creative work.            | `"Rain at Midnight"`                      |

### Supported `content_type` Values

```text
poem
short_story
blog_post
other
```

### Validation Rules

* `creator_id` must not be empty.
* `content_type` must be one of the supported values.
* `content` must not be empty.
* `content` must meet the configured minimum length.
* `content` must not exceed the configured maximum length.
* `title`, when provided, must be a string.
* Unknown request fields may be rejected depending on the final validation configuration.

The exact minimum and maximum content lengths will be finalized during implementation.

---

## 5. Request Example

```http
POST /api/v1/submissions HTTP/1.1
Host: localhost:8000
Authorization: Bearer eyJhbGciOi...
Content-Type: application/json
```

```json
{
  "creator_id": "creator_123",
  "content_type": "poem",
  "title": "Rain at Midnight",
  "content": "The rain arrived without a warning, tapping softly against the glass while the city slept beneath the streetlights."
}
```

### cURL Example

```bash
curl -X POST "http://localhost:8000/api/v1/submissions" \
  -H "Authorization: Bearer eyJhbGciOi..." \
  -H "Content-Type: application/json" \
  -d '{
    "creator_id": "creator_123",
    "content_type": "poem",
    "title": "Rain at Midnight",
    "content": "The rain arrived without a warning, tapping softly against the glass while the city slept beneath the streetlights."
  }'
```

---

## 6. Successful Response

### Response Body Schema

| Field                | Type   | Description                                                        |
| :------------------- | :----- | :----------------------------------------------------------------- |
| `submission_id`      | string | Unique identifier created for the submitted content.               |
| `creator_id`         | string | Creator identifier from the request.                               |
| `content_type`       | string | Type of submitted creative work.                                   |
| `attribution_result` | string | Final attribution classification.                                  |
| `confidence_score`   | number | Confidence score between `0.0` and `1.0`.                          |
| `label_variant`      | string | Internal identifier for the selected transparency label.           |
| `transparency_label` | string | Plain-language label shown to readers.                             |
| `signals`            | object | Structured output from each detection signal used in the decision. |
| `status`             | string | Current status of the attribution decision.                        |
| `created_at`         | string | ISO 8601 timestamp for the attribution decision.                   |

### Possible `attribution_result` Values

| Value          | Meaning                                                                                    |
| :------------- | :----------------------------------------------------------------------------------------- |
| `likely_ai`    | The combined signals provide strong evidence associated with AI-generated text.            |
| `likely_human` | The combined signals provide strong evidence associated with human-created text.           |
| `uncertain`    | The signals do not provide enough agreement or confidence to support a strong attribution. |

### Possible `label_variant` Values

| Label Variant           | Intended Use                                                               |
| :---------------------- | :------------------------------------------------------------------------- |
| `high_confidence_ai`    | Used when the system strongly supports a likely-AI result.                 |
| `high_confidence_human` | Used when the system strongly supports a likely-human result.              |
| `uncertain`             | Used when the result is near a decision boundary or when signals disagree. |

### Possible `status` Values

```text
completed
under_review
```

---

## 7. Successful Response Example

```json
{
  "submission_id": "sub_8f43c1a2",
  "creator_id": "creator_123",
  "content_type": "poem",
  "attribution_result": "uncertain",
  "confidence_score": 0.56,
  "label_variant": "uncertain",
  "transparency_label": "The origin of this content could not be determined with sufficient confidence.",
  "signals": {
    "stylometric_signal": {
      "score": 0.61,
      "details": {
        "sentence_length_variation": 0.42,
        "lexical_diversity": 0.67
      }
    },
    "language_pattern_signal": {
      "score": 0.51,
      "details": {
        "repetition_score": 0.48,
        "predictability_score": 0.54
      }
    }
  },
  "status": "completed",
  "created_at": "2026-06-24T20:30:00Z"
}
```

---

## 8. Additional Response Examples

### High-Confidence AI Example

```json
{
  "submission_id": "sub_1a91d02f",
  "creator_id": "creator_456",
  "content_type": "blog_post",
  "attribution_result": "likely_ai",
  "confidence_score": 0.95,
  "label_variant": "high_confidence_ai",
  "transparency_label": "This content is likely AI-generated based on a high-confidence automated analysis. This assessment may not be definitive.",
  "signals": {
    "stylometric_signal": {
      "score": 0.93,
      "details": {
        "sentence_length_variation": 0.15,
        "lexical_diversity": 0.44
      }
    },
    "language_pattern_signal": {
      "score": 0.97,
      "details": {
        "repetition_score": 0.89,
        "predictability_score": 0.96
      }
    }
  },
  "status": "completed",
  "created_at": "2026-06-24T20:31:00Z"
}
```

### High-Confidence Human Example

```json
{
  "submission_id": "sub_41bb7e90",
  "creator_id": "creator_789",
  "content_type": "short_story",
  "attribution_result": "likely_human",
  "confidence_score": 0.91,
  "label_variant": "high_confidence_human",
  "transparency_label": "This content is likely human-created based on a high-confidence automated analysis. This assessment does not verify authorship.",
  "signals": {
    "stylometric_signal": {
      "score": 0.12,
      "details": {
        "sentence_length_variation": 0.83,
        "lexical_diversity": 0.88
      }
    },
    "language_pattern_signal": {
      "score": 0.16,
      "details": {
        "repetition_score": 0.13,
        "predictability_score": 0.19
      }
    }
  },
  "status": "completed",
  "created_at": "2026-06-24T20:32:00Z"
}
```

---

## 9. Error Response Format

All API errors use a consistent JSON structure.

```json
{
  "error": "error_code",
  "message": "Human-readable explanation of the error.",
  "details": {}
}
```

---

## 10. HTTP Status Codes

| Status Code | Name                   | When It Is Returned                                                     |
| :---------: | :--------------------- | :---------------------------------------------------------------------- |
|    `201`    | Created                | The submission was accepted, analyzed, logged, and stored successfully. |
|    `400`    | Bad Request            | The JSON body is malformed or cannot be parsed.                         |
|    `401`    | Unauthorized           | The authentication token is missing or invalid.                         |
|    `413`    | Payload Too Large      | The submitted content exceeds the maximum allowed size.                 |
|    `415`    | Unsupported Media Type | The request does not use `application/json`.                            |
|    `422`    | Unprocessable Content  | The JSON is valid, but required fields or field values fail validation. |
|    `429`    | Too Many Requests      | The caller has exceeded the configured submission rate limit.           |
|    `500`    | Internal Server Error  | An unexpected server-side error occurred.                               |
|    `503`    | Service Unavailable    | The attribution pipeline is temporarily unavailable.                    |

---

## 11. Error Examples

### 400 Bad Request

Returned when the request body contains malformed JSON.

```json
{
  "error": "invalid_json",
  "message": "The request body must contain valid JSON.",
  "details": {}
}
```

### 401 Unauthorized

Returned when the bearer token is missing or invalid.

```json
{
  "error": "unauthorized",
  "message": "A valid bearer token is required to access this endpoint.",
  "details": {}
}
```

### 413 Payload Too Large

Returned when the submitted content exceeds the configured maximum length.

```json
{
  "error": "content_too_large",
  "message": "The submitted content exceeds the maximum allowed length.",
  "details": {
    "maximum_characters": 10000
  }
}
```

### 415 Unsupported Media Type

Returned when the request does not use the correct content type.

```json
{
  "error": "unsupported_media_type",
  "message": "The request must use the application/json content type.",
  "details": {}
}
```

### 422 Unprocessable Content

Returned when required fields are missing or invalid.

```json
{
  "error": "validation_error",
  "message": "The submitted request contains invalid fields.",
  "details": {
    "content": "Content must not be empty.",
    "content_type": "Supported values are poem, short_story, blog_post, and other."
  }
}
```

### 429 Too Many Requests

Returned when the caller exceeds the configured submission rate limit.

```json
{
  "error": "rate_limit_exceeded",
  "message": "Too many attribution requests. Please try again later.",
  "details": {
    "retry_after_seconds": 60
  }
}
```

Recommended response header:

```http
Retry-After: 60
```

### 500 Internal Server Error

Returned when an unexpected server-side error occurs.

```json
{
  "error": "internal_server_error",
  "message": "An unexpected error occurred while processing the submission.",
  "details": {}
}
```

### 503 Service Unavailable

Returned when the attribution pipeline is temporarily unavailable.

```json
{
  "error": "detection_service_unavailable",
  "message": "The attribution analysis service is temporarily unavailable. Please try again later.",
  "details": {}
}
```

---

## 12. Submission Processing Flow

When the endpoint receives a request, the backend performs the following steps:

1. Authenticate the request.
2. Validate the request headers.
3. Validate that the JSON request body is well-formed.
4. Validate the required fields.
5. Validate the submitted `content_type`.
6. Validate the content length.
7. Check the configured submission rate limit.
8. Generate a unique `submission_id`.
9. Run the submitted content through at least two distinct detection signals.
10. Normalize the individual signal scores.
11. Combine the signal scores into a final AI-likelihood score.
12. Calculate the attribution result.
13. Calculate the confidence score.
14. Select the appropriate transparency label.
15. Store the submission record and attribution decision.
16. Write the decision, confidence score, signal results, and label variant to the structured audit log.
17. Return the completed attribution response.

---

## 13. Detection Signal Output

The `signals` object contains the individual results from each detection signal. Each signal should return a normalized score between `0.0` and `1.0`.

In this design, a higher signal score means the text shows stronger evidence associated with AI-generated writing.

Example:

```json
"signals": {
  "stylometric_signal": {
    "score": 0.61,
    "details": {
      "sentence_length_variation": 0.42,
      "lexical_diversity": 0.67
    }
  },
  "language_pattern_signal": {
    "score": 0.51,
    "details": {
      "repetition_score": 0.48,
      "predictability_score": 0.54
    }
  }
}
```

The final implementation should document how each signal is calculated, what it captures, and what its limitations are.

---

## 14. Confidence Score Interpretation

The `confidence_score` represents how strongly the system supports the returned attribution result.

A confidence score close to `1.0` means the system is highly confident in the returned result. A score near the decision boundary means the system should return an uncertain label or a lower-confidence label.

Example interpretation:

| Confidence Score | Example Result                | Label Behavior                                 |
| :--------------: | :---------------------------- | :--------------------------------------------- |
| `0.90` to `1.00` | `likely_ai` or `likely_human` | High-confidence label                          |
| `0.60` to `0.89` | `likely_ai` or `likely_human` | Lower-confidence label or cautious label       |
| `0.40` to `0.59` | `uncertain`                   | Uncertain label                                |
| `0.00` to `0.39` | Depends on scoring design     | Usually low-confidence or opposite-side result |

The exact thresholds will be finalized during implementation and documented in the README.

---

## 15. Swagger and OpenAPI Documentation

Swagger documentation is not a separate required feature unless the project instructions explicitly require it. However, it is recommended because it gives developers and graders an interactive way to inspect and test the API.

If Provenance Guard is implemented with FastAPI, the OpenAPI schema and documentation pages are generated automatically.

### Swagger UI

```text
http://localhost:8000/docs
```

Swagger UI allows a user or grader to:

* view available endpoints,
* inspect request and response schemas,
* review documented status codes,
* enter a request body,
* send a live test request,
* and view the returned response.

### ReDoc

```text
http://localhost:8000/redoc
```

ReDoc provides a documentation-focused presentation of the same OpenAPI specification.

### OpenAPI JSON

```text
http://localhost:8000/openapi.json
```

This endpoint returns the machine-readable OpenAPI schema.

### Documentation Recommendation

The FastAPI implementation should define:

* Pydantic request models,
* Pydantic response models,
* field descriptions,
* example request bodies,
* example response bodies,
* endpoint summaries,
* endpoint descriptions,
* success status codes,
* and documented error responses.

Swagger should be treated as an additional testing and demonstration tool. The canonical project documentation should still be committed in:

* `api-design.md`,
* `planning.md`,
* `README.md`,
* source code,
* tests,
* and the structured audit log.

---

## 16. Example FastAPI Documentation Target

The final FastAPI endpoint should appear in Swagger with information similar to the following:

```text
POST /api/v1/submissions
Summary: Submit content for attribution analysis

Request body:
- creator_id
- content_type
- title
- content

Successful response:
- 201 Created

Documented errors:
- 400 Bad Request
- 401 Unauthorized
- 413 Payload Too Large
- 415 Unsupported Media Type
- 422 Unprocessable Content
- 429 Too Many Requests
- 500 Internal Server Error
- 503 Service Unavailable
```

---

## 17. Open Design Decisions

The following values will be finalized before implementation:

* minimum accepted content length,
* maximum accepted content length,
* exact rate limit,
* rate-limit identifier,
* final detection signal names,
* signal score formats,
* signal weights,
* confidence thresholds,
* final transparency-label wording,
* authentication implementation,
* storage method,
* audit log format,
* and whether `GET /api/v1/submissions/{submission_id}` will be publicly accessible.

---

## 18. Future Endpoint Consideration

A future version of the API may include a read endpoint for retrieving a previous attribution decision:

```http
GET /api/v1/submissions/{submission_id}
```

This endpoint is not required for the first implementation milestone, but it may be useful for audit review, moderation dashboards, and creator appeal workflows.
