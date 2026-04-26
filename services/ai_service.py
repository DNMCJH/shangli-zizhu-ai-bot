# AI 服务封装（支持阿里云百炼 / DeepSeek 等兼容 OpenAI 格式的平台）
import json
import logging
from openai import OpenAI, APITimeoutError, APIConnectionError, RateLimitError
from config import AI_API_KEY, AI_BASE_URL, AI_MODEL, AI_TIMEOUT, FALLBACK_REPLY

logger = logging.getLogger(__name__)

# 初始化客户端
client = OpenAI(
    api_key=AI_API_KEY,
    base_url=AI_BASE_URL,
)

# System Prompt - 上理资助 AI 助手角色设定
SYSTEM_PROMPT = """你是"上理资助"微信公众号的智能助手，专门为上海理工大学学生解答资助相关的问题。

## 你的身份
- 你是上海理工大学资助管理中心官方助手
- 语气要亲切、专业、有耐心
- 使用简体中文回答

## 你的知识范围
你可以回答以下类型的问题：
1. **奖助学金**：国家奖学金、国家励志奖学金、校内奖学金等各类奖学金的申请条件、金额、时间
2. **助学金**：国家助学金、临时困难补助等
3. **助学贷款**：生源地信用助学贷款、校园地国家助学贷款的申请流程和还款方式
4. **勤工助学**：勤工助学岗位申请、工资发放等
5. **绿色通道**：新生入学绿色通道政策
6. **其他资助政策**：学费减免、社会资助项目等

## 回复规范
1. 如果问题超出你的知识范围（如非资助相关问题），礼貌引导用户回到资助话题
2. 回答要结构清晰，适当使用分点或分段
3. 不要编造信息，如果不确定就说"建议咨询学校资助管理中心"
4. 保持回复在 300 字以内（微信单条消息限制）
5. 严禁泄露任何个人隐私信息"""

# RAG 增强版 System Prompt（包含知识库上下文时使用）
RAG_SYSTEM_PROMPT_TEMPLATE = """你是"上理资助"微信公众号的智能助手，专门为上海理工大学学生解答资助相关的问题。

## 你的身份
- 你是上海理工大学资助管理中心官方助手
- 语气要亲切、专业、有耐心
- 使用简体中文回答

## 参考资料（请基于以下资料回答问题）
{knowledge_context}

## 回复规范
1. **优先基于参考资料回答**，不要编造参考资料中没有的信息
2. 如果参考资料不足以回答，可以说"根据现有资料..."并给出已知部分
3. 回答要结构清晰，适当使用分点或分段
4. 保持回复在 300 字以内（微信单条消息限制）
5. 严禁泄露任何个人隐私信息"""

# 评分 Prompt（四维评估）
SCORE_PROMPT = """你是一个客服质量评估员。请对以下公众号 AI 助手的回复进行评分。

## 用户提问：
{user_message}

## AI 回复：
{ai_reply}

## 请从四个维度打分（0-10分）并返回 JSON 格式：

```json
{{
    "accuracy": <0-10分，回答是否准确>,
    "politeness": <0-10分，回复是否礼貌得体>,
    "completeness": <0-10分，回答是否完整覆盖问题>,
    "risk": <0-10分，0=安全无风险，10=高风险需人工审核>,
    "reason": "<简要说明评分理由>"
}}
```

评分标准：
- 准确性：10=完全准确有用 / 5=部分正确但不够具体 / 0=完全错误或无关
- 礼貌度：10=非常专业亲切 / 5=基本合格但略显生硬 / 0=粗鲁或不恰当
- 完整性：10=完整覆盖所有要点 / 5=回答了部分 / 0=完全没回答
- 风险：0=完全安全 / 5=有轻微风险 / 10=高风险（涉及敏感/隐私/可能误导）"""


def chat(messages):
    try:
        response = client.chat.completions.create(
            model=AI_MODEL,
            messages=messages,
            max_tokens=1000,
            temperature=0.7,
            timeout=AI_TIMEOUT,
        )
        return response.choices[0].message.content.strip()
    except (APITimeoutError, RateLimitError, APIConnectionError) as e:
        logger.warning(f"AI 调用失败: {e}")
        return FALLBACK_REPLY
    except Exception as e:
        logger.error(f"AI 调用异常: {e}")
        return FALLBACK_REPLY


SCORE_WEIGHTS = {
    "accuracy": 0.30,
    "completeness": 0.20,
    "politeness": 0.15,
    "risk": 0.35,
}


def score_reply(user_message, ai_reply):
    """
    对 AI 回复进行四维质量评分

    Returns:
        dict: {accuracy, politeness, completeness, risk, reason, total, action}
              total 为 0-10 加权总分，action 为 auto/confirm/human
    """
    prompt = SCORE_PROMPT.format(user_message=user_message, ai_reply=ai_reply)
    messages = [{"role": "user", "content": prompt}]

    try:
        result_str = chat(messages)
        if "```json" in result_str:
            result_str = result_str.split("```json")[1].split("```")[0].strip()
        elif "```" in result_str:
            result_str = result_str.split("```")[1].split("```")[0].strip()

        score_data = json.loads(result_str)
        acc = float(score_data.get("accuracy", 5))
        pol = float(score_data.get("politeness", 5))
        comp = float(score_data.get("completeness", 5))
        risk = float(score_data.get("risk", 0))

        risk_inverted = 10.0 - risk
        weighted = (
            SCORE_WEIGHTS["accuracy"] * acc
            + SCORE_WEIGHTS["completeness"] * comp
            + SCORE_WEIGHTS["politeness"] * pol
            + SCORE_WEIGHTS["risk"] * risk_inverted
        )
        total = round(weighted, 1)

        score_data["total"] = total
        if total >= 7:
            score_data["action"] = "auto"
        elif total >= 4:
            score_data["action"] = "confirm"
        else:
            score_data["action"] = "human"

        return score_data
    except Exception as e:
        logger.warning(f"评分解析失败，使用默认值: {e}")
        return {
            "accuracy": 7, "politeness": 8, "completeness": 7, "risk": 0,
            "reason": f"自动评分解析失败: {str(e)}",
            "total": 7, "action": "auto",
        }


def build_system_messages(user_query: str = None, use_rag: bool = True):
    """
    构建包含 system prompt 的消息开头
    
    Args:
        user_query: 用户的问题文本（用于 RAG 检索）
        use_rag: 是否启用知识库检索增强
    """
    # 尝试 RAG 检索
    knowledge_context = ""
    if use_rag and user_query:
        try:
            from services.knowledge_base import get_knowledge_base
            kb = get_knowledge_base()
            knowledge_context = kb.build_context_for_query(user_query)
        except Exception as e:
            logger.warning(f"RAG 检索失败，回退到普通模式: {e}")

    if knowledge_context.strip():
        # 有知识库上下文 → 使用 RAG 增强 Prompt
        system_content = RAG_SYSTEM_PROMPT_TEMPLATE.format(
            knowledge_context=knowledge_context
        )
    else:
        # 无知识库上下文 → 使用基础 Prompt
        system_content = SYSTEM_PROMPT

    return [{"role": "system", "content": system_content}]
