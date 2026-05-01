"""LLM 调用抽象层 - 支持 Anthropic / OpenAI / Mock 三种模式"""
import json
import httpx
from config import LLM_PROVIDER, ANTHROPIC_API_KEY, ANTHROPIC_MODEL, OPENAI_API_KEY, OPENAI_MODEL

# ── Mock 响应数据（离线演示用）──
MOCK_QUALITY_ANALYSIS = {
    "attitude_score": 7,
    "professionalism_score": 6,
    "compliance_score": 8,
    "efficiency_score": 5,
    "analysis_detail": "客服整体表现尚可。开场问候规范，但在处理客户问题时，回复速度较慢（平均响应时间45秒），且对退款政策的解释不够清晰，导致客户反复追问。在情绪安抚方面，客服使用了标准话术但缺乏个性化关怀。",
    "suggestions": "1. 加强退款政策培训，确保客服能一次性清晰解答；2. 优化话术模板，增加针对常见问题的快速回复；3. 在客户表达不满时，主动升级给高级客服。",
    "total_score": 6.5,
}

MOCK_GAP_ANALYSIS = {
    "question": "客户询问：'为什么我的订单在APP上显示已发货但物流三天没有更新？'",
    "current_kb_match": "《物流查询FAQ》- 仅说明'请前往物流公司官网查询'",
    "match_score": 0.35,
    "severity": "high",
    "has_gap": True,
    "gap_description": "知识库缺少'物流长时间未更新的可能原因及客服应如何协助客户'的具体指引",
}

MOCK_PATCH_GENERATION = {
    "title": "物流信息超过48小时未更新的处理流程",
    "content": """## 问题描述
客户反映订单物流信息超过48小时未更新。

## 可能原因
1. 快递公司系统延迟（常见于双11/618等大促期间）
2. 包裹在转运中心滞留
3. 快递单号录入错误
4. 包裹丢失（概率极低）

## 客服处理流程
1. **第一步**：核实订单号和物流单号是否正确
2. **第二步**：在物流公司官网二次查询（而非仅依赖平台显示）
3. **第三步**：若确认超过48小时，联系物流公司客服获取最新状态
4. **第四步**：根据结果向客户反馈：预计送达时间 / 是否需要重新发货
5. **第五步**：记录工单，24小时内回访确认

## 标准话术
"非常抱歉给您带来困扰！我马上帮您核实物流情况。通常物流信息延迟更新有几种可能：大促期间系统繁忙、转运中心扫描延迟等。我先帮您在物流公司官网查询最新状态，稍后给您准确回复，您看可以吗？"

## 升级条件
- 超过72小时物流未更新 → 升级至物流专员
- 客户要求退款 → 按退款流程处理""",
    "category": "FAQ",
    "tags": '["物流", "配送", "订单查询", "客户投诉"]',
}

MOCK_VERIFICATION_SUMMARY = """本周系统自动质检覆盖 247 条会话，识别出 18 条问题会话，发现 5 个知识缺口。
已生成并审核通过 3 个知识库补丁。更新后的知识库在相关问题的解决率从 62% 提升至 78%。
客服团队对新增FAQ的使用率为 85%，客户满意度评分上升 0.8 分（5分制）。
建议：继续关注物流类和退款类问题的知识覆盖，这两个类别仍有改进空间。"""


async def call_llm(system_prompt: str, user_prompt: str, mock_type: str = "default") -> str:
    """统一的 LLM 调用接口"""
    if LLM_PROVIDER == "mock":
        return _mock_response(mock_type)

    if LLM_PROVIDER == "anthropic":
        return await _call_anthropic(system_prompt, user_prompt)
    elif LLM_PROVIDER == "openai":
        return await _call_openai(system_prompt, user_prompt)
    else:
        raise ValueError(f"Unknown LLM_PROVIDER: {LLM_PROVIDER}")


def _mock_response(mock_type: str) -> str:
    """返回模拟 LLM 响应"""
    if mock_type == "quality_analysis":
        return json.dumps(MOCK_QUALITY_ANALYSIS, ensure_ascii=False)
    elif mock_type == "gap_detection":
        return json.dumps(MOCK_GAP_ANALYSIS, ensure_ascii=False)
    elif mock_type == "patch_generation":
        return json.dumps(MOCK_PATCH_GENERATION, ensure_ascii=False)
    elif mock_type == "verification_summary":
        return MOCK_VERIFICATION_SUMMARY
    else:
        return json.dumps({"result": "mock_ok"}, ensure_ascii=False)


async def _call_anthropic(system_prompt: str, user_prompt: str) -> str:
    """调用 Anthropic Claude API"""
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": ANTHROPIC_MODEL,
                "max_tokens": 4096,
                "system": system_prompt,
                "messages": [{"role": "user", "content": user_prompt}],
            },
        )
        data = resp.json()
        return data["content"][0]["text"]


async def _call_openai(system_prompt: str, user_prompt: str) -> str:
    """调用 OpenAI API"""
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {OPENAI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": OPENAI_MODEL,
                "max_tokens": 4096,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            },
        )
        data = resp.json()
        return data["choices"][0]["message"]["content"]
