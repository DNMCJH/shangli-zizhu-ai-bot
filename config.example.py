# 上理资助 - 配置文件模板
# 
# ⚠️  这是 config.py 的模板文件，所有敏感值已替换为占位符
#     使用方法：
#       1. 复制此文件：cp config.example.py config.py
#       2. 填入你的真实值
#       3. 确保本文件（config.example.py）可以提交到 Git，config.py 已被 .gitignore 排除
#
import os
from dotenv import load_dotenv

load_dotenv()

# 微信公众号配置
WECHAT_APP_ID = os.getenv("WECHAT_APP_ID", "YOUR_APP_ID_HERE")              # 例: wx1234567890abcdef
WECHAT_ORIGINAL_ID = os.getenv("WECHAT_ORIGINAL_ID", "YOUR_ORIGINAL_ID_HERE")  # 例: gh_xxxxxxxxxxxx ← 被动回复必须用这个！
WECHAT_APP_SECRET = os.getenv("WECHAT_APP_SECRET", "YOUR_SECRET_HERE")      # 在公众号后台 → 设置 → 基本配置
WECHAT_TOKEN = os.getenv("WECHAT_TOKEN", "YOUR_TOKEN_HERE")                 # 自定义 Token，需与公众号后台一致
WECHAT_ENCODING_AES_KEY = os.getenv("WECHAT_ENCODING_AES_KEY", "")           # 消息加密密钥（可选）

# AI 配置（DeepSeek 平台 - 兼容 OpenAI 格式）
AI_API_KEY = os.getenv("AI_API_KEY") or os.getenv("DEEPSEEK_API_KEY", "YOUR_AI_KEY_HERE")
AI_BASE_URL = os.getenv("AI_BASE_URL") or os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
AI_MODEL = os.getenv("AI_MODEL") or os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
AI_TIMEOUT = int(os.getenv("AI_TIMEOUT", "10"))  # 秒

# 向后兼容别名
DEEPSEEK_API_KEY = AI_API_KEY
DEEPSEEK_BASE_URL = AI_BASE_URL
DEEPSEEK_MODEL = AI_MODEL
DEEPSEEK_TIMEOUT = AI_TIMEOUT

# QQ Bot 配置 (OneBot 协议)
QQ_BOT_ENABLED = os.getenv("QQ_BOT_ENABLED", "True").lower() == "true"
QQ_BOT_HTTP_URL = os.getenv("QQ_BOT_HTTP_URL", "http://localhost:3000")   # NapCat HTTP API 地址
QQ_GROUP_ID = os.getenv("QQ_GROUP_ID", "YOUR_QQ_GROUP_ID_HERE")          # 目标 QQ 群号
QQ_BOT_ACCESS_TOKEN = os.getenv("QQ_BOT_ACCESS_TOKEN", "")

# 数据库配置
DATABASE_PATH = os.getenv("DATABASE_PATH", "./data/bot.db")

# 服务配置
FLASK_HOST = os.getenv("FLASK_HOST", "0.0.0.0")
FLASK_PORT = int(os.getenv("FLASK_PORT", "5000"))
DEBUG = os.getenv("DEBUG", "False").lower() == "true"

# 会话配置
MAX_CONVERSATION_ROUNDS = int(os.getenv("MAX_CONVERSATION_ROUNDS", "10"))

# 评分配置
SCORE_THRESHOLD = int(os.getenv("SCORE_THRESHOLD", "5"))

# 分类器开关
CLASSIFIER_ENABLED = os.getenv("CLASSIFIER_ENABLED", "True").lower() == "true"

# 兜底回复
FALLBACK_REPLY = os.getenv(
    "FALLBACK_REPLY",
    "您好！我是上理资助智能助手，正在为您查询信息。如果回复较慢，请稍后再次提问~"
)

# ==================== RAG 知识库配置 ====================
# Embedding 模型（sentence-transformers）
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "paraphrase-multilingual-MiniLM-L12-v2")

# 文本切片参数
KB_CHUNK_SIZE = int(os.getenv("KB_CHUNK_SIZE", "500"))       # 每块最大字数
KB_CHUNK_OVERLAP = int(os.getenv("KB_CHUNK_OVERLAP", "100"))  # 块之间重叠
KB_TOP_K = int(os.getenv("KB_TOP_K", "3"))                     # 检索返回数量

# 是否启用 RAG（关闭后 AI 仅靠 System Prompt 回答）
RAG_ENABLED = os.getenv("RAG_ENABLED", "True").lower() == "true"
