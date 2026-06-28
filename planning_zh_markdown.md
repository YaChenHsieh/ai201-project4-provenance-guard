# Provenance Guard — 專案規劃中文版

> 這份文件是 `planning.md` 的中文閱讀版，方便自己理解。英文版仍建議作為正式提交版本。

---

## 1. 專案概述

Provenance Guard 是一個後端歸因分析系統，設計給讓使用者分享原創作品的平台使用，例如詩、短篇故事、部落格文章、歌詞、散文，以及其他文字型內容。

系統會接收使用者提交的文字，使用多個 detection signals 進行分析，產生 attribution result 和 confidence score，生成給讀者看的 transparency label，並將完整決策寫入 audit log。

如果創作者認為自己的作品被錯誤分類，可以提交 appeal。appeal 會和原始判斷一起被記錄，submission status 也會改成 `under_review`。

Provenance Guard 的目的不是證明作者身分，也不是懲罰創作者。AI 文字偵測本身具有不確定性，而且可能產生 false positives。因此，系統會把結果呈現為 attribution estimate，而不是確定事實。

---

## 2. 專案目標

本系統的主要目標是：

1. 透過 API endpoint 接收文字型創作內容。
2. 使用至少兩個不同的 detection signals 分析內容。
3. 回傳 attribution result 和有意義的 confidence score。
4. 為讀者產生簡單清楚的 transparency label。
5. 允許創作者對判斷結果提出 appeal。
6. 使用 rate limiting 保護 submission endpoint。
7. 將每一次 decision 和 appeal 都記錄在 structured audit log 中。
8. 清楚呈現不確定性，而不是強迫每個 submission 都被分類成 AI 或 human。

---

## 3. 預計技術架構

| Component | Technology | Reason |
| :--- | :--- | :--- |
| API framework | FastAPI | 提供 typed request validation、自動 API 文件，以及簡單的 endpoint 開發方式 |
| Data validation | Pydantic | 驗證 request 和 response structures |
| Database | SQLite | 輕量，適合本地課程專案 |
| ORM / database access | SQLAlchemy 或 Python `sqlite3` | 儲存 submissions 和 appeals |
| Audit log | JSON Lines (`audit.jsonl`) | 人類可讀，而且方便一行一筆事件地檢查 |
| Rate limiting | SlowAPI | 可與 FastAPI 整合，支援 IP-based limits |
| Testing | Pytest and FastAPI TestClient | 測試 endpoints、scoring、appeals 和 rate limits |
| Text analysis | Python standard library 和 optional NLP utilities | 讓 detection pipeline 保持可解釋且成本低 |

---

## 4. 高層系統架構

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

當創作者提交文字時，request 會先經過 validation 和 rate limiting，接著內容會被 preprocess，並送進兩個 detection signals：stylometric consistency 和 pattern/repetition analysis。這些 signal outputs 會被合併成 AI-likelihood score，再轉換成 confidence-aware attribution result，接著產生 reader-facing transparency label，最後存入 database 並寫入 audit log。

如果創作者不同意結果，可以透過 appeal endpoint 提交 appeal。系統會記錄 appeal reason，保留原始 result 和 confidence score，將 submission status 改成 `under_review`，並寫入另一筆 appeal audit event。

---

## 5. 核心處理流程

當內容被提交後，系統會執行以下步驟：

1. 驗證 submitted title、content 和 optional creator ID。
2. 檢查 requester 是否超過 rate limit。
3. 對內容做 normalize，方便分析。
4. 將內容送進每一個 detection signal。
5. 將每個 signal result 轉換成 `0.0` 到 `1.0` 之間的分數。
6. 將 signal scores 合併成一個 AI-likelihood score。
7. 判斷結果是 `likely_ai`、`likely_human` 或 `uncertain`。
8. 計算 confidence score。
9. 選擇適合的 reader-facing transparency label。
10. 將 decision 存入 database。
11. 將 decision append 到 structured audit log。
12. 回傳完整 attribution response。

---

## 6. Multi-Signal Detection Pipeline

Detection pipeline 會使用兩個不同的 signals 分析每一筆 submitted text，然後才產生 final attribution result。單一 signal 不夠，因為任何一種 writing feature 都可能誤導系統。這個系統的目標不是證明作者身分，而是收集多個 pieces of evidence，並清楚呈現 uncertainty。

### 6.1 Signal One: Stylometric Consistency

#### 這個 Signal 衡量什麼

Stylometric consistency signal 會檢查文字的統計寫作特徵，包括：

- 平均句長
- 句長變異
- 詞彙多樣性
- unique words 和 total words 的比例
- 標點符號頻率
- 段落長度一致性

#### 為什麼這個特徵可能在人類與 AI 寫作之間不同

某些 machine-generated text 可能會有高度一致的句子結構、可預測的段落大小，或異常平均的寫作模式。人類創作，特別是詩、故事和個人文章，通常會有更不規則的句長、節奏變化和風格轉換。

#### Blind Spots and Limitations

這個 signal 不能單獨判斷作者身分。有些人類寫作者會使用非常一致的句子結構，尤其是在正式文章、教學文字或 professional writing 中。非母語英文寫作者也可能使用比較簡單或一致的句型。同時，AI-generated text 也可以被 prompt 成包含不規則句長、特殊標點或更多詞彙變化。

因此，stylometric consistency 只能被視為其中一項 evidence，不應該單獨用來將內容標記為 AI-generated。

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

---

### 6.2 Signal Two: Pattern and Repetition Analysis

#### 這個 Signal 衡量什麼

Pattern and repetition signal 會檢查重複或公式化語言，包括：

- 重複片語
- 重複句首
- 過度使用 transition phrases
- 重複文法結構
- 重複結論模式
- 過於平衡的清單或段落

範例 transition phrases 包括：

- “Furthermore”
- “In conclusion”
- “It is important to note”
- “On the other hand”
- “Ultimately”

單獨出現一個片語不會自動讓內容變成 AI-like。系統會考慮 frequency、density，以及 patterns 的組合。

#### 為什麼這個特徵可能在人類與 AI 寫作之間不同

Generated text 可能會包含重複或 template-like language，即使它的句長統計看起來自然。它可能重複使用相似的 transitions、sentence openings 或 balanced paragraph structures，因為 language models 常常產生流暢、組織良好且可預測的文字。

#### Blind Spots and Limitations

這個 signal 無法判斷 repetition 是由 AI generation 造成，還是由人類作者刻意選擇。詩、演講、歌詞、教學文字和正式學術寫作，都可能刻意使用 repeated phrases、parallel sentence structures 或 standard transition words。

此外，AI-generated text 也可以被 prompt 成避免 repetition 和 formulaic transitions。因此，高 pattern-repetition score 只能被視為 supporting evidence，而不是 AI involvement 的證明。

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

### 6.3 為什麼需要多個 Signals

單一 signal 可能會誤導系統。例如：

- 一首詩可能刻意使用短句和重複行。
- 專業人類寫作者可能使用非常一致的文法。
- AI-generated text 可以被 prompt 成包含錯誤和不規則句子。
- 太短的 submission 可能沒有足夠資訊可以可靠分析。
- 非母語英文寫作者可能使用比較簡單的句型，看起來在統計上很「規律」。

使用多個 signals 可以讓系統比較不同種類的 evidence。如果兩個 signals 指向相同方向，confidence 可以提高。如果 signals 不一致，結果就應該被視為更不確定。

---

## 7. Signal Aggregation

每個 signal 都會回傳 `0.0` 到 `1.0` 之間的 AI-likelihood score。

第一版會使用 weighted average 合併 signals：

```text
combined_ai_score =
    stylometric_score × 0.50
    + pattern_score × 0.50
```

範例：

```text
Stylometric score: 0.70
Pattern score:     0.80

Combined AI score:
0.70 × 0.50 + 0.80 × 0.50 = 0.75
```

兩個 signals 一開始給相同權重，因為目前還沒有足夠 evaluation data 證明哪一個 signal 比較可靠。之後如果測試顯示某個 signal 更穩定，可以再調整 weights。

系統也會衡量兩個 signals 的一致性。當兩個 signals 強烈指向同一方向時，confidence 可以提高。當 signals 不一致時，系統會降低 confidence，並可能回傳 `uncertain` classification。

---

## 8. Attribution Classification

Combined AI score 會被轉換成三種 attribution results。

| Combined AI Score | Attribution Result |
| ----------------: | :--- |
| `0.70–1.00` | `likely_ai` |
| `0.31–0.69` | `uncertain` |
| `0.00–0.30` | `likely_human` |

`uncertain` range 故意設計得比較寬，因為 AI-text detection 不夠可靠，不應該把 borderline content 強迫分類成 binary category。

---

## 9. Confidence Scoring

Attribution result 和 confidence score 代表不同概念：

- **AI likelihood** 表示 evidence 的方向。
- **Confidence** 表示目前 signals 對結果的支持強度。

系統不應該把每一個 combined AI score 都視為同樣可靠。由兩個高度一致的 signals 得出的 combined score，比由兩個強烈不一致 signals 得出的同樣 combined score 更可靠。

Confidence 會考慮：

1. combined AI score 距離 uncertain center 有多遠。
2. 兩個 detection signals 有多一致。
3. submitted content 是否足夠長，可以進行有意義的分析。

可能的 confidence calculation：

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

最後的值會被限制在 `0.0–1.0`。

### Example A: Strong Agreement

```text
Stylometric score: 0.94
Pattern score:     0.90
Combined score:    0.92
Signal difference: 0.04
```

兩個 signals 都同意，而且 score 距離 `0.50` 很遠，因此 confidence 應該較高。

### Example B: Signal Disagreement

```text
Stylometric score: 0.82
Pattern score:     0.35
Combined score:    0.585
Signal difference: 0.47
```

combined score 稍微偏向 AI involvement，但兩個 signals 強烈不一致。因為 signal difference 大於 `0.30`，系統會套用 disagreement penalty。最後結果應該比較可能是 `uncertain`，而不是 high-confidence AI label。

### Example C: Very Short Content

```text
Content: "The moon remembers."
```

即使 signals 產生分數，這段 submission 也太短，不足以可靠分析。length factor 會降低 confidence。

Confidence score `0.60` 代表系統對 attribution result 只有中等程度支持。Signals 可能稍微偏向某一方向，但 evidence 不夠強，不能把 classification 視為 high confidence。在這個系統中，confidence 低於 `0.75` 的 result 通常應該顯示 `uncertain` transparency label，或被謹慎處理。

---

## 10. Anticipated Edge Cases

系統會處理某些內容處理得不好，因為 detection signals 是根據 writing patterns，而不是 verified authorship。這些 edge cases 必須在 implementation 前先找出來，因為它們會影響 signal testing 和 confidence calculation 的設計。

### Edge Case 1: Poetry with Repetition and Simple Vocabulary

人類寫的詩可能會刻意使用 repeated lines、repeated sentence openings 和 simple vocabulary，作為藝術風格的一部分。

例如，一首詩可能在每一節開頭都重複 “I remember”。Pattern-and-repetition signal 可能會把這視為 formulaic language，而 stylometric signal 也可能因為 simple vocabulary 而判斷 lexical diversity 偏低。兩者合起來，可能錯誤地把內容推向 AI-like score。

這種案例不應該自動產生 high-confidence AI label。當文字很短、具創意性，或 signals 不足以提供強烈 evidence 時，系統應該降低 confidence。

### Edge Case 2: Formal or Template-Based Human Writing

人類寫作者可能提交正式文章、公告、申請文件或教學文章，而這些內容本來就會遵循可預測的結構。

例如，一篇學生 essay 可能使用 “In conclusion,” “It is important to note,” 和 “On the other hand.” Pattern-and-repetition signal 可能會將這些偵測為 formulaic transitions，而 stylometric signal 也可能發現一致的段落和句子結構。

這會使 human-written formal text 看起來比實際上更 AI-like。為了處理這個問題，系統不應該把常見 transition phrases 視為強 evidence，除非它們頻繁出現並且和其他 signals 一起出現。

### Edge Case 3: AI-Generated Text Prompted to Sound Human

AI-generated text 可以被 prompt 成包含不規則句長、口語用字、錯誤或特殊標點。

例如，使用者可以要求 AI model 寫一篇看起來 messy、emotional、personal 的故事。這可能降低 stylometric AI score，因為文字不再看起來 uniform 或 polished，也可能減少明顯 repetition。

在這種情況下，系統可能錯誤地把 AI-generated text 分類為 human-written 或 uncertain。這個限制說明了為什麼系統不應該宣稱自己可以 prove authorship。

### Edge Case 4: Very Short Submissions

Very short submissions 可能無法提供足夠 evidence 給任何一個 signal。

例如：

```text
The moon remembers.
```

這段文字太短，無法可靠測量 sentence-length variance、lexical diversity 或 repeated patterns。系統仍然可能算出分數，但 confidence 應該很低。Very short content 通常應該得到 `uncertain` label，而不是 high-confidence AI 或 human label。

---

## 11. False Positive Scenario

False positive 指的是系統錯誤地把 human-written work 分類成 AI-assisted 或 AI-generated。這是本專案最重要的風險之一，因為系統處理的是 creative work 和 attribution。

### Scenario

一位人類作者提交了一首詩，詩中刻意使用 repeated lines 和 similar sentence openings。這種 repetition 是詩的藝術風格。

Pattern-and-repetition signal 可能會給出較高的 AI-likelihood score，因為它偵測到 repeated phrases 和 regular structure。然而，stylometric signal 可能會給出較低分，因為這首詩包含不規則句長、特殊標點和多變詞彙。

Example signal scores：

```text
Stylometric score: 0.38
Pattern score:     0.82
Combined AI score: 0.60
```

雖然 combined score 稍微偏向 AI involvement，但兩個 signals 強烈不一致。這種 disagreement 會降低 confidence score。因為結果位於 uncertain range，而且 confidence 低於 high-confidence threshold，所以系統回傳：

```text
result: uncertain
```

Reader-facing label 會顯示：

> **Attribution uncertain:** Our automated analysis could not confidently determine whether AI tools were involved. This content should not be treated as confirmed AI-generated or confirmed human-created.

系統不會刪除內容，不會懲罰創作者，也不會宣稱 AI use 已經被證明。

### Creator Appeal

如果創作者認為分類錯誤，可以透過以下 endpoint 提交 appeal：

```http
POST /api/v1/submissions/{submission_id}/appeals
```

創作者可以說明 repetition 是刻意的 artistic choice。系統會保存 original result、confidence score 和 individual signal scores，記錄創作者的 explanation，將 submission status 改成 `under_review`，並在 audit log 中建立 appeal event。

Example appeal reason：

```text
I wrote this poem myself over several drafts. The repeated structure is intentional and part of the poem's style.
```

### 這如何影響 Milestone 2

False-positive risk 會影響 detection-signal design：

- 任何單一 signal 都不能獨自決定 final attribution。
- 單一 repeated phrase 不可以自動產生 high AI score。
- Signal disagreement 必須降低 confidence。
- Poetry、song lyrics、formal writing 和 intentionally repetitive human writing 必須被包含在 signal tests 中。
- Short 或 insufficient content 應該產生 uncertain result，而不是 high-confidence AI label。
- Signal outputs 必須包含 supporting measurements，讓 reviewers 可以理解為什麼系統做出該 classification。

---

## 12. Transparency Labels

Transparency label 是創作平台顯示給讀者看的文字。

Label 必須避免把結果說成已證明的事實。因為 AI-text detection 可能產生 false positives 和 false negatives，所有 labels 都應該把結果描述成 automated estimate，而不是 verified authorship claim。

### 12.1 High-Confidence AI Label

Internal classification：

```text
likely_ai
```

Exact reader-facing text：

> **Possible AI assistance detected:** Our automated analysis found strong signals that AI tools may have been used to create or substantially revise this content. This result is an estimate, not proof of authorship.

中文意思：

> **偵測到可能的 AI 協助：** 我們的自動分析發現強烈訊號，顯示 AI 工具可能曾被用來創作或大幅修改這段內容。這個結果是一種估計，不是作者身分的證明。

This label is used when：

- combined AI score 至少是 `0.70`
- confidence 至少是 `0.75`

---

### 12.2 High-Confidence Human Label

Internal classification：

```text
likely_human
```

Exact reader-facing text：

> **Likely human-created:** Our automated analysis found strong signals consistent with human-written content. This result is an estimate and does not verify authorship.

中文意思：

> **可能是人類創作：** 我們的自動分析發現強烈訊號，顯示這段內容符合人類寫作特徵。這個結果是一種估計，並不代表系統已經驗證作者身分。

This label is used when：

- combined AI score 最多是 `0.30`
- confidence 至少是 `0.75`

---

### 12.3 Uncertain Label

Internal classification：

```text
uncertain
```

Exact reader-facing text：

> **Attribution uncertain:** Our automated analysis could not confidently determine whether AI tools were involved. This content should not be treated as confirmed AI-generated or confirmed human-created.

中文意思：

> **歸因不確定：** 我們的自動分析無法有信心地判斷是否有 AI 工具參與。這段內容不應該被視為已確認的 AI-generated，也不應該被視為已確認的人類創作。

This label is used when：

- combined AI score 介於 `0.31` 和 `0.69`
- 兩個 detection signals 強烈不一致
- 內容太短
- calculated confidence 低於 `0.75`

---

## 13. Submission API

### Endpoint

```http
POST /api/v1/submissions
```

### Purpose

接收文字型創作內容，並回傳 attribution analysis。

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
| `title` | String | No | submitted content 的標題 |
| `content` | String | Yes | 要被分析的文字 |
| `creator_id` | String | No | 平台上的 creator identifier |

### Validation Rules

- `content` 不能是空的。
- `content` 至少要有 10 個字元。
- `content` 不能超過 20,000 個字元。
- 前後空白會被移除。
- Empty titles 會被存成 `null`。

---

## 14. Submission Statuses

每個 submission 會有以下其中一種 status：

| Status | Meaning |
| :--- | :--- |
| `analyzed` | 初始分析完成 |
| `under_review` | 創作者提交了 appeal |
| `review_completed` | Human reviewer 完成 appeal |
| `analysis_failed` | Detection pipeline 無法完成 |

Required implementation 至少會支援 `analyzed` 和 `under_review`。

---

## 15. Appeals Workflow

### Endpoint

```http
POST /api/v1/submissions/{submission_id}/appeals
```

### Purpose

允許創作者 contest attribution result。

### Appeal Requirements

系統會：

1. 確認 original submission 存在。
2. 驗證 appeal reason 有被提供。
3. 保存 creator's appeal reasoning。
4. 記錄 original attribution result 和 confidence。
5. 將 submission status 改成 `under_review`。
6. 寫入 appeal event 到 audit log。
7. 回傳 appeal ID 和 updated status。

第一版不會包含 automated reclassification。這個 workflow 的目的是保存創作者的 objection，並將 case 標記給 human review。

---

## 16. Optional Read Endpoints

可以加入以下 endpoints，讓專案比較容易 demo。

```http
GET /api/v1/submissions/{submission_id}
```

回傳 original decision、signal scores、transparency label、current status 和 appeal information。

```http
GET /api/v1/log
```

回傳最近的 audit events。基於 privacy 和 performance，endpoint 可以只回傳最近 100 筆 entries。

---

## 17. Rate Limiting

Submission endpoint 使用以下 limits：

```text
10 submissions per minute per IP address
100 submissions per day per IP address
```

Appeal endpoint 使用較低 limit：

```text
5 appeals per hour per IP address
```

`10 per minute` limit 允許正常使用者和開發者測試多筆 submissions，同時降低快速 automated abuse。`100 per day` limit 提供第二層保護，避免長時間大量提交。Appeals 通常比 submissions 少，因此較低 limit 可以避免重複或濫用 appeal creation。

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

Audit log 使用 JSON Lines format。

File：

```text
data/audit.jsonl
```

每一行會包含一個完整 JSON object。這種格式讓 log 可以 append-only、structured，而且容易人工檢查。

Every attribution-decision log entry 會包含：

- Timestamp
- Event type
- Submission ID
- Attribution result
- AI-likelihood score
- Confidence score
- Signals used
- Individual signal scores
- Submission status

Every appeal log entry 會包含：

- Timestamp
- Appeal ID
- Submission ID
- Original result
- Original confidence
- Creator's reasoning
- Updated submission status

Raw content 不應該寫入 audit log，因為 creative submissions 可能包含 private 或 copyrighted material。完整 content 會保留在 submission database 中。

---

## 20. Proposed Project Structure

```text
provenance-guard/
│
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── api/
│   ├── models/
│   ├── services/
│   ├── signals/
│   └── database/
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

比較小的 implementation 可以合併部分 modules，但 detection、confidence、transparency-label、appeal 和 audit 的責任應該保持邏輯上分開。

---

## 21. Error Handling and Graceful Degradation

### Invalid Content

如果 submitted content 是空的或太短，系統會回傳清楚的 validation error，或回傳 uncertain result with low confidence。

### Signal Failure

如果某個 detection signal failed：

1. 在 audit log 中記錄 failure。
2. 不要默默把 failed signal 當成 `0`。
3. 只有在系統能清楚表示 reduced confidence 時，才使用剩下的 signal。
4. 優先回傳 `uncertain` classification。
5. 在 internal response data 中包含哪個 signal failed。

### Database Failure

回傳 `500` response，避免把沒有被儲存的 attribution decision 呈現成成功完成。

### Audit-Log Failure

Database 是 primary record。如果 audit log 無法寫入，系統應該記錄 internal error 並回傳 failure，而不是默默遺失 audit event。

---

## 22. Testing Plan

### 22.1 API Tests

測試：

- Valid submission 回傳 HTTP `200` 或 `201`。
- Response 包含 attribution、confidence、signals 和 label text。
- Empty content 被拒絕。
- Oversized content 被拒絕。
- Unknown submission IDs 回傳 `404`。
- Rate-limit violations 回傳 `429`。

### 22.2 Signal Tests

Stylometric tests：

- 高度一致句長的文字
- 句長變化大的文字
- 高 lexical diversity 的文字
- 低 lexical diversity 的文字
- 使用一致句型的人類正式寫作

Pattern tests：

- 重複句首的文字
- 重複 transition phrases 的文字
- 幾乎沒有 repetition 的文字
- 有 intentional repetition 的創作詩
- 有 deliberate repeated structure 的歌詞或演講

Poetry 和 song lyric cases 很重要，因為它們可以展示 possible false positives。

### 22.3 Confidence Tests

測試：

- 兩個 high and similar signal scores 會產生 high AI confidence。
- 兩個 low and similar signal scores 會產生 high human confidence。
- Conflicting signal scores 會產生 lower confidence。
- `0.51` score 會產生 uncertain label。
- `0.95` score 會產生 high-confidence AI label。
- Very short content 會收到 lower confidence。
- False-positive-style poem 會收到 lower confidence 或 uncertain label，而不是 high-confidence AI label。

### 22.4 Transparency-Label Tests

確認：

- High-confidence AI results 使用 exact AI label text。
- High-confidence human results 使用 exact human label text。
- Borderline 和 low-confidence results 使用 uncertain label。
- Labels 不宣稱 analysis 是 proof。
- False-positive-risk cases 避免使用指控創作者不誠實的語言。

### 22.5 Appeal Tests

測試：

- Valid appeal 被儲存。
- Creator's reason 被保留。
- Original result 和 confidence 被保留。
- Individual signal scores 被保留供 review。
- Submission status 改成 `under_review`。
- Audit event 被建立。
- Nonexistent submission 的 appeals 回傳 `404`。
- Duplicate active appeals 回傳 `409`。

### 22.6 Audit-Log Tests

確認：

- 每個 decision 產生一筆 audit entry。
- 每個 appeal 產生一筆 audit entry。
- Log 是 valid JSONL。
- Signal names 和 scores 有包含。
- Raw submitted content 不包含在 log 中。
- Final README demonstration 中可以看到至少三筆 entries。

---

## 23. Confidence Evaluation Plan

為了判斷 confidence scores 是否有意義，我會準備幾組 test content：

1. Clearly human-written samples
2. Clearly AI-generated samples
3. Human-written text edited by AI
4. AI-generated text heavily edited by a human
5. Very short samples
6. Creative writing with deliberate repetition
7. 設計來讓兩個 signals 不一致的 samples
8. 可能 trigger false positives 的 human-written formal 或 template-based writing

每個 sample 會記錄：

- Expected category
- Stylometric score
- Pattern score
- Combined AI score
- Confidence
- Final transparency label

我會特別比較以下 confidence 附近的例子：

```text
0.51 confidence
0.70 confidence
0.95 confidence
```

目標不只是檢查 classification 是否正確，也要確認 uncertain 或 conflicting evidence 會產生比 strong, consistent evidence 更低的 confidence。

---

## 24. Ethical and Fairness Considerations

AI-content detection 可能錯誤標記：

- Non-native English writers
- 使用簡單字彙的寫作者
- 遵循 formal templates 的寫作者
- 使用高度結構化風格的寫作者
- 使用 deliberate repetition 的詩人
- 使用 repeated hooks 或 choruses 的 songwriters
- 使用 grammar 或 editing tools 的人
- Very short submissions

因此：

- 系統不會把 output 描述成 proof。
- Borderline cases 會收到 uncertain label。
- Creators 可以使用 appeal workflow。
- Audit records 會保留 decision 是如何產生的。
- Transparency label 會說明 result 是 estimate。
- 系統不會自動刪除或懲罰 content。
- Appealed cases 應該可以進入 human review。

---

## 25. AI Tool Plan

AI tools 會被用作 implementation support，而不是 final project decisions 的來源。我會在每個 implementation milestone 前，提供相關 planning sections 給 AI tool，請它產生 focused piece of code，然後在整合進完整系統前手動測試 output。

### M3: Submission Endpoint and First Detection Signal

我會提供 AI tool 以下 planning sections：

- `## 4. High-Level System Architecture`
- `## 5. Core Processing Flow`
- `## 6. Multi-Signal Detection Pipeline`
- `## 6.1 Signal One: Stylometric Consistency`
- `## 13. Submission API`

我會請 AI tool 產生 basic web application skeleton 和 first detection signal function。因為本 planning document 使用 FastAPI，我會請它產生 FastAPI app skeleton。如果 course starter code 要求 Flask，我會要求同樣結構使用 Flask，並同步更新 technology stack。

Generated code 應該包含：

- Basic app entry point
- `POST /api/v1/submissions` endpoint
- Submitted text 的 request validation
- `stylometric_consistency` function
- 包含 first signal score 和 supporting measurements 的 response format

我會直接用幾個 sample inputs 測試 stylometric function：

- 句長非常一致的文字
- 句長變化大的文字
- 短的 creative text
- 簡單的人類寫作段落

### M4: Second Detection Signal and Confidence Scoring

我會提供 AI tool 以下 planning sections：

- `## 4. High-Level System Architecture`
- `## 6. Multi-Signal Detection Pipeline`
- `## 6.2 Signal Two: Pattern and Repetition Analysis`
- `## 7. Signal Aggregation`
- `## 8. Attribution Classification`
- `## 9. Confidence Scoring`
- `## 10. Anticipated Edge Cases`

我會請 AI tool 產生 second detection signal function 和 scoring logic，包括：

- `pattern_repetition` function
- Signal aggregation function
- Confidence scoring logic
- Signal disagreement handling
- Classification into `likely_ai`, `likely_human`, or `uncertain`

我會用 clearly AI-like、clearly human-like、intentional repetition poem、very short submission、signal disagreement case 來測試 scores 是否有意義地變化。

### M5: Production Layer, Labels, and Appeals

我會提供 AI tool 以下 planning sections：

- `## 4. High-Level System Architecture`
- `## 11. False Positive Scenario`
- `## 12. Transparency Labels`
- `## 15. Appeals Workflow`
- `## 18. Database Design`
- `## 19. Audit Log Design`

我會請 AI tool 產生 labels、appeals、status updates 和 audit logging 相關的 production-layer logic。Generated code 應該包含：

- Transparency label generation logic
- Planning document 中的三個 exact label variants
- `POST /api/v1/submissions/{submission_id}/appeals` endpoint
- 保留 original result 和 confidence score 的 logic
- 將 submission status 更新成 `under_review` 的 logic
- Attribution decisions 和 appeals 的 audit-log entries

我會確認三個 transparency label variants 都可以被觸發，並確認 appeal workflow 可以正確儲存 appeal reason、保留 original result/confidence、更新 status，並寫入 audit log。

---

## 26. Implementation Order

### Milestone 1: Project Foundation

- 建立 FastAPI application。
- 定義 request 和 response models。
- 加入 health-check endpoint。
- 設定 SQLite storage。

### Milestone 2: Detection Signals

- 實作 stylometric analysis。
- 實作 pattern and repetition analysis。
- 讓每個 signal 回傳 score 和 supporting measurements。
- 加入 normal cases 和 false-positive-risk cases 的測試。
- 確認沒有任何單一 signal 能強制產生 high-confidence AI label。

### Milestone 3: Aggregation and Confidence

- 合併 signal scores。
- 實作 classification thresholds。
- 實作 confidence calculation。
- 測試 signal agreement 和 disagreement。
- 測試 short-content uncertainty。

### Milestone 4: Submission Endpoint

- 實作 `POST /api/v1/submissions`。
- 儲存 decision。
- 回傳 signal details 和 transparency label。

### Milestone 5: Transparency Labels

- 加入三個 exact label variants。
- 測試 label-selection rules。
- 確認 labels 能傳達 uncertainty。

### Milestone 6: Audit Logging

- 實作 JSONL event logging。
- 記錄 attribution decisions。
- 如果時間允許，加入 log-reading endpoint。

### Milestone 7: Appeals Workflow

- 實作 appeals table。
- 實作 appeal endpoint。
- 將 submission status 改成 `under_review`。
- 加入 appeal audit events。

### Milestone 8: Rate Limiting

- 加入 submission 和 appeal limits。
- 測試 HTTP `429` responses。

### Milestone 9: Evaluation and Documentation

- 將 test samples 跑過 pipeline。
- 保存至少三筆 audit-log entries。
- 文件化 confidence behavior。
- 在 README 加入 endpoint examples。
- 討論 limitations 和 false-positive risks。
