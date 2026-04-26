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
from services.classifier import classify
from services.keyword_service import keyword_service
from services.conversation_service import conversation_service
from services.topic_collector import record_gap, get_gaps, resolve_gap
from qq_bot.notifier import qq_notifier

HUMAN_REPLY = "您的问题已记录，将由人工客服为您处理。请耐心等待，或拨打资助管理中心电话咨询。"
CONFIRM_SUFFIX = "\n\n💡 如需进一步帮助，请联系学校资助管理中心。"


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
            reply_xml = build_text_reply(user_openid, None, keyword_reply)
            
            # 记录日志 + QQ 异步通知
            conversation_service.add_message(user_openid, "user", user_message)
            conversation_service.add_message(user_openid, "assistant", keyword_reply)
            conversation_service.log_interaction(
                user_openid, user_message, keyword_reply, is_keyword=True
            )
            qq_notifier.notify_interaction(user_message, keyword_reply)
            
            return reply_xml
        
        # 2. 分类器 — 识别投诉/敏感内容
        classification = classify(user_message)
        category = classification["category"]
        logger.info(f"分类: {category}")

        if classification["needs_human"]:
            reply_xml = build_text_reply(user_openid, None, HUMAN_REPLY)
            conversation_service.add_message(user_openid, "user", user_message)
            conversation_service.log_interaction(
                user_openid, user_message, HUMAN_REPLY, is_keyword=False,
                score_data={"accuracy": 0, "politeness": 0, "total": 0, "reason": f"转人工: {category}"},
                need_intervention=True
            )
            qq_notifier.notify_interaction(user_message, HUMAN_REPLY, {"accuracy": 0, "politeness": 0, "total": 0, "reason": f"⚠️ 分类为{category}，已转人工"})
            return reply_xml

        # 3. AI 对话（DeepSeek）
        conversation_service.add_message(user_openid, "user", user_message)
        history = conversation_service.get_history(user_openid)
        messages = build_system_messages(user_query=user_message)
        for item in history:
            messages.append({"role": item["role"], "content": item["content"]})

        ai_reply = chat(messages)
        conversation_service.add_message(user_openid, "assistant", ai_reply)

        # 4. 同步评分 + 决策
        score_data = score_reply(user_message, ai_reply)
        action = score_data.get("action", "auto")
        need_intervention = action in ("confirm", "human")

        if action == "human":
            final_reply = HUMAN_REPLY
        elif action == "confirm":
            final_reply = ai_reply + CONFIRM_SUFFIX
        else:
            final_reply = ai_reply

        reply_xml = build_text_reply(user_openid, None, final_reply)

        # 记录知识库盲区（资助咨询类 + 走了 AI 回答 = 知识库没覆盖到）
        if category == "资助咨询":
            record_gap(user_message, category, ai_reply, score_data.get("total", 0))

        # 异步记录日志 + QQ 通知（评分已完成，只做 IO）
        def _async_log_and_notify():
            try:
                conversation_service.log_interaction(
                    user_openid, user_message, final_reply,
                    is_keyword=False, score_data=score_data,
                    need_intervention=need_intervention
                )
                qq_notifier.notify_interaction(user_message, final_reply, score_data)
                logger.info(f"评分: acc={score_data.get('accuracy')}, comp={score_data.get('completeness')}, risk={score_data.get('risk')}, total={score_data['total']}, action={action}")
            except Exception as e:
                logger.error(f"异步处理失败: {e}")

        import threading
        threading.Thread(target=_async_log_and_notify, daemon=False).start()
        
        return reply_xml
        
    except Exception as e:
        logger.error(f"消息处理异常: {e}", exc_info=True)
        try:
            user_openid = get_user_openid(parse_xml(request.data)) if request.data else "unknown"
        except Exception:
            user_openid = "unknown"
        return build_text_reply(user_openid, None, config.FALLBACK_REPLY)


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


# ==================== 知识库管理 API ====================

@app.route("/api/kb/stats", methods=["GET"])
def api_kb_stats():
    """获取知识库统计信息"""
    from services.knowledge_base import get_knowledge_base
    kb = get_knowledge_base()
    return jsonify(kb.get_stats())


@app.route("/api/kb/documents", methods=["GET"])
def api_kb_list():
    """列出所有已添加的知识库文档"""
    from services.knowledge_base import get_knowledge_base
    kb = get_knowledge_base()
    return jsonify(kb.list_documents())


@app.route("/api/kb/add_text", methods=["POST"])
def api_kb_add_text():
    """通过文本内容添加文档到知识库"""
    data = request.get_json(silent=True) or {}
    content = data.get("content", "")
    filename = data.get("filename", "未命名文档.txt")
    source = data.get("source", "")

    if not content.strip():
        return jsonify({"success": False, "error": "内容不能为空"}), 400

    try:
        from services.knowledge_base import get_knowledge_base
        kb = get_knowledge_base()
        result = kb.add_document(content, filename, source)
        return jsonify({"success": True, **result})
    except Exception as e:
        logger.error(f"添加知识库文档失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/kb/delete/<doc_id>", methods=["DELETE"])
def api_kb_delete(doc_id):
    """从知识库删除文档"""
    try:
        from services.knowledge_base import get_knowledge_base
        kb = get_knowledge_base()
        kb.remove_document(doc_id)
        return jsonify({"success": True, "message": f"文档 {doc_id} 已删除"})
    except Exception as e:
        logger.error(f"删除知识库文档失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/kb/search", methods=["GET"])
def api_kb_search():
    """测试知识库检索（调试用）"""
    query = request.args.get("q", "")
    top_k = request.args.get("top_k", 3, type=int)

    if not query:
        return jsonify({"success": False, "error": "缺少查询参数 q"}), 400

    try:
        from services.knowledge_base import get_knowledge_base
        kb = get_knowledge_base()
        results = kb.search(query, top_k=top_k)
        return jsonify({"success": True, "query": query, "results": results})
    except Exception as e:
        logger.error(f"知识库检索失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/kb/init_sample", methods=["POST"])
def api_kb_init_sample():
    """初始化示例知识库（加载 data/knowledge/ 目录下的样例文件）"""
    try:
        from services.knowledge_base import get_knowledge_base
        kb = get_knowledge_base()
        knowledge_dir = kb.knowledge_dir

        if not os.path.exists(knowledge_dir):
            return jsonify({"success": False, "error": "知识库目录不存在"})

        added = []
        for filename in os.listdir(knowledge_dir):
            filepath = os.path.join(knowledge_dir, filename)
            if os.path.isfile(filepath) and not filename.startswith("."):
                try:
                    result = kb.add_document_from_file(filepath)
                    added.append(result)
                except Exception as e:
                    logger.warning(f"跳过文件 {filename}: {e}")

        return jsonify({
            "success": True,
            "message": f"已加载 {len(added)} 个文档",
            "documents": added,
        })
    except Exception as e:
        logger.error(f"初始化知识库失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


# ==================== 知识库盲区 API ====================

@app.route("/api/kb/gaps", methods=["GET"])
def api_kb_gaps():
    """查看知识库盲区（AI 裸答的资助咨询问题）"""
    include_resolved = request.args.get("all", "false") == "true"
    gaps = get_gaps(include_resolved=include_resolved)
    return jsonify({"success": True, "count": len(gaps), "gaps": gaps})


@app.route("/api/kb/gaps/<int:gap_id>/resolve", methods=["POST"])
def api_kb_gap_resolve(gap_id):
    """标记盲区问题为已处理"""
    ok = resolve_gap(gap_id)
    if ok:
        return jsonify({"success": True, "message": f"盲区 #{gap_id} 已标记为已处理"})
    return jsonify({"success": False, "error": "未找到该记录"}), 404


# ==================== 爬虫管理 API ====================

@app.route("/api/kb/crawl", methods=["POST"])
def api_kb_crawl():
    """手动触发一次爬虫任务（抓取上理官网资助通知并入库）"""
    data = request.get_json(silent=True) or {}
    force_all = data.get("force", False)

    try:
        from services.kb_crawler import run_crawler
        # 在后台线程中运行（爬虫可能耗时较长）
        import threading
        
        def _crawl_task():
            try:
                report = run_crawler(force_all=force_all)
                # 如果有新内容，发 QQ 通知
                if report["summary"]["added_to_kb"] > 0:
                    try:
                        msg = f"🕷️ 知识库自动更新完成！\n"
                        msg += f"📊 发现 {report['summary']['total_found']} 条通知\n"
                        msg += f"✅ 新增入库 {report['summary']['added_to_kb']} 篇文档\n"
                        for doc in report["new_documents"][:5]:
                            msg += f"  • {doc['title']}\n"
                        if report['summary']['added_to_kb'] > 5:
                            msg += f"  ... 等 {report['summary']['added_to_kb']} 篇\n"
                        qq_notifier.send_group_message(msg)
                    except Exception:
                        pass
            except Exception as e:
                logger.error(f"爬虫任务异常: {e}")

        thread = threading.Thread(target=_crawl_task, daemon=True)
        thread.start()

        return jsonify({
            "success": True,
            "message": "爬虫任务已启动（后台运行）",
            "force_mode": force_all,
        })
    except Exception as e:
        logger.error(f"触发爬虫失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/kb/crawl/sync", methods=["POST"])
def api_kb_crawl_sync():
    """同步执行爬虫任务（等待完成后返回结果，用于调试）"""
    data = request.get_json(silent=True) or {}
    force_all = data.get("force", False)

    try:
        from services.kb_crawler import run_crawler
        report = run_crawler(force_all=force_all)
        return jsonify({"success": True, **report})
    except Exception as e:
        logger.error(f"同步爬虫失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/kb/crawl/status", methods=["GET"])
def api_crawl_status():
    """获取爬虫状态和历史日志"""
    try:
        from services.kb_crawler import get_crawler
        crawler = get_crawler()
        state = crawler.state

        recent_logs = state.get_recent_logs(10)

        return jsonify({
            "success": True,
            "crawled_urls_count": state.get_crawled_count(),
            "recent_logs": recent_logs,
        })
    except Exception as e:
        logger.error(f"获取爬虫状态失败: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/kb/crawl/sources", methods=["GET"])
def api_crawl_sources():
    """获取已配置的数据源列表"""
    from services.kb_crawler import DATA_SOURCES
    sources = []
    for s in DATA_SOURCES:
        sources.append({
            "name": s["name"],
            "url": s["list_url"],
            "enabled": s.get("enabled", True),
        })
    return jsonify({"success": True, "sources": sources})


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
