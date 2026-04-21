# 多轮会话管理服务（SQLite）
import sqlite3
import json
import os
from datetime import datetime
from config import DATABASE_PATH, MAX_CONVERSATION_ROUNDS


class ConversationService:
    """基于 SQLite 的多轮对话管理"""
    
    def __init__(self, db_path=None):
        self.db_path = db_path or DATABASE_PATH
        os.makedirs(os.path.dirname(self.db_path) or ".", exist_ok=True)
        self._init_db()
    
    def _get_conn(self):
        """获取数据库连接"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        # 使用 WAL 模式避免并发锁问题
        conn.execute("PRAGMA journal_mode=WAL")
        return conn
    
    def _init_db(self):
        """初始化数据库表结构"""
        conn = self._get_conn()
        try:
            # 会话表 - 存储每个用户的对话历史
            conn.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_openid TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            # 按用户+时间创建索引加速查询
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_conv_user 
                ON conversations(user_openid, created_at DESC)
            """)
            
            # 交互日志表 - 记录每次完整交互
            conn.execute("""
                CREATE TABLE IF NOT EXISTS message_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_openid TEXT NOT NULL,
                    user_message TEXT NOT NULL,
                    ai_reply TEXT NOT NULL,
                    is_keyword_reply INTEGER DEFAULT 0,
                    score_accuracy INTEGER DEFAULT 0,
                    score_politeness INTEGER DEFAULT 0,
                    score_total INTEGER DEFAULT 0,
                    score_reason TEXT DEFAULT '',
                    need_intervention INTEGER DEFAULT 0,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            conn.commit()
        finally:
            conn.close()
    
    def add_message(self, user_openid, role, content):
        """
        添加一条消息到对话历史
        
        Args:
            user_openid: 用户 OpenID
            role: "user" 或 "assistant"
            content: 消息内容
        """
        conn = self._get_conn()
        try:
            conn.execute(
                "INSERT INTO conversations (user_openid, role, content) VALUES (?, ?, ?)",
                (user_openid, role, content)
            )
            
            # 清理超出限制的旧消息（保留最近 N 轮 = 2*N 条）
            conn.execute(
                f"""
                DELETE FROM conversations WHERE rowid IN (
                    SELECT rowid FROM conversations 
                    WHERE user_openid = ?
                    ORDER BY created_at DESC LIMIT -1 OFFSET ?
                )
                """,
                (user_openid, MAX_CONVERSATION_ROUNDS * 2)
            )
            conn.commit()
        finally:
            conn.close()
    
    def get_history(self, user_openid, limit=None):
        """
        获取用户的最近对话历史
        
        Returns:
            list: [{"role": "user/assistant", "content": "..."}] 格式的消息列表
        """
        conn = self._get_conn()
        try:
            if limit is None:
                limit = MAX_CONVERSATION_ROUNDS * 2
            
            rows = conn.execute(
                "SELECT role, content FROM conversations WHERE user_openid = ? ORDER BY created_at ASC LIMIT ?",
                (user_openid, limit)
            ).fetchall()
            
            return [{"role": row["role"], "content": row["content"]} for row in rows]
        finally:
            conn.close()
    
    def log_interaction(self, user_openid, user_message, ai_reply, 
                        is_keyword=False, score_data=None, need_intervention=False):
        """
        记录一次完整的交互日志
        
        Args:
            score_data: dict with accuracy, politeness, total, reason (optional)
        """
        conn = self._get_conn()
        try:
            acc = score_data.get("accuracy", 0) if score_data else 0
            pol = score_data.get("politeness", 0) if score_data else 0
            tot = score_data.get("total", 0) if score_data else 0
            reason = score_data.get("reason", "") if score_data else ""
            
            conn.execute(
                """INSERT INTO message_logs 
                   (user_openid, user_message, ai_reply, is_keyword_reply,
                    score_accuracy, score_politeness, score_total, 
                    score_reason, need_intervention)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (user_openid, user_message, ai_reply, int(is_keyword),
                 acc, pol, tot, reason, int(need_intervention))
            )
            conn.commit()
            
            # 返回日志 ID
            cursor = conn.execute("SELECT last_insert_rowid()")
            return cursor.fetchone()[0]
        finally:
            conn.close()
    
    def get_recent_logs(self, limit=20, only_low_score=False):
        """获取最近的交互日志"""
        conn = self._get_conn()
        try:
            query = """
                SELECT * FROM message_logs ORDER BY created_at DESC LIMIT ?
            """
            params = [limit]
            
            if only_low_score:
                query = """
                    SELECT * FROM message_logs 
                    WHERE score_total > 0 AND score_total < 5
                    ORDER BY created_at DESC LIMIT ?
                """
            
            rows = conn.execute(query, params).fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()
    
    def get_stats_today(self):
        """获取今日统计"""
        conn = self._get_conn()
        try:
            today = datetime.now().strftime("%Y-%m-%d")
            
            # 总消息数
            total = conn.execute(
                "SELECT COUNT(*) as cnt FROM message_logs WHERE date(created_at) = ?",
                (today,)
            ).fetchone()["cnt"]
            
            # AI 回复数（排除关键词回复）
            ai_count = conn.execute(
                "SELECT COUNT(*) as cnt FROM message_logs WHERE date(created_at) = ? AND is_keyword_reply = 0",
                (today,)
            ).fetchone()["cnt"]
            
            # 平均评分
            avg_score = conn.execute(
                "SELECT AVG(score_total) as avg FROM message_logs WHERE date(created_at) = ? AND score_total > 0",
                (today,)
            ).fetchone()["avg"] or 0
            
            # 低分预警数
            low_score = conn.execute(
                "SELECT COUNT(*) as cnt FROM message_logs WHERE date(created_at) = ? AND need_intervention = 1",
                (today,)
            ).fetchone()["cnt"]
            
            return {
                "total_messages": total,
                "ai_replies": ai_count,
                "avg_score": round(float(avg_score), 1),
                "low_score_warnings": low_score
            }
        finally:
            conn.close()


# 全局单例实例
conversation_service = ConversationService()
