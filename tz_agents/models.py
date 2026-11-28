from __future__ import annotations

from dataclasses import dataclass, field, asdict


class Criterion:
    AMBIGUITY = "Однозначность"
    COMPLETENESS = "Полнота"
    CONSISTENCY = "Непротиворечивость"
    TESTABILITY = "Проверяемость"
    TRACEABILITY = "Трассируемость"
    ATOMICITY = "Атомарность"
    COMPLIANCE = "Соответствие регуляторике"
    NFR = "Нефункциональные требования"
    SECURITY = "Информационная безопасность"

    ALL = [AMBIGUITY, COMPLETENESS, CONSISTENCY, TESTABILITY, TRACEABILITY,
           ATOMICITY, COMPLIANCE, NFR, SECURITY]


SEVERITIES = ["critical", "high", "medium", "low"]
SEVERITY_ORDER = {"critical": 4, "high": 3, "medium": 2, "low": 1}
SEVERITY_WEIGHT = {"critical": 10, "high": 5, "medium": 2, "low": 1}
SEVERITY_RU = {"critical": "Критическая", "high": "Высокая", "medium": "Средняя", "low": "Низкая"}

DOC = "DOC"  # идентификатор для замечаний уровня документа


@dataclass
class Requirement:
    id: str
    text: str
    section: str = ""
    line: int = 0
    has_explicit_id: bool = True
    duplicate_of: str = ""


@dataclass
class Document:
    title: str
    source: str
    sections: list[str]
    requirements: list[Requirement]
    full_text: str
    lines: list[str] = field(default_factory=list)

    def req(self, req_id: str) -> Requirement | None:
        for r in self.requirements:
            if r.id == req_id:
                return r
        return None

    @property
    def ids(self) -> set[str]:
        return {r.id for r in self.requirements}


@dataclass
class Finding:
    agent: str
    criterion: str
    severity: str
    message: str
    req_id: str = DOC
    quote: str = ""
    recommendation: str = ""
    reference: str = ""      # норма / стандарт
    basis: str = ""          # фрагмент базы знаний (RAG-обоснование)
    key: str = ""            # код проверки (для документных замечаний)
    confidence: float = 0.8
    source: str = "rules"    # rules | llm
    critic_note: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class AcceptanceCriterion:
    req_id: str
    given: str
    when: str
    then: str
    source: str = "rules"

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ClarifyingQuestion:
    """Уточняющий вопрос заказчику / владельцу продукта."""
    id: str
    question: str
    why: str
    options: list[str]
    severity: str
    criterion: str
    req_id: str = DOC
    refs: list[list[str]] = field(default_factory=list)  # [[req_id, criterion, key], ...] — какие дефекты закрывает ответ
    source: str = "rules"
    answer: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class AnalysisResult:
    document: Document
    findings: list[Finding]
    rejected: list[Finding]
    acceptance: list[AcceptanceCriterion]
    score: int
    grade: str
    criterion_scores: dict[str, int]
    compliance_matrix: list[dict]
    agent_stats: dict[str, dict]
    mode: str
    warnings: list[str] = field(default_factory=list)
    domains: list[str] = field(default_factory=list)
    jurisdiction: list[str] = field(default_factory=list)
    questions: list[ClarifyingQuestion] = field(default_factory=list)
    resolved: list[Finding] = field(default_factory=list)       # дефекты, закрытые ответами заказчика
    previous_score: int | None = None

    def severity_counts(self) -> dict[str, int]:
        c = {s: 0 for s in SEVERITIES}
        for f in self.findings:
            c[f.severity] = c.get(f.severity, 0) + 1
        return c

    def to_dict(self) -> dict:
        return {
            "title": self.document.title,
            "source": self.document.source,
            "mode": self.mode,
            "score": self.score,
            "grade": self.grade,
            "requirements_total": len(self.document.requirements),
            "severity_counts": self.severity_counts(),
            "criterion_scores": self.criterion_scores,
            "domains": self.domains,
            "jurisdiction": self.jurisdiction,
            "compliance_matrix": self.compliance_matrix,
            "agent_stats": self.agent_stats,
            "warnings": self.warnings,
            "requirements": [asdict(r) for r in self.document.requirements],
            "findings": [f.to_dict() for f in self.findings],
            "rejected_by_critic": [f.to_dict() for f in self.rejected],
            "acceptance_criteria": [a.to_dict() for a in self.acceptance],
            "clarifying_questions": [q.to_dict() for q in self.questions],
            "resolved_by_clarification": [f.to_dict() for f in self.resolved],
            "previous_score": self.previous_score,
        }
