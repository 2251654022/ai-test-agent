"""系统配置"""
import os

# LLM 配置
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "mock")  # anthropic | openai | mock
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o")

# 数据库
DATABASE_PATH = os.path.join(os.path.dirname(__file__), "data.db")

# 监听规则
MONITOR_RULES = {
    "negative_emotion_threshold": 0.6,   # 负面情绪得分阈值
    "unresolved_timeout_minutes": 15,     # 超时未解决判定
    "sensitive_keywords": ["投诉", "退款", "起诉", "315", "曝光", "差评"],
    "repeat_question_threshold": 3,        # 重复提问次数阈值
}

# 质检阈值
QUALITY_THRESHOLDS = {
    "flag_below_score": 6.0,    # 低于此总分标记为问题会话
    "dimension_alert": 5.0,     # 单维度低于此分标记
}

# 知识缺口
GAP_DETECTION = {
    "similarity_threshold": 0.5,  # TF-IDF 相似度阈值
    "min_low_score": 5.0,         # 触发缺口检测的最低质检分
}

# 定时任务
SCHEDULER_CONFIG = {
    "verification_day": "monday",   # 每周验证日
    "verification_hour": 9,         # 验证执行时间
    "sample_size": 50,              # 周度抽样数量
}

# Web 服务
WEB_HOST = "0.0.0.0"
WEB_PORT = 8000
