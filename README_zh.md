# Provenance Guard

Provenance Guard 是一個 FastAPI 後端系統，會接收使用者提交的文字，使用兩個獨立的偵測訊號進行分析，並回傳來源判斷結果、合併後的 AI 可能性分數、信心分數、給讀者看的透明度標籤，以及每個訊號的詳細分數。這個系統的設計重點是可解釋性：每個分數都來自文件化的啟發式規則，而不是黑箱模型。

---

## 目錄

1. [執行專案](#執行專案)
2. [架構總覽](#架構總覽)
3. [偵測訊號](#偵測訊號)
4. [信心分數](#信心分數)
5. [透明度標籤](#透明度標籤)
6. [Rate Limiting](#rate-limiting)
7. [Audit Log](#audit-log)
8. [已知限制](#已知限制)
9. [Spec Reflection](#spec-reflection)
10. [AI 使用說明](#ai-使用說明)

---

## 執行專案

```bash
# 安裝 dependencies
pip install -r requirements.txt

# 啟動開發伺服器
# 注意：macOS 會把 port 5000 保留給 AirPlay，所以建議使用 8000
uvicorn app.main:app --port 8000

# 執行測試
python -m pytest tests/

# Audit log 位置
data/audit.jsonl
```

**API endpoints：**

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/submissions` | 提交文字進行分析 |
| `POST` | `/api/v1/submissions/{submission_id}/appeals` | 對判斷結果提出申訴 |
| `GET` | `/api/v1/log` | 取得近期 audit events |
| `GET` | `/health` | 健康檢查 |

---

## 架構總覽

### 處理流程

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

### 從提交到回應的流程說明

1. **收到 HTTP request。** Client 會送出 `POST /api/v1/submissions` request，並在 JSON body 中放入需要分析的文字。

2. **Request validation（Pydantic）。** FastAPI 會根據 submission schema 解析 body。如果欄位無效或缺少必要欄位，系統會在任何分析開始前回傳 `422 Unprocessable Entity`。

3. **Rate limit check（SlowAPI）。** SlowAPI 會讀取 client IP，並檢查兩個限制計數器：每分鐘 10 次、每天 100 次。只要 request 超過其中任一限制，就會立刻收到 `429 Too Many Requests` 回應。

4. **Signal 1 — Stylometric Consistency**（`app/signals/stylometric.py`）。系統會分析文字的句長變異、詞彙多樣性（TTR）、段落長度一致性，以及抽象詞密度。每個 sub-signal 都會得到 0.0–1.0 的分數，最後合併成單一的 `stylometric_score`。

5. **Signal 2 — Pattern and Repetition Analysis**（`app/signals/pattern_repetition.py`）。系統會分析公式化轉折語、重複句子開頭、重複 3-gram 片語、列表結構密度，以及平衡式論述連接詞。這些 sub-signal 會合併成單一的 `pattern_score`。

6. **Score aggregation。** Aggregator 會用相同權重平均兩個 signal 分數：`combined = 0.50 × S1 + 0.50 × S2`。

7. **Classification。** 合併分數會被對應到來源判斷結果：`≥ 0.70` → `likely_ai`，`≤ 0.30` → `likely_human`，`0.31–0.69` → `uncertain`。

8. **Confidence scoring。** 系統會使用三個因素的公式計算 0.0 到 1.0 之間的信心值：與邊界的距離、signal 之間的一致程度、文字長度。如果兩個 signals 差異很大，會額外套用 disagreement penalty。

9. **Label selection。** 透明度標籤產生器會套用 confidence gate：只有在 `confidence ≥ 0.75` 時，才會顯示明確的 `likely_ai` 或 `likely_human` 標籤。如果低於這個門檻，不管 attribution result 的方向是什麼，label variant 都會退回 `uncertain`。

10. **Persistence。** Submission 會用 `submission_id` 作為 key，儲存在 in-memory store 中。

11. **Audit log。** 系統會把一筆 `attribution_decision` event 加到 `data/audit.jsonl`。

12. **Response。** API 會回傳 `201 Created`，內容包含完整判斷結果、confidence、transparency label，以及每個 signal 的 breakdown。

對 appeals 來說，流程比較短：validation → rate limit check → in-memory status update → `appeal_submitted` audit entry → `200 OK` confirmation。

---

## 偵測訊號

### Signal 1：Stylometric Consistency

**檔案：** `app/signals/stylometric.py`

Stylometric features 具備可解釋性、不需要外部模型，並且能捕捉 AI 文字常見的寫作風格一致性。此 signal 會計算四個 sub-signal：

**Sentence-length variance。** 衡量句子長度（以 word 數計算）的變異程度。低變異代表所有句子的長度都差不多，這種模式更常出現在 AI 生成文字中，因為 AI 傾向產生較均勻的結構。高變異，也就是長短句混合，則比較像人類寫作。

**Lexical diversity（TTR）。** 衡量 type-token ratio，也就是 unique words 除以 total words。原本的假設是：低 TTR（詞彙重複）表示文字比較像 AI 生成。不過這個假設對現代 LLM 來說並不完美，詳細說明請見 Known Limitations。

**Paragraph consistency（coefficient of variation）。** 衡量段落長度是否一致。AI 生成文字傾向產生 word count 相近的段落。如果段落之間變化較大，分數會比較偏向 human-like。

**Abstract word density（新增 sub-signal）。** 衡量文字中有多少比例的 words 來自 45 個 AI 常見詞彙集合，例如：*paradigm, leverage, robust, transformative, ensure, ethical, sustainable, deployment* 等。這些詞的密度越高，分數越偏向 AI-like。這個 sub-signal 是在 implementation 階段新增的，用來補償 Known Limitations 中提到的 TTR inversion problem。

**權重公式：**

```
S1 = 0.32 × variance_score
   + 0.32 × diversity_score
   + 0.16 × paragraph_score
   + 0.20 × abstract_density_score
```

**它會漏掉什麼。** 寫作風格一致的人類作者，例如學術寫作者、使用正式語氣的非母語英文寫作者，可能在句長一致性與抽象詞密度上得到偏高分數，但這不代表他們的文字是 AI 生成。更重要的是，現代 LLM 會產生高 lexical diversity（TTR ≈ 0.88）的文字，而 diversity sub-signal 會把這解讀成 human-like。這是目前最重要的已知缺口，並在 Known Limitations 中完整記錄。

---

### Signal 2：Pattern and Repetition Analysis

**檔案：** `app/signals/pattern_repetition.py`

公式化語言模式比單純的風格統計更能作為表層指標。此 signal 會計算五個 sub-signal：

**Transition phrase density。** 計算像是 “furthermore,” “in conclusion,” “it is important to note” 以及類似結構的片語出現次數。AI 生成文字使用這些片語的密度通常高於大部分人類寫作。

**Repeated sentence openings。** 衡量有多少比例的句子與其他句子共享相同的前兩個 words。在 default sampling 下，句子開頭的字面重複是常見的 AI 模式。

**Repeated 3-gram phrases。** 計算出現在超過一個句子中的完全相同 3-gram 片語。跨句子的 exact phrase repetition 在人類寫作中比較少見，在結構化 AI 輸出中比較常見。

**List structure density。** 衡量 bullet points、numbered list items，以及 ordinal markers（例如 “first,” “second,” “finally”）出現的頻率。AI 系統在收到說明型 prompt 時，常常過度使用列表結構。

**Balanced framing（新增 sub-signal）。** 衡量包含 qualifying connectors 的句子比例，例如 “while,” “although,” “despite,” “nevertheless” 等。AI 系統常見的一種模式是在單一句子中承認反方觀點，形成一種 hedge。這個 sub-signal 是為了捕捉 AI reflexive qualification 的模式。

**權重公式：**

```
S2 = 0.30 × transition_score
   + 0.30 × opening_repeat_score
   + 0.15 × phrase_repeat_score
   + 0.10 × list_score
   + 0.15 × balanced_framing_score
```

**它會漏掉什麼。** Signal 2 有 45% 的總權重放在兩個 repetition sub-signals 上，也就是 sentence opening repetition 與 phrase repetition。任何沒有字面重複句子開頭或 3-gram 的文字，這兩個 sub-signals 都會得到 0.0。只要 AI prompt 寫得比較熟練，例如 “write naturally without repeating phrases”，這些 sub-signal 就會接近 0 分，導致 Signal 2 幾乎沒有東西可以觸發。這點在 Limitation 2 中有記錄。

---

### 未來 Signal 改進方向

| Feature | 解決的問題 | External dependency |
|---|---|---|
| Vocabulary formality score（取代 TTR） | TTR 對現代 LLM 會反向判斷；formality score 可以在不受詞彙豐富度影響的情況下偵測 academic register | 擴充 formal-word list |
| Structural template detection | 不需要 literal repetition，也能偵測 AI 常用的 claim → hedge → conclusion skeleton | 無 |
| Sentence perplexity uniformity | 衡量 burstiness：人類會交替使用複雜句與簡單句；AI 則維持較一致的複雜度 | `pyphen` 或 `spaCy` |
| Model-based perplexity scoring | 低 perplexity 表示模型認為文字很可能出現；這通常更準確，但需要 hosted model | `transformers` |

---

## 信心分數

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
distance        = |combined - 0.50| × 2        # 與 decision boundary 的距離，normalized 0–1
agreement       = 1.0 - |S1 - S2|              # signal 一致程度，1.0 = 完全一致
length_factor   = min(word_count / 100, 1.0)   # 100+ words 時給滿權重

confidence = 0.50 × distance
           + 0.30 × agreement
           + 0.20 × length_factor
           - 0.20  (if |S1 - S2| > 0.30)      # disagreement penalty
```

這三個因素彼此獨立。Distance 表示分數距離 uncertain zone 有多遠。Agreement 表示兩個 signals 是否指向相同方向。Length 表示文字是否足夠長，讓 heuristics 的判斷有可靠性。Disagreement penalty 從最初提議的 0.15 提高到 0.20，因為當兩個 signals 明顯分歧時，例如 S1=0.82、S2=0.35、diff=0.47，較小的 penalty 仍然會讓 confidence 超過 0.70，這與「兩個 signals 正在互相矛盾」的情況不一致。

### Transparency Label Gate

`likely_ai` 與 `likely_human` 標籤都需要 `confidence ≥ 0.75`。如果低於這個門檻，不管 attribution result 的方向是什麼，label variant 都會是 `uncertain`。這代表 `result` 和 `transparency_label.variant` 可能不同：`result` 表示分數偏向哪個方向；label 表示是否有足夠證據可以公開地這樣說。

### Validation Examples

**High-confidence case。** AI-style text，具有均勻句長、抽象 buzzwords、重複的 “The system must” 開頭，以及 transition phrases：

- S1 = 0.765, S2 = 0.750
- Combined = 0.757 → result = `likely_ai`
- Confidence = 0.753 → label variant = `likely_ai` ✓

**Lower-confidence case。** 邊界型正式人類寫作（monetary policy passage，43 words，2 sentences）：

- S1 = 0.251, S2 = 0.150
- Combined = 0.201 → result = `likely_human`
- Confidence = 0.655（低於 0.75）→ label variant = `uncertain`
- 原因：只有 43 words → `length_factor = 0.43`；短文字即使 score direction 很明確，也沒有足夠證據給出 specific label。

### 四個參考文字結果

| Text | S1 | S2 | Combined | Confidence | Result | Label |
|---|---|---|---|---|---|---|
| Clearly AI-generated（正式 AI 段落） | 0.448 | 0.425 | 0.437 | 0.443 | `uncertain` | `uncertain` |
| Clearly human-written（ramen review） | 0.155 | 0.000 | 0.077 | 0.788 | `likely_human` | `likely_human` |
| Borderline: formal human（monetary policy） | 0.251 | 0.150 | 0.201 | 0.655 | `likely_human` | `uncertain` |
| Borderline: lightly edited AI（remote work） | 0.290 | 0.000 | 0.145 | 0.648 | `likely_human` | `uncertain` |

Clearly AI-generated paragraph 只得到 0.437（uncertain）是已知缺口，不是設定錯誤。根本原因是 Known Limitations 中記錄的 TTR inversion problem：lexical diversity sub-signal 會在文字有豐富詞彙時降低 AI score，而現代 LLM 預設就會產生這種文字。

---

## 透明度標籤

Labels 由 `app/services/labels.py` 根據以下規則選擇：

| Condition | Label variant |
|---|---|
| `result == "likely_ai"` AND `confidence ≥ 0.75` | `likely_ai` |
| `result == "likely_human"` AND `confidence ≥ 0.75` | `likely_human` |
| 其他任何情況（borderline score、low confidence、short text、signal disagreement） | `uncertain` |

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

**Library：** SlowAPI（FastAPI 版的 Flask-Limiter 對應工具）

| Endpoint | Limit |
|---|---|
| `POST /api/v1/submissions` | 每個 IP 每分鐘 10 次、每天 100 次 |
| `POST /api/v1/submissions/{id}/appeals` | 每個 IP 每小時 5 次（所有 submission IDs 共用） |

**設計理由：**

- **每分鐘 10 次。** 真實寫作者很少每 6 秒提交一次以上。這個限制仍允許快速 revision cycles，同時可以阻止毫秒級大量送 request 的 script。
- **每天 100 次。** 限制每個 IP 每天造成的 audit log 成長量。正常創作者一天內不太可能修改並重新提交超過 100 次。
- **Appeals 每小時 5 次。** Appeals 是有意識、較慎重的動作。每小時 5 次可以支援測試，但會讓 script 大量建立 appeals 的成本變高。

**為什麼 appeals 使用 `shared_limit`。** SlowAPI 會根據實際 URL path 設定 rate limit。如果沒有 shared scope，每個不同的 `submission_id` URL 都會拿到自己的 5/hour bucket。也就是說，如果對五個不同 submission IDs 提交 appeals，就會消耗五個獨立 bucket，等於實質上移除限制。使用 `shared_limit` 可以把同一個 IP 的所有 appeal requests 合併到同一個 counter，不管 submission ID 是什麼。

**Implementation note。** 每個 endpoint function 的第一個參數必須是 `request: Request`。SlowAPI 需要它來取得 client IP 並建立 counter key。

**Live verification。** 對 port 8000 上執行的 server 送出 12 個 requests：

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

429 response body：
```json
{"error": "Rate limit exceeded: 10 per 1 minute"}
```

---

## Audit Log

### Format

**檔案：** `data/audit.jsonl` — 每一行是一個 JSON object，只追加、不覆寫。

Log 會寫入兩種 event types：

**`attribution_decision`** — 每次 submission 都會寫入：

| Field | Description |
|---|---|
| `timestamp` | ISO 8601 UTC |
| `event_type` | `"attribution_decision"` |
| `submission_id` | Unique content ID（`sub_xxxxxxxx`） |
| `result` | `likely_ai` \| `uncertain` \| `likely_human` |
| `ai_likelihood` | Combined score（0.0–1.0） |
| `confidence` | Confidence score（0.0–1.0） |
| `signal_difference` | \|S1 − S2\| |
| `disagreement_penalty` | `0.0` 或 `0.20` |
| `signals` | Array，包含兩個 signal names、scores，以及完整 sub-signal details |
| `status` | `"analyzed"` |

**`appeal_submitted`** — creator 提交 appeal 時寫入：

| Field | Description |
|---|---|
| `timestamp` | ISO 8601 UTC |
| `event_type` | `"appeal_submitted"` |
| `appeal_id` | Unique appeal ID（`app_xxxxxx`） |
| `submission_id` | 對應原始 `attribution_decision` entry |
| `original_result` | 從原始 decision 保留下來的結果 |
| `original_confidence` | 從原始 decision 保留下來的 confidence |
| `creator_reason` | Appeal request 中的原文理由 |
| `new_status` | `"under_review"` |

因為 log 是 append-only，所以如果要判斷某個 submission 是否被 appeal，需要用 `submission_id` 將 `appeal_submitted` entries 與 `attribution_decision` entries 對起來。

### Sample Entries

**Entry 1 — clearly AI-generated paragraph（`sub_d9a36597`）：**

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

**Entry 2 — clearly human-written ramen review（`sub_40672b8b`）：**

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

**Entry 3 — formal human writing, monetary policy passage（`sub_45ed4722`）：**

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

**Entry 4 — lightly edited AI text, remote work passage（`sub_f8002475`）：**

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

**Entry 5 — 對 Entry 1 提出 appeal（`sub_d9a36597`）：**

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

## 已知限制

### Limitation 1：現代 AI 會產生高 lexical diversity（TTR inversion problem）

Signal 1 的 diversity sub-signal 假設低 type-token ratio 等於 AI-like text。但現代 LLM（GPT-4、Claude）剛好相反，它們會產生詞彙非常豐富的文字，TTR 大約落在 0.88。這會導致 diversity sub-signal 把高 TTR 的 AI 輸出判讀為 human-like，反而從 AI score 中扣分，而不是加分。在 clearly AI-generated test paragraph 中，這個效果大約讓 Signal 1 少了 0.12 分，也是那段文字明明在語氣和用語上很像 AI，最後卻只得到 0.437 的主要原因。

**需要修正：** 用 vocabulary formality score 取代 TTR，也就是測量文字中有多少比例的 words 來自 formal 或 academic word list。Formality 可以正確捕捉 AI output，不會受到 vocabulary richness 的影響。

### Limitation 2：Signal 2 對沒有 verbatim repetition 的高品質 AI 文字很盲

Signal 2 有 45% 的總權重放在 opening-repeat 與 phrase-repeat sub-signals。只要 AI 文字沒有字面重複句子開頭或 3-gram，這兩個 sub-signals 就會得到 0.0。一個熟練的 AI prompt，例如 “write naturally without repeating phrases or sentence openers”，會讓 Signal 2 幾乎整體接近 0.0，使 combined score 幾乎只由 Signal 1 決定。但 Signal 1 單獨不足以穩定跨過 0.70 threshold。

**需要修正：** 加入 structural template detection（偵測每段是否遵循 claim → hedge → conclusion 結構）與 sentence perplexity uniformity（AI 會維持一致的 sentence complexity；人類則會自然交替）。

### Limitation 3：短文字在結構上會導致低信心

任何低於大約 100 words 的 submission 都會在 confidence formula 中得到較低的 `length_factor`。一段 43-word 的 AI paragraph，就算 combined score 是 0.44，confidence 也只有 0.44，遠低於 specific label 所需的 0.75 threshold。系統對短文字表達 uncertainty 是正確的，因為 heuristic signals 在短文字上的可靠性本來就較低。不過這也代表，即使短文看起來很有 AI pattern，也常常會被標成 `uncertain`。這是合理行為，但也是實際限制。

**需要修正：** Model-based perplexity scoring 在短文字上的退化較不嚴重，因為它評估的是 token-level probability，而不是計算片語出現次數。

### Limitation 4：Lightly edited AI 可以避開表層 pattern detection

只要移除 transition phrases 和 sentence-opener repetition，就足以讓 Signal 2 變成 0.0。remote work borderline text 被判為 `likely_human`（combined 0.145），因為原本的 AI patterns 被編修掉了，但文字中也沒有加入真正人類寫作常見的自然風格不規則性。目前的 signals 無法從表層區分 “edited AI” 和 “consistent human”，因為兩者都可能呈現同樣的公式化標記缺失。

**需要修正：** 加入 structural 與 perplexity-based signals，用來測量「文字中存在什麼」（consistent complexity、essay skeleton、formal register），而不是只測量「文字中缺少什麼」（沒有 transition phrases、沒有 repeated openings）。

---

## Spec Reflection

### Spec 如何幫助這個專案

Spec 中的 confidence threshold，也就是 §12 規定 specific label 需要 `confidence ≥ 0.75`，是整份文件中最有價值的設計限制。如果沒有這個限制，早期版本的系統會在短文字上回傳 `likely_ai` 或 `likely_human` 標籤，即使 signals 根本沒有足夠資料做可靠判斷。這個 threshold 強迫 response 使用三分法：`result` 表示 score 偏向哪個方向，而 `transparency_label.variant` 表示是否有足夠證據可以有信心地這樣說。這個差異不只是表面上的設計。Ramen review（56 words，confidence 0.788）剛好跨過門檻，因此正確得到 `likely_human`；monetary policy text（43 words，confidence 0.655）雖然 `result` 也是 `likely_human`，但 label 仍然是 `uncertain`。兩段文字的 score 都低於 0.30，但只有其中一段有足夠證據給出 specific label。

### Implementation 如何偏離原始 spec

原始 spec 預期 lexical diversity（TTR）signal 可以可靠地偵測 AI-generated text。但在 implementation 與實際 LLM output 測試過程中，很明顯這個假設對 GPT-4 和 Claude 不成立：兩者都會產生詞彙豐富的文字（TTR ≈ 0.88），這會讓 diversity sub-signal 主動把它們的輸出判成 human-like。與其完全移除這個 signal，因為那會需要重新平衡所有 weights，而且可能降低對舊式 AI 系統的偵測能力，我新增了 abstract-vocabulary density sub-signal（Signal 1 中佔 20% weight），用來捕捉現代 AI register，而不是依賴反向的 TTR 假設。這需要新增一個 45-word vocabulary set，並重新平衡 Signal 1 的原始權重分配。Abstract-vocabulary sub-signal 並不在原始 spec 中。

---

## AI 使用說明

### Example 1：診斷為什麼 clearly AI-generated text 分數偏低

我把以下文字提交到 live API，得到 combined score 0.33（`uncertain`）：

> "Artificial intelligence represents a transformative paradigm shift in modern society. It is important to note that while the benefits of AI are numerous, it is equally essential to consider the ethical implications. Furthermore, stakeholders across various sectors must collaborate to ensure responsible deployment."

我請 AI assistant 追蹤這段文字分數偏低的確切原因，並拆解每個 sub-signal 的數學貢獻。AI 產生了完整 breakdown：

- TTR = 0.884 → `div_score = 0.116`（weight 0.32）— 因為高 TTR 被讀成 human-like，所以主動把 S1 往下拉
- Abstract density = 0.233，score = 1.0（weight 0.20）— 正確捕捉到 “transformative,” “paradigm,” “ethical,” “deployment”
- Sentence variance = 29.56，score = 0.409（weight 0.32）— 中等，不是明確指向任一方向的 signal
- S2：transition phrases 有觸發（`t_score = 1.0`），但 repeated openings = 0、phrase repeats = 0，所以 S2 最後是 0.425

**我做了什麼修改。** AI 最初建議降低 TTR threshold cap，讓低 diversity text 更容易被標成 AI-like。我拒絕這個建議，因為它也會把詞彙較簡單的 casual human writing 推向 AI zone。相反地，我實作了 abstract-vocabulary sub-signal，權重設定為 20%，並相對降低 TTR sub-signal 的影響。我也在 Signal 2 中加入 balanced framing detection，權重為 15%，用來捕捉測試段落中常見的 “while X, it is Y” qualifier pattern。這些修改讓 AI paragraph 從 combined score 0.330 提升到 0.437。雖然有改善，但仍不足以跨過 0.70，因為根本問題是 TTR 本身需要被替換，而不是單純調整。

### Example 2：設計 confidence formula 與 disagreement penalty

我請 AI 協助設計一個 confidence score，讓它能捕捉三個彼此獨立的因素：combined score 距離 0.50 decision boundary 有多遠、兩個 signals 的一致程度，以及文字是否足夠長到可以信任結果。AI 提出了公式 `0.50 × distance + 0.30 × agreement + 0.20 × length_factor`，並額外建議當 `|S1 - S2| > 0.30` 時加入 0.20 的 disagreement penalty。

**我做了什麼修改。** AI 最初提出的是 0.15 penalty，而不是 0.20。在測試參考案例時，S1 = 0.82、S2 = 0.35（difference = 0.47），0.15 penalty 仍然會讓 confidence 超過 0.70，這感覺不合理：兩個 signals 主動互相矛盾時，不應該產生 high-confidence label。因此我把 penalty 提高到 0.20，讓這個案例的 confidence 維持在 0.544，低於 0.75 gate。至於 0.30 disagreement threshold，也就是 penalty 啟動的門檻，則保留 AI 原本的建議，因為它能捕捉有意義的 signal gap，同時不會對 0.10–0.20 這種常見小差異過度反應。
