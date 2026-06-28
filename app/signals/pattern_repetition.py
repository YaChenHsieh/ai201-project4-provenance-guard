"""
Signal 2: Pattern and Repetition Analysis

Examines repetitive or formulaic language patterns that are weakly associated
with AI-generated writing. Measures:

  - Formulaic transition phrase density
  - Repeated sentence openings (first 3 words)
  - Exact repeated phrases (3+ word n-grams)
  - Balanced list / parallel structure density

Each sub-signal returns a 0.0–1.0 score where 1.0 = more AI-like.
The final ai_likelihood is a weighted average of the sub-signals.

Limitations: poetry, speeches, song lyrics, and intentional anaphora
legitimately use repetition. A high score here is supporting evidence
only — never a standalone determination of authorship.
"""

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Dict, List

# ------------------------------------------------------------------
# Formulaic transition phrases (planning.md §6.2)
# ------------------------------------------------------------------
_TRANSITION_PHRASES: List[str] = [
    "furthermore",
    "in conclusion",
    "it is important to note",
    "it is worth noting",
    "on the other hand",
    "ultimately",
    "in summary",
    "to summarize",
    "in addition",
    "moreover",
    "as a result",
    "therefore",
    "consequently",
    "in other words",
    "that being said",
    "it should be noted",
    "first and foremost",
    "last but not least",
    "in terms of",
    "with that said",
    "having said that",
    # Hedging / obligation phrases common in AI-generated text
    "it is essential to",
    "it is crucial to",
    "it is necessary to",
    "broadly speaking",
    "as such",
    "plays a crucial role",
    "plays an important role",
    "plays a key role",
    "in many ways",
    "to a large extent",
]

# Qualifying connectors that signal balanced / hedged framing within a sentence.
# These differ from transition phrases: they appear mid-clause rather than
# opening a sentence, and signal the AI pattern of acknowledging a counterpoint.
_QUALIFYING_CONNECTORS: List[str] = [
    "while",
    "although",
    "even though",
    "despite",
    "nevertheless",
    "nonetheless",
    "though",
    "whereas",
    "in contrast",
    "admittedly",
]

# Score is neutral when content is too short to evaluate reliably
_MIN_SENTENCES = 3
_MIN_WORDS = 30

# Thresholds: at or above these densities the sub-signal score → 1.0
_TRANSITION_DENSITY_CAP = 0.25   # transitions per sentence
_OPENING_REPEAT_CAP = 0.50       # fraction of sentences sharing an opening
_PHRASE_REPEAT_CAP = 0.15        # repeated n-gram tokens / total words
_LIST_DENSITY_CAP = 0.30         # list-like sentences / total sentences
_BALANCED_FRAMING_CAP = 0.40     # fraction of sentences with qualifying connectors


# ------------------------------------------------------------------
# Result type
# ------------------------------------------------------------------
@dataclass
class PatternRepetitionResult:
    signal_name: str = "pattern_repetition"
    ai_likelihood: float = 0.0
    details: Dict[str, Any] = field(default_factory=dict)


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------
def _split_sentences(text: str) -> List[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [s.strip() for s in parts if s.strip()]


def _tokenize_words(text: str) -> List[str]:
    return re.findall(r"\b[a-zA-Z]+\b", text.lower())


def _sentence_opening(sentence: str, n: int = 2) -> str:
    """Return the first `n` words of a sentence as a lowercase string."""
    words = _tokenize_words(sentence)
    return " ".join(words[:n]) if len(words) >= n else " ".join(words)


def _ngrams(words: List[str], n: int) -> List[str]:
    return [" ".join(words[i : i + n]) for i in range(len(words) - n + 1)]


# ------------------------------------------------------------------
# Sub-signal scorers (each returns float in [0.0, 1.0])
# ------------------------------------------------------------------
def _transition_score(sentences: List[str], word_count: int) -> tuple[float, int]:
    """Fraction of sentences that contain a formulaic transition phrase."""
    if not sentences:
        return 0.5, 0
    count = 0
    for s in sentences:
        s_lower = s.lower()
        if any(phrase in s_lower for phrase in _TRANSITION_PHRASES):
            count += 1
    density = count / len(sentences)
    score = min(1.0, density / _TRANSITION_DENSITY_CAP)
    return round(score, 4), count


def _opening_repeat_score(sentences: List[str]) -> tuple[float, int]:
    """Fraction of sentences that share a repeated opening with at least one other."""
    if len(sentences) < _MIN_SENTENCES:
        return 0.5, 0
    openings = [_sentence_opening(s) for s in sentences]
    counts = Counter(openings)
    repeated = sum(1 for o in openings if counts[o] > 1)
    fraction = repeated / len(sentences)
    score = min(1.0, fraction / _OPENING_REPEAT_CAP)
    return round(score, 4), repeated


def _phrase_repeat_score(words: List[str]) -> tuple[float, int]:
    """
    Fraction of word tokens that belong to repeated 3-word n-grams.
    A 3-gram is 'repeated' if it appears more than once.
    """
    if len(words) < _MIN_WORDS:
        return 0.5, 0
    trigrams = _ngrams(words, 3)
    if not trigrams:
        return 0.0, 0
    counts = Counter(trigrams)
    repeated_count = sum(v for v in counts.values() if v > 1)
    # Each repeated trigram accounts for 3 tokens; cap to word count
    repeated_tokens = min(repeated_count * 3, len(words))
    density = repeated_tokens / len(words)
    score = min(1.0, density / _PHRASE_REPEAT_CAP)
    return round(score, 4), sum(1 for v in counts.values() if v > 1)


def _balanced_framing_score(sentences: List[str]) -> tuple[float, int]:
    """
    Fraction of sentences that contain a qualifying connector mid-clause.
    These connectors ('while', 'although', 'despite', etc.) are markers of
    the AI pattern of acknowledging a counterpoint within a single sentence —
    e.g. 'While X has benefits, it is important to consider Y.'
    """
    if not sentences:
        return 0.0, 0
    count = sum(
        1 for s in sentences
        if any(conn in s.lower() for conn in _QUALIFYING_CONNECTORS)
    )
    density = count / len(sentences)
    score = min(1.0, density / _BALANCED_FRAMING_CAP)
    return round(score, 4), count


def _list_structure_score(sentences: List[str]) -> tuple[float, int]:
    """
    Sentences that start with a list marker or are part of a numbered
    or bulleted sequence suggest formulaic, structured output.
    """
    if not sentences:
        return 0.0, 0
    list_pattern = re.compile(
        r"^(\s*[-•*]\s|\s*\d+[.)]\s|"
        r"(first|second|third|fourth|fifth|"
        r"finally|additionally|also|next|then),?\s)",
        re.IGNORECASE,
    )
    count = sum(1 for s in sentences if list_pattern.match(s))
    density = count / len(sentences)
    score = min(1.0, density / _LIST_DENSITY_CAP)
    return round(score, 4), count


# ------------------------------------------------------------------
# Public entry point
# ------------------------------------------------------------------
def analyze_pattern_repetition(text: str) -> PatternRepetitionResult:
    """
    Analyze `text` for repetitive and formulaic language patterns.

    Returns a PatternRepetitionResult with:
      - ai_likelihood in [0.0, 1.0]  (higher = more formulaic / AI-like)
      - details dict with raw counts

    Edge cases:
      - Fewer than 3 sentences: opening-repeat sub-signal is neutral (0.5).
      - Fewer than 30 words: phrase-repeat sub-signal is neutral (0.5).
      - Poetry / anaphora: will likely score high here; confidence scorer
        must weigh this against the stylometric signal before classifying.
    """
    sentences = _split_sentences(text)
    words = _tokenize_words(text)

    sentence_count = len(sentences)
    word_count = len(words)

    t_score, transition_count = _transition_score(sentences, word_count)
    o_score, repeated_openings = _opening_repeat_score(sentences)
    p_score, repeated_phrases = _phrase_repeat_score(words)
    l_score, list_count = _list_structure_score(sentences)
    b_score, balanced_count = _balanced_framing_score(sentences)

    # Weighted average.  Balanced framing (new) takes 15%; the original four
    # sub-signals are scaled to the remaining 85% in the same internal ratios
    # as before (transition 35%, opening 35%, phrase 20%, list 10% → scaled:
    # 30% / 30% / 17% / 8% ≈ 30% / 30% / 15% / 10% for round numbers).
    raw_ai = (
        0.30 * t_score
        + 0.30 * o_score
        + 0.15 * p_score
        + 0.10 * l_score
        + 0.15 * b_score
    )

    ai_likelihood = round(max(0.0, min(1.0, raw_ai)), 4)

    return PatternRepetitionResult(
        signal_name="pattern_repetition",
        ai_likelihood=ai_likelihood,
        details={
            "formulaic_transition_count": transition_count,
            "repeated_sentence_openings": repeated_openings,
            "repeated_phrase_count": repeated_phrases,
            "list_structure_count": list_count,
            "balanced_framing_count": balanced_count,
            "sentence_count": sentence_count,
            "word_count": word_count,
        },
    )
