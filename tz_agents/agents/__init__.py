from .linguistic import LinguisticAgent
from .completeness import CompletenessAgent
from .consistency import ConsistencyAgent
from .compliance import ComplianceAgent
from .security import SecurityNFRAgent
from .testability import TestabilityAgent
from .traceability import TraceabilityAgent
from .critic import CriticAgent

REGISTRY = {
    a.name: a for a in (
        LinguisticAgent, CompletenessAgent, ConsistencyAgent, ComplianceAgent,
        SecurityNFRAgent, TestabilityAgent, TraceabilityAgent,
    )
}

__all__ = ["REGISTRY", "CriticAgent"] + [a.__name__ for a in REGISTRY.values()]
