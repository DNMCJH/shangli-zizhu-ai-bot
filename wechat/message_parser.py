# XML 消息解析与构建
import xml.etree.ElementTree as ET
import time
import logging
from config import WECHAT_ORIGINAL_ID

logger = logging.getLogger(__name__)


def parse_xml(xml_str):
    """
    解析微信推送的 XML 消息

    Returns:
        dict: 包含消息字段的字典
    """
    try:
        root = ET.fromstring(xml_str)
    except ET.ParseError as e:
        logger.error(f"XML 解析失败: {e}")
        return {}
    msg = {}
    for child in root:
        msg[child.tag] = child.text
    return msg


def build_text_reply(to_user, from_user, content):
    """
    构建文本回复的 XML
    
    Args:
        to_user: 接收方 OpenID（用户）
        from_user: 发送方 OpenID（公众号）
        content: 回复内容
        
    Returns:
        str: XML 格式的回复
    """
    # 转义特殊字符
    content = content.replace("&", "&amp;").replace("<", "&lt;")
    content = content.replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;")
    
    timestamp = int(time.time())
    
    xml = f"""<xml>
<ToUserName><![CDATA[{to_user}]]></ToUserName>
<FromUserName><![CDATA[{WECHAT_ORIGINAL_ID}]]></FromUserName>
<CreateTime>{timestamp}</CreateTime>
<MsgType><![CDATA[text]]></MsgType>
<Content><![CDATA[{content}]]></Content>
</xml>"""
    return xml


def get_msg_type(msg_dict):
    """获取消息类型"""
    return msg_dict.get("MsgType", "text")


def get_text_content(msg_dict):
    """获取文本消息内容"""
    return msg_dict.get("Content", "")


def get_user_openid(msg_dict):
    """获取用户 OpenID"""
    return msg_dict.get("FromUserName", "")
