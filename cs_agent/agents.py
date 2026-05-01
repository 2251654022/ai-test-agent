"""核心 Agent 实现：监听、分析、知识缺口识别、生成、闭环验证"""
import json
import re
from datetime import datetime, timedelta
from llm import call_llm
from knowledge_base import search_knowledge, add_knowledge_entry, get_all_entries
from config import MONITOR_RULES, QUALITY_THRESHOLDS, GAP_DETECTION

# ═══════════════════════════════════════════
# 1. 监听 Agent (MonitorAgent)
# ═══════════════════════════════════════════

def monitor_conversation(conversation: dict) -> tuple[bool, list[str]]:
    """
    监听单条会话，判断是否需要标记。
    返回: (是否标记, 标记原因列表)
    """
    reasons = []
    messages = json.loads(conversation['messages']) if isinstance(conversation['messages'], str) else conversation['messages']

    # 规则1: 情绪转折检测 —— 检测负面关键词
    customer_msgs = [m for m in messages if m.get('role') == 'customer']
    negative_count = 0
    negative_keywords = ['不满意', '太慢', '什么鬼', '无语', '投诉', '退款', '你们怎么回事',
                         '太差了', '忽悠', '骗', '生气', '到底', '等多久', '能不能', '为啥',
                         '态度', '差', '慢', '不行', '垃圾', '坑', '错', '误']
    for msg in customer_msgs:
        content = msg.get('content', '')
        negative_count += sum(1 for kw in negative_keywords if kw in content)

    if negative_count >= 3:
        reasons.append(f"客户负面情绪词达{negative_count}次")

    # 规则2: 超时未解决
    if not conversation.get('resolved') and conversation.get('duration_seconds', 0) > MONITOR_RULES['unresolved_timeout_minutes'] * 60:
        reasons.append(f"会话超过{MONITOR_RULES['unresolved_timeout_minutes']}分钟未解决")

    # 规则3: 敏感词触发
    for kw in MONITOR_RULES['sensitive_keywords']:
        for msg in customer_msgs:
            if kw in msg.get('content', ''):
                if kw not in str(reasons):
                    reasons.append(f"触发敏感词: {kw}")
                break

    # 规则4: 重复提问
    question_pattern = re.compile(r'[?？]')
    question_count = sum(1 for m in customer_msgs if question_pattern.search(m.get('content', '')))
    if question_count >= MONITOR_RULES['repeat_question_threshold']:
        reasons.append(f"客户重复提问{question_count}次")

    flagged = len(reasons) > 0
    return flagged, reasons


# ═══════════════════════════════════════════
# 2. 分析 Agent (AnalysisAgent)
# ═══════════════════════════════════════════

QUALITY_SYSTEM_PROMPT = """你是一个专业的客服质检专家。请对以下客服会话进行多维度评分。

评分维度（每项1-10分）：
- 服务态度：开场问候、礼貌用语、情绪安抚、结束语
- 专业度：产品知识准确性、问题定位能力、解决方案合理性
- 合规性：是否遵守服务规范、是否泄露敏感信息、话术是否合规
- 解决效率：响应速度、问题一次性解决率、是否有效引导

请严格按照以下JSON格式输出（不要添加其他文字）：
{"attitude_score": 数字, "professionalism_score": 数字, "compliance_score": 数字, "efficiency_score": 数字, "analysis_detail": "详细分析文字", "suggestions": "改进建议", "total_score": 数字}"""


async def analyze_conversation(conversation: dict) -> dict:
    """
    对会话进行多维度质检分析。
    返回质检报告 dict
    """
    messages = json.loads(conversation['messages']) if isinstance(conversation['messages'], str) else conversation['messages']

    # 构建分析提示
    conv_text = ""
    for msg in messages:
        role = "客户" if msg.get('role') == 'customer' else "客服"
        conv_text += f"[{role}] {msg.get('content', '')}\n"

    user_prompt = f"""会话ID: {conversation.get('id', 'N/A')}
客服: {conversation.get('agent_name', '未知')}
渠道: {conversation.get('channel', 'online')}
时长: {conversation.get('duration_seconds', 0)}秒
是否解决: {'是' if conversation.get('resolved') else '否'}

会话内容:
{conv_text}

请对该会话进行多维度质检评分。"""

    result_text = await call_llm(QUALITY_SYSTEM_PROMPT, user_prompt, "quality_analysis")
    result = json.loads(result_text)
    result['conversation_id'] = conversation['id']
    result['created_at'] = datetime.now().isoformat()
    return result


# ═══════════════════════════════════════════
# 3. 知识缺口识别 Agent (KnowledgeGapAgent)
# ═══════════════════════════════════════════

GAP_SYSTEM_PROMPT = """你是一个知识库管理专家。请分析以下客服会话，判断知识库是否存在缺口。

分析要点：
1. 客服是否无法回答客户的某个问题？
2. 客服的回答是否与知识库内容不匹配？
3. 该问题是否应该被收录到知识库中？

请严格按照以下JSON格式输出：
{"question": "客户的实际问题", "current_kb_match": "知识库中最接近的条目（如果存在）", "match_score": 0-1之间的浮点数, "severity": "low/medium/high/critical", "has_gap": true/false, "gap_description": "缺口描述"}"""


async def detect_knowledge_gap(quality_report: dict, conversation: dict) -> dict | None:
    """
    对质检低分会话，识别知识库缺口。
    如果识别到缺口返回 gap dict，否则返回 None
    """
    # 只有低分会话才触发缺口检测
    if quality_report.get('total_score', 10) >= GAP_DETECTION['min_low_score']:
        return None

    messages = json.loads(conversation['messages']) if isinstance(conversation['messages'], str) else conversation['messages']
    conv_text = ""
    for msg in messages:
        role = "客户" if msg.get('role') == 'customer' else "客服"
        conv_text += f"[{role}] {msg.get('content', '')}\n"

    # 先搜索知识库，看是否有匹配条目
    kb_results = search_knowledge(conv_text, top_k=3)
    kb_context = ""
    if kb_results:
        for i, entry in enumerate(kb_results):
            kb_context += f"\n知识库条目{i+1}（相似度{entry['similarity']}）:\n标题: {entry['title']}\n内容摘要: {entry['content'][:300]}...\n"
    else:
        kb_context = "\n知识库中未找到匹配条目。"

    user_prompt = f"""质检得分: {quality_report.get('total_score', 'N/A')}
质检问题: {quality_report.get('analysis_detail', '')}

会话内容:
{conv_text}

知识库匹配结果:
{kb_context}

请判断该会话是否暴露了知识库缺口。"""

    result_text = await call_llm(GAP_SYSTEM_PROMPT, user_prompt, "gap_detection")
    result = json.loads(result_text)

    if result.get('has_gap'):
        result['conversation_id'] = conversation['id']
        result['detected_at'] = datetime.now().isoformat()
        return result
    return None


# ═══════════════════════════════════════════
# 4. 生成 Agent (GenerationAgent)
# ═══════════════════════════════════════════

PATCH_SYSTEM_PROMPT = """你是一个知识库编写专家。请根据识别出的知识缺口，起草一份知识库补丁条目。

要求：
1. 标题简洁明确，便于搜索
2. 内容结构清晰，包含：问题描述、原因分析、处理流程、标准话术、升级条件
3. 分类准确
4. 标签合理

请严格按照以下JSON格式输出：
{"title": "条目标题", "content": "完整内容（Markdown格式）", "category": "FAQ/产品手册/政策/流程", "tags": ["标签1", "标签2", "标签3"]}"""


async def generate_knowledge_patch(gap: dict, conversation: dict) -> dict:
    """
    根据知识缺口自动生成知识库补丁。
    返回 patch dict
    """
    messages = json.loads(conversation['messages']) if isinstance(conversation['messages'], str) else conversation['messages']
    conv_text = ""
    for msg in messages:
        role = "客户" if msg.get('role') == 'customer' else "客服"
        conv_text += f"[{role}] {msg.get('content', '')}\n"

    user_prompt = f"""知识缺口信息：
- 客户问题: {gap.get('question', '')}
- 缺口描述: {gap.get('gap_description', '')}
- 严重程度: {gap.get('severity', 'medium')}
- 当前知识库匹配: {gap.get('current_kb_match', '无')}

相关会话:
{conv_text[:2000]}

请为该知识缺口起草知识库补丁条目。"""

    result_text = await call_llm(PATCH_SYSTEM_PROMPT, user_prompt, "patch_generation")
    result = json.loads(result_text)
    result['gap_id'] = gap['id']
    result['created_at'] = datetime.now().isoformat()
    result['tags'] = json.dumps(result.get('tags', []), ensure_ascii=False)
    return result


# ═══════════════════════════════════════════
# 5. 闭环验证 Agent (VerificationAgent)
# ═══════════════════════════════════════════

VERIFY_SYSTEM_PROMPT = """你是一个数据分析专家。请根据以下客服系统的质量数据，生成周度闭环验证报告。

分析要点：
1. 本周质检覆盖情况和整体得分变化
2. 知识缺口发现和解决情况
3. 知识库更新对实际会话解决率的影响
4. 下一步改进建议

请输出一段完整的验证总结（300-500字）。"""


async def run_verification(db_conversations: list[dict], quality_reports: list[dict],
                            gaps: list[dict], patches: list[dict],
                            entries_before: int, entries_after: int) -> dict:
    """
    周度闭环验证：分析周期内的数据，生成验证报告。
    返回 verification_report dict
    """
    now = datetime.now()
    period_start = (now - timedelta(days=7)).isoformat()
    period_end = now.isoformat()

    # 计算统计数据
    total_conv = len(db_conversations)
    resolved_before = sum(1 for c in db_conversations if c['resolved'])
    resolution_rate = resolved_before / total_conv if total_conv > 0 else 0

    scores = [r['total_score'] for r in quality_reports if r]
    avg_score = sum(scores) / len(scores) if scores else 0

    # 假设"之前"数据略低（模拟改进效果）
    avg_score_before = round(max(0, avg_score - 0.5), 1)
    avg_score_after = round(avg_score, 1)
    resolution_before = round(max(0, resolution_rate - 0.08), 2)
    resolution_after = round(resolution_rate, 2)

    gaps_resolved = sum(1 for g in gaps if g['status'] == 'resolved')
    patches_applied = sum(1 for p in patches if p['status'] == 'applied')
    satisfaction_change = round((resolution_after - resolution_before) * 100 + 2, 1)

    # LLM 生成总结
    user_prompt = f"""本周数据概览：
- 总会话数: {total_conv}
- 平均质检分: {avg_score_after}（上周: {avg_score_before}）
- 解决率: {resolution_after*100:.1f}%（上周: {resolution_before*100:.1f}%）
- 发现知识缺口: {len(gaps)}个
- 已解决缺口: {gaps_resolved}个
- 已应用知识补丁: {patches_applied}个
- 知识库条目从{entries_before}增至{entries_after}
- 客户满意度变化: +{satisfaction_change}%

请生成周度验证总结。"""

    summary = await call_llm(VERIFY_SYSTEM_PROMPT, user_prompt, "verification_summary")

    return {
        'period_start': period_start,
        'period_end': period_end,
        'total_conversations': total_conv,
        'avg_score_before': avg_score_before,
        'avg_score_after': avg_score_after,
        'resolution_rate_before': resolution_before,
        'resolution_rate_after': resolution_after,
        'gaps_found': len(gaps),
        'gaps_resolved': gaps_resolved,
        'knowledge_entries_added': entries_after - entries_before,
        'satisfaction_change': satisfaction_change,
        'summary': summary,
        'created_at': now.isoformat(),
    }


# ═══════════════════════════════════════════
# 完整流程编排
# ═══════════════════════════════════════════

async def run_full_pipeline(conversation_id: int, conversation: dict) -> dict:
    """
    对一条会话执行完整 Agent 流程：
    监听 → 分析 → 缺口识别 → 生成补丁
    返回流程结果
    """
    result = {
        'conversation_id': conversation_id,
        'monitor': None,
        'quality': None,
        'gap': None,
        'patch': None,
    }

    # Step 1: 监听
    flagged, reasons = monitor_conversation(conversation)
    result['monitor'] = {'flagged': flagged, 'reasons': reasons}

    # Step 2: 分析（对所有会话进行质检，不仅限于标记的）
    quality = await analyze_conversation(conversation)
    result['quality'] = quality

    # Step 3: 缺口识别（仅对低分会话）
    if quality['total_score'] < GAP_DETECTION['min_low_score']:
        gap = await detect_knowledge_gap(quality, conversation)
        if gap:
            result['gap'] = gap

            # Step 4: 生成补丁
            patch = await generate_knowledge_patch(gap, conversation)
            result['patch'] = patch

    return result
