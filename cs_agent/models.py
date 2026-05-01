"""Pydantic 数据模型"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

# ── 会话 ──
class Conversation(BaseModel):
    id: Optional[int] = None
    customer_id: str
    agent_name: str
    channel: str = "online"          # online/phone/email
    messages: str                    # JSON: [{"role":"customer"/"agent","content":"...","time":"..."}]
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_seconds: int = 0
    resolved: bool = False           # 是否解决
    flagged: bool = False            # 是否被监听Agent标记
    flag_reasons: str = ""           # JSON: ["reason1","reason2"]
    status: str = "pending"          # pending/flagged/analyzed/closed

# ── 质检报告 ──
class QualityReport(BaseModel):
    id: Optional[int] = None
    conversation_id: int
    total_score: float
    attitude_score: float            # 服务态度 1-10
    professionalism_score: float     # 专业度 1-10
    compliance_score: float          # 合规性 1-10
    efficiency_score: float          # 解决效率 1-10
    analysis_detail: str             # LLM 详细分析
    suggestions: str                 # 改进建议
    created_at: datetime

# ── 知识库条目 ──
class KnowledgeEntry(BaseModel):
    id: Optional[int] = None
    title: str
    content: str
    category: str                    # FAQ/product_manual/policy
    tags: str                        # JSON: ["tag1","tag2"]
    source_conversation_id: Optional[int] = None
    version: int = 1
    active: bool = True
    created_at: datetime
    updated_at: datetime

# ── 知识缺口 ──
class KnowledgeGap(BaseModel):
    id: Optional[int] = None
    conversation_id: int
    question: str                    # 客服无法回答的问题
    current_kb_match: str = ""       # 知识库中最近匹配的条目
    match_score: float = 0.0         # 匹配得分
    severity: str = "medium"         # low/medium/high/critical
    status: str = "open"             # open/in_progress/resolved
    detected_at: datetime

# ── 知识补丁 ──
class KnowledgePatch(BaseModel):
    id: Optional[int] = None
    gap_id: int
    title: str
    content: str
    category: str
    tags: str
    status: str = "pending_review"   # pending_review/approved/rejected/applied
    reviewer: str = ""
    review_comment: str = ""
    created_at: datetime

# ── 验证报告 ──
class VerificationReport(BaseModel):
    id: Optional[int] = None
    period_start: datetime
    period_end: datetime
    total_conversations: int
    avg_score_before: float
    avg_score_after: float
    resolution_rate_before: float
    resolution_rate_after: float
    gaps_found: int
    gaps_resolved: int
    knowledge_entries_added: int
    satisfaction_change: float        # 满意度变化百分比
    summary: str                      # LLM 生成总结
    created_at: datetime
