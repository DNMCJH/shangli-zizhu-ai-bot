import json
import logging
from services.ai_service import chat

logger = logging.getLogger(__name__)

CLASSIFY_PROMPT = """你是一个问题分类助手。请将用户问题分类到以下类别之一：
- 资助咨询：奖学金、助学金、贷款、勤工助学、绿色通道、学费减免等
- 生活咨询：非资助但校园相关的问题
- 投诉类：用户明确表达不满、要求投诉、质疑公平性
- 敏感类：涉及个人隐私、安全事件、舆情、政治敏感

重要规则：
- 普通的资助信息咨询都属于"资助咨询"，needs_human 为 false
- 只有投诉、敏感内容才设 needs_human 为 true

请以JSON格式回答：
{{"category": "分类名称", "needs_human": true/false}}"""

HUMAN_CATEGORIES = {"投诉类", "敏感类"}


def classify(query):
    prompt = f"请对以下用户问题进行分类：\n\n{query}"
    messages = [
        {"role": "system", "content": CLASSIFY_PROMPT},
        {"role": "user", "content": prompt},
    ]
    try:
        result_str = chat(messages)
        if "```json" in result_str:
            result_str = result_str.split("```json")[1].split("```")[0].strip()
        elif "```" in result_str:
            result_str = result_str.split("```")[1].split("```")[0].strip()
        result = json.loads(result_str)
        category = result.get("category", "资助咨询")
        needs_human = category in HUMAN_CATEGORIES
        return {"category": category, "needs_human": needs_human}
    except Exception as e:
        logger.warning(f"分类失败，默认为资助咨询: {e}")
        return {"category": "资助咨询", "needs_human": False}
