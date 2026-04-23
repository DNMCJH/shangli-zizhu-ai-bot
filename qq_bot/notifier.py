# QQ 群通知模块（OneBot 协议）
import requests
import threading
import logging
from config import QQ_BOT_ENABLED, QQ_BOT_HTTP_URL, QQ_GROUP_ID, SCORE_THRESHOLD

logger = logging.getLogger(__name__)


class QQNotifier:
    """QQ 机器人通知器"""
    
    def __init__(self):
        self.enabled = QQ_BOT_ENABLED and bool(QQ_GROUP_ID)
        if not self.enabled:
            logger.warning("QQ 机器人未启用或未配置群号")
    
    def send_group_message(self, message):
        """
        发送群消息
        
        Args:
            message: 消息文本
            
        Returns:
            bool: 是否发送成功
        """
        if not self.enabled:
            logger.info("QQ 机器人未启用，跳过发送")
            return False
        
        try:
            url = f"{QQ_BOT_HTTP_URL}/send_group_msg"
            payload = {
                "group_id": int(QQ_GROUP_ID),
                "message": message
            }
            
            resp = requests.post(url, json=payload, timeout=15)
            result = resp.json()
            
            if result.get("retcode") == 0:
                logger.info(f"QQ 消息发送成功: group={QQ_GROUP_ID}")
                return True
            else:
                logger.error(f"QQ 消息发送失败: {result}")
                return False
                
        except Exception as e:
            logger.error(f"QQ 通知异常: {e}")
            return False
    
    def notify_interaction(self, user_message, ai_reply, score_data=None):
        """
        异步通知：用户交互 + 评分结果
        
        Args:
            user_message: 用户消息
            ai_reply: AI 回复
            score_data: 评分数据字典 (optional)
        """
        def _async_send():
            # 截断过长内容
            msg_preview = user_message[:100] + ("..." if len(user_message) > 100 else "")
            reply_preview = ai_reply[:200] + ("..." if len(ai_reply) > 200 else "")
            
            # 构建通知消息
            parts = [
                "📩 【上理资助 - 新消息通知】",
                "",
                f"👤 用户提问：{msg_preview}",
                f"",
                f"🤖 AI 回复：{reply_preview}",
            ]
            
            # 附加评分信息
            if score_data:
                acc = score_data.get("accuracy", "-")
                pol = score_data.get("politeness", "-")
                total = score_data.get("total", "-")
                reason = score_data.get("reason", "")
                
                parts.extend([
                    "",
                    f"⭐ 质量评分：",
                    f"   准确性：{acc}/10 | 礼貌度：{pol}/10 | 综合：{total}/10",
                    f"   📝 {reason[:80]}{'...' if len(reason) > 80 else ''}",
                ])
                
                # 低分预警
                if total != "-" and total < SCORE_THRESHOLD:
                    parts.extend([
                        "",
                        "⚠️ ⚠️ ⚠️ 建议人工介入！评分低于预警阈值！"
                    ])
            else:
                parts.append("")
                parts.append("📊 本次为关键词固定回复，未进行 AI 评分")
            
            message = "\n".join(parts)
            self.send_group_message(message)
        
        # 后台线程异步执行，不阻塞主流程
        # 注意：daemon=False 确保 Railway 不会在线程完成前杀掉它
        thread = threading.Thread(target=_async_send, daemon=False)
        thread.start()
        # 给线程一点启动时间（不等待完成，只确保启动）
        import time
        time.sleep(0.1)
    
    def test_connection(self):
        """测试 QQ Bot 连接状态"""
        try:
            url = f"{QQ_BOT_HTTP_URL}/get_login_info"
            resp = requests.post(url, json={}, timeout=5)
            result = resp.json()
            return result.get("retcode") == 0, result
        except Exception as e:
            return False, str(e)


# 全局单例实例
qq_notifier = QQNotifier()
