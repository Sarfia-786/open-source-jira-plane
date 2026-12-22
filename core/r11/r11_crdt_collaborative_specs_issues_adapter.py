"""LWW-Element-Set CRDT merge and deterministic span extraction adapter."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable

from core.r11.r11_crdt_collaborative_specs_issues_schema import CRDTBlockOp


@dataclass(frozen=True)
class MergedBlock:
    """Winning non-deleted block state after LWW-Element-Set merge."""

    block_id: str
    replica_id: str
    hlc_ts: int
    content: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize merged block to a JSON-compatible dictionary."""
        return {
            "block_id": self.block_id,
            "replica_id": self.replica_id,
            "hlc_ts": self.hlc_ts,
            "content": self.content,
        }


@dataclass(frozen=True)
class CRDTMergeResult:
    """Deterministic convergence snapshot produced by LWWSpecCRDT."""

    merged_blocks: tuple[MergedBlock, ...]
    tombstones: tuple[str, ...]
    merged_text: str


class LWWSpecCRDT:
    """Last-Writer-Wins Element-Set CRDT with strict tombstone preservation.

    Tie-breaking uses ``(hlc_ts, replica_id)`` lexicographically. Once a block
    receives a tombstone (``deleted=True``), it is permanently retained in the
    tombstone set so deleted blocks never resurrect under any op ordering.
    """

    def __init__(self) -> None:
        self._live_blocks: dict[str, CRDTBlockOp] = {}
        self._tombstones: dict[str, CRDTBlockOp] = {}

    @staticmethod
    def _is_newer(candidate: CRDTBlockOp, current: CRDTBlockOp) -> bool:
        return (candidate.hlc_ts, candidate.replica_id) > (
            current.hlc_ts,
            current.replica_id,
        )

    def apply(self, op: CRDTBlockOp) -> None:
        """Apply a single CRDT block operation idempotently."""
        block_id = op.block_id
        if op.deleted:
            existing_tombstone = self._tombstones.get(block_id)
            if existing_tombstone is None or self._is_newer(
                op, existing_tombstone
            ):
                self._tombstones[block_id] = op
            self._live_blocks.pop(block_id, None)
            return

        if block_id in self._tombstones:
            # Strict tombstone preservation: deleted blocks never resurrect.
            return

        existing_live = self._live_blocks.get(block_id)
        if existing_live is None or self._is_newer(op, existing_live):
            self._live_blocks[block_id] = op

    def apply_many(self, ops: Iterable[CRDTBlockOp]) -> None:
        """Apply a sequence of CRDT block operations."""
        for op in ops:
            self.apply(op)

    def snapshot(self) -> CRDTMergeResult:
        """Return a deterministic merged view of live blocks and tombstones."""
        ordered_live = tuple(
            MergedBlock(
                block_id=op.block_id,
                replica_id=op.replica_id,
                hlc_ts=op.hlc_ts,
                content=op.content,
            )
            for _, op in sorted(
                self._live_blocks.items(), key=lambda item: item[0]
            )
        )
        ordered_tombstones = tuple(sorted(self._tombstones.keys()))
        merged_text = "\n".join(block.content for block in ordered_live)
        return CRDTMergeResult(
            merged_blocks=ordered_live,
            tombstones=ordered_tombstones,
            merged_text=merged_text,
        )

    @classmethod
    def merge_ops(cls, ops: Iterable[CRDTBlockOp]) -> CRDTMergeResult:
        """Merge operations into a fresh LWWSpecCRDT instance."""
        crdt = cls()
        crdt.apply_many(ops)
        return crdt.snapshot()


@dataclass(frozen=True)
class ExtractedSpan:
    """Verifiable verbatim character span extracted from merged text."""

    category: str
    start_offset: int
    end_offset: int
    quote: str
    confidence: float
    rule_id: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize extracted span to a JSON-compatible dictionary."""
        return {
            "category": self.category,
            "start_offset": self.start_offset,
            "end_offset": self.end_offset,
            "quote": self.quote,
            "confidence": self.confidence,
            "rule_id": self.rule_id,
        }


@dataclass(frozen=True)
class _HeuristicRule:
    rule_id: str
    category: str
    pattern: re.Pattern[str]
    base_confidence: float


_AC_BOOST_RE = re.compile(
    r"\b(?:verify|assert|returns?\s+\d{3}|within\s+\d+|100%|zero)\b",
    re.IGNORECASE,
)
_RISK_BOOST_RE = re.compile(
    r"\b(?:critical|high|sev[0-2]|mitigation|rollback|data\s+loss)\b",
    re.IGNORECASE,
)

_EXTRACTION_RULES: tuple[_HeuristicRule, ...] = (
    _HeuristicRule(
        rule_id="ac_explicit_label",
        category="acceptance_criteria",
        pattern=re.compile(
            r"(?:AC\s*[-#:]?\s*\d+|acceptance\s+criteria)\s*[:\-]\s*[^\n]+",
            re.IGNORECASE,
        ),
        base_confidence=0.92,
    ),
    _HeuristicRule(
        rule_id="ac_gherkin_clause",
        category="acceptance_criteria",
        pattern=re.compile(
            r"\b(?:Given|When|Then)\b[^\n]+",
            re.IGNORECASE,
        ),
        base_confidence=0.88,
    ),
    _HeuristicRule(
        rule_id="ac_checkbox_or_verify",
        category="acceptance_criteria",
        pattern=re.compile(
            r"(?:\[[ xX]\]|[-*]\s+Verify\b)[^\n]+",
            re.IGNORECASE,
        ),
        base_confidence=0.85,
    ),
    _HeuristicRule(
        rule_id="ac_normative_requirement",
        category="acceptance_criteria",
        pattern=re.compile(
            r"[^\n]*\b(?:must\s+not|shall\s+not|must|shall)\b[^\n]+",
            re.IGNORECASE,
        ),
        base_confidence=0.80,
    ),
    _HeuristicRule(
        rule_id="risk_explicit_marker",
        category="risk_marker",
        pattern=re.compile(
            r"\b(?:RISK|BLOCKER|CRITICAL|SEV[0-2]|WARNING|SECURITY\s+RISK)"
            r"\b\s*[:\-]?\s*[^\n]+",
            re.IGNORECASE,
        ),
        base_confidence=0.93,
    ),
    _HeuristicRule(
        rule_id="risk_failure_or_security",
        category="risk_marker",
        pattern=re.compile(
            r"[^\n]*\b(?:data\s+loss|downtime|breaking\s+change|"
            r"race\s+condition|deadlock|ssrf|sql\s+injection|xss|"
            r"privilege\s+escalation|single\s+point\s+of\s+failure|"
            r"rollback\s+risk|regression\s+risk)\b[^\n]+",
            re.IGNORECASE,
        ),
        base_confidence=0.84,
    ),
    _HeuristicRule(
        rule_id="risk_dependency_or_uncertainty",
        category="risk_marker",
        pattern=re.compile(
            r"[^\n]*\b(?:risk\s+of|blocked\s+by|dependency\s+risk|"
            r"high\s+risk|mitigation\s+required|unmitigated)\b[^\n]+",
            re.IGNORECASE,
        ),
        base_confidence=0.78,
    ),
)


class StructuredSpanExtractor:
    """Deterministic hybrid heuristic extractor for grounded spec spans."""

    def __init__(
        self,
        rules: tuple[_HeuristicRule, ...] = _EXTRACTION_RULES,
    ) -> None:
        self._rules = rules

    @staticmethod
    def _calibrate_confidence(
        base: float,
        category: str,
        quote: str,
    ) -> float:
        score = base
        if len(quote) < 15:
            score -= 0.06
        elif len(quote) >= 40:
            score += 0.02

        boost_re = (
            _AC_BOOST_RE
            if category == "acceptance_criteria"
            else _RISK_BOOST_RE
        )
        matches = boost_re.findall(quote)
        if len(matches) >= 2:
            score += 0.04
        elif len(matches) == 1:
            score += 0.02

        clamped = max(0.0, min(1.0, score))
        return round(clamped, 4)

    @staticmethod
    def _trim_verbatim_offsets(
        text: str,
        start: int,
        end: int,
    ) -> tuple[int, int, str]:
        while start < end and text[start].isspace():
            start += 1
        while end > start and text[end - 1].isspace():
            end -= 1
        return start, end, text[start:end]

    @staticmethod
    def _overlaps(a: ExtractedSpan, b: ExtractedSpan) -> bool:
        return a.category == b.category and not (
            a.end_offset <= b.start_offset or b.end_offset <= a.start_offset
        )

    def extract(self, merged_text: str) -> tuple[ExtractedSpan, ...]:
        """Extract verifiable verbatim spans with calibrated confidence."""
        if not merged_text:
            return ()

        candidates: list[ExtractedSpan] = []
        for rule in self._rules:
            for match in rule.pattern.finditer(merged_text):
                start, end, quote = self._trim_verbatim_offsets(
                    merged_text, match.start(), match.end()
                )
                if not quote:
                    continue
                confidence = self._calibrate_confidence(
                    rule.base_confidence, rule.category, quote
                )
                candidates.append(
                    ExtractedSpan(
                        category=rule.category,
                        start_offset=start,
                        end_offset=end,
                        quote=quote,
                        confidence=confidence,
                        rule_id=rule.rule_id,
                    )
                )

        # Deduplicate overlapping spans of the same category, preferring
        # higher confidence, then longer verbatim coverage, then earlier start.
        prioritized = sorted(
            candidates,
            key=lambda s: (
                -s.confidence,
                -(s.end_offset - s.start_offset),
                s.start_offset,
                s.rule_id,
            ),
        )
        accepted: list[ExtractedSpan] = []
        for span in prioritized:
            if any(self._overlaps(span, kept) for kept in accepted):
                continue
            accepted.append(span)

        accepted.sort(key=lambda s: (s.start_offset, s.end_offset, s.category))
        return tuple(accepted)
