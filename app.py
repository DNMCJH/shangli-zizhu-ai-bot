# 上理资助 - 微信公众号 AI 自动回复系统
# 主入口：Flask 服务
import os
import sys
import logging
from flask import Flask, request, jsonify

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("shangli_zizhu")

app = Flask(__name__)

# 导入模块
import config
from wechat.signature import check_signature
from wechat.message_parser import parse_xml, build_text_reply, get_msg_type, get_text_content, get_user_openid
from services.ai_service import chat, score_reply, build_system_messages
from services.keyword_service import keyword_service
from services.conversation_service import conversation_service
from qq_bot.notifier import qq_notifier


# ==================== 微信回调路由 ====================

@app.route("/wechat", methods=["GET", "POST"])
def wechat_callback():
    """微信公众号消息接收与回复"""
    
    # GET 请求 = 验签（微信服务器配置验证）
    if request.method == "GET":
        signature = request.args.get("signature", "")
        timestamp = request.args.get("timestamp", "")
        nonce = request.args.get("nonce", "")
        echostr = request.args.get("echostr", "")
        
        if check_signature(signature, timestamp, nonce):
            logger.info("微信验签通过")
            return echostr
        else:
            logger.warning("微信验签失败")
            return "", 403
    
    # POST 请求 = 接收用户消息
    try:
        xml_data = request.data
        msg_dict = parse_xml(xml_data)
        
        msg_type = get_msg_type(msg_dict)
        
        # 只处理文本消息
        if msg_type != "text":
            return ""
        
        user_openid = get_user_openid(msg_dict)
        user_message = get_text_content(msg_dict)
        
        if not user_message:
            return ""
        
        logger.info(f"[{user_openid[:6]}...] {user_message}")
        
        # ===== 处理链路 =====
        
        # 1. 关键词匹配（优先）
        keyword_reply = keyword_service.match(user_message)
        
        if keyword_reply:
            # 命中关键词 → 直接返回固定回复
            reply_xml = build_text_reply(user_openid, config.WECHAT_APP_ID, keyword_reply)
            
            # 记录日志 + QQ 异步通知
            conversation_service.add_message(user_openid, "user", user_message)
            conversation_service.add_message(user_openid, "assistant", keyword_reply)
            conversation_service.log_interaction(
                user_openid, user_message, keyword_reply, is_keyword=True
            )
            qq_notifier.notify_interaction(user_message, keyword_reply)
            
            return reply_xml
        
        # 2. AI 对话（DeepSeek）
        conversation_service.add_message(user_openid, "user", user_message)
        
        # 获取历史上下文
        history = conversation_service.get_history(user_openid)
        
        # 构建消息列表
        messages = build_system_messages()
        for item in history:
            messages.append({"role": item["role"], "content": item["content"]})
        
        # 调用 DeepSeek
        ai_reply = chat(messages)
        
        # 保存 AI 回复到历史
        conversation_service.add_message(user_openid, "assistant", ai_reply)
        
        # 构建响应 XML
        reply_xml = build_text_reply(user_openid, config.WECHAT_APP_ID, ai_reply)
        
        # 记录日志 + 评分 + QQ 异步通知
        def _async_log_and_notify():
            try:
                score_data = score_reply(user_message, ai_reply)
                need_intervention = score_data.get("total", 0) < config.SCORE_THRESHOLD
                
                conversation_service.log_interaction(
                    user_openid, user_message, ai_reply,
                    is_keyword=False,
                    score_data=score_data,
                    need_intervention=need_intervention
                )
                
                qq_notifier.notify_interaction(user_message, ai_reply, score_data)
                
                logger.info(f"评分: acc={score_data['accuracy']}, pol={score_data['politeness']}, total={score_data['total']}")
            except Exception as e:
                logger.error(f"异步处理失败: {e}")
        
        import threading
        thread = threading.Thread(target=_async_log_and_notify, daemon=False)
        thread.start()
        
        return reply_xml
        
    except Exception as e:
        logger.error(f"消息处理异常: {e}", exc_info=True)
        # 返回兜底回复
        user_openid = get_user_openid(parse_xml(request.data)) if request.data else "unknown"
        return build_text_reply(user_openid, config.WECHAT_APP_ID, config.FALLBACK_REPLY)


# ==================== 管理面板 API 路由 ====================

@app.route("/")
def index():
    """管理面板首页 - 返回状态信息"""
    stats = conversation_service.get_stats_today()
    return jsonify({
        "status": "ok",
        "service": "上理资助 AI 助手 v1.0",
        "stats": stats
    })


@app.route("/api/stats")
def api_stats():
    """获取统计数据"""
    stats = conversation_service.get_stats_today()
    return jsonify(stats)


@app.route("/api/logs")
def api_logs():
    """获取交互日志"""
    limit = request.args.get("limit", 20, type=int)
    only_low_score = request.args.get("low_score", "false") == "true"
    logs = conversation_service.get_recent_logs(limit=limit, only_low_score=only_low_score)
    return jsonify(logs)


@app.route("/api/keywords", methods=["GET"])
def api_keywords_get():
    """获取关键词规则列表"""
    rules = keyword_service.get_all_rules()
    return jsonify(rules)


@app.route("/api/keywords/reload", methods=["POST"])
def api_keywords_reload():
    """热加载关键词配置"""
    keyword_service.reload()
    return jsonify({"success": True})


@app.route("/api/qq/status")
def api_qq_status():
    """检查 QQ Bot 连接状态"""
    ok, info = qq_notifier.test_connection()
    return jsonify({"connected": ok, "info": info})


@app.route("/api/qq/send_test", methods=["POST"])
def api_qq_send_test():
    """同步发送 QQ 群消息测试接口（用于排查）"""
    try:
        result = qq_notifier.send_group_message(
            "🔧 Railway 排查测试 - 如果你看到这条消息，说明全链路打通了！"
        )
        return jsonify({"success": result})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/health")
def health_check():
    """健康检查端点"""
    return jsonify({"status": "healthy"})


# ==================== 启动服务 ====================

if __name__ == "__main__":
    # Railway 通过 PORT 环境变量指定端口，本地开发用配置文件
    port = int(os.environ.get("PORT", config.FLASK_PORT))
    # Railway 需要 host=0.0.0.0 才能接收外部请求
    host = os.environ.get("HOST", config.FLASK_HOST)
    
    print("=" * 50)
    print("  上理资助 - AI 智能自动回复系统 v1.0")
    print("=" * 50)
    print(f"  服务地址: http://localhost:{port}")
    print(f"  回调路径: /wechat")
    print(f"  管理面板: http://localhost:{port}/")
    print(f"  Token:   {config.WECHAT_TOKEN}")
    if os.environ.get("RAILWAY_ENVIRONMENT"):
        print(f"  环境:    Railway 部署模式")
        print(f"  公网地址: https://{os.environ.get('RAILWAY_PUBLIC_DOMAIN', '待分配')}")
    print("=" * 50)
    
    app.run(host=host, port=port, debug=config.DEBUG)
