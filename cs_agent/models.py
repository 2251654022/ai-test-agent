"""数据模型（使用标准库 dataclasses）"""
from dataclasses import dataclass, field
from typing import Optional

# ── 会话 ──
@dataclass
class Conversation:
    customer_id: str
    agent_name: str
    messages: str                    # JSON: [{"role":"customer"/"agent","content":"...","time":"..."}]
    start_time: str
    id: Optional[int] = None
    channel: str = "online"
    end_time: Optional[str] = None
    duration_seconds: int = 0
    resolved: bool = False
    flagged: bool = False
    flag_reasons: str = ""
    status: str = "pending"

# ── 质检报告 ──
@dataclass
class QualityReport:
    conversation_id: int
    total_score: float
    attitude_score: float
    professionalism_score: float
    compliance_score: float
    efficiency_score: float
    analysis_detail: str
    suggestions: str
    created_at: str
    id: Optional[int] = None

# ── 知识库条目 ──
@dataclass
class KnowledgeEntry:
    title: str
    content: str
    created_at: str
    updated_at: str
    id: Optional[int] = None
    category: str = "FAQ"
    tags: str = "[]"
    source_conversation_id: Optional[int] = None
    version: int = 1
    active: bool = True

# ── 知识缺口 ──
@dataclass
class KnowledgeGap:
    conversation_id: int
    question: str
    detected_at: str
    id: Optional[int] = None
    current_kb_match: str = ""
    match_score: float = 0.0
    severity: str = "medium"
    status: str = "open"

# ── 知识补丁 ──
@dataclass
class KnowledgePatch:
    gap_id: int
    title: str
    content: str
    created_at: str
    id: Optional[int] = None
    category: str = "FAQ"
    tags: str = "[]"
    status: str = "pending_review"
    reviewer: str = ""
    review_comment: str = ""

# ── 验证报告 ──
@dataclass
class VerificationReport:
    period_start: str
    period_end: str
    total_conversations: int
    avg_score_before: float
    avg_score_after: float
    resolution_rate_before: float
    resolution_rate_after: float
    gaps_found: int
    gaps_resolved: int
    knowledge_entries_added: int
    satisfaction_change: float
    summary: str
    created_at: str
    id: Optional[int] = None
