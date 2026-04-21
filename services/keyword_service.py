# 关键词匹配服务
import json
import os


# 默认关键词规则（针对上理资助场景）
DEFAULT_KEYWORDS = [
    {
        "keywords": ["资助", "助学金", "补助"],
        "reply": "关于资助政策，上海理工大学提供多种形式的资助：\n1. 国家助学金（一等4400元/年，二等3300元/年，三等2200元/年）\n2. 临时困难补助\n3. 勤工助学岗位\n\n具体申请条件请关注学校通知或咨询辅导员。请问您想了解哪方面的详情？",
        "mode": "fuzzy",
        "enabled": True
    },
    {
        "keywords": ["奖学金", "国家奖学金", "励志"],
        "reply": "我校主要奖学金类型：\n🏆 国家奖学金：8000元/年（成绩优异）\n🏆 国家励志奖学金：5000元/年（家庭困难+成绩优秀）\n🏆 校内奖学金：1000-5000元不等\n\n一般在每年9-10月评定，需要提交申请书和相关证明材料。",
        "mode": "fuzzy",
        "enabled": True
    },
    {
        "keywords": ["贷款", "助学贷款", "生源地"],
        "reply": "助学贷款相关信息：\n📌 生源地信用助学贷款：在户籍所在地申请，每年最高12000元\n📌 校园地国家助学贷款：在校期间申请，毕业后2年内开始还本\n\n还款可享受国家贴息政策。详细流程请咨询当地教育局或学校学生处。",
        "mode": "fuzzy",
        "enabled": True
    },
    {
        "keywords": ["勤工助学", "兼职", "打工", "勤工"],
        "reply": "关于勤工助学：\n💼 学校提供多个校内勤工助学岗位（图书馆、食堂、办公室助理等）\n💰 工资标准：约18-25元/小时\n⏰ 每周工作时间不超过8小时\n\n关注【上理资助】公众号获取最新岗位招聘信息~",
        "mode": "fuzzy",
        "enabled": True
    },
    {
        "keywords": ["绿色通道", "新生", "入学"],
        "reply": "绿色通道政策：\n✅ 家庭经济困难的新生可先办理入学手续，再补缴学费\n✅ 需要在报到当天到绿色通道窗口填写申请表\n✅ 需要携带《家庭经济困难学生认定申请表》或相关证明\n\n如有疑问，欢迎拨打学校资助管理中心电话咨询。",
        "mode": "fuzzy",
        "enabled": True
    },
    {
        "keywords": ["你好", "您好", "hello", "hi", "在吗"],
        "reply": "您好！我是上理资助智能助手 🎓\n可以帮您解答以下问题：\n• 奖助学金申请\n• 助学贷款流程\n• 勤工助学岗位\n• 资助政策咨询\n\n请问有什么可以帮助您的？",
        "mode": "exact",
        "enabled": True
    },
    {
        "keywords": ["谢谢", "感谢", "好的", "收到"],
        "reply": "不客气！如果还有其他问题，随时问我哦 😊",
        "mode": "fuzzy",
        "enabled": True
    },
]


class KeywordService:
    """关键词匹配引擎"""
    
    def __init__(self, config_path="./data/keywords.json"):
        self.config_path = config_path
        self.rules = []
        self._load_rules()
    
    def _load_rules(self):
        """加载关键词配置"""
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    self.rules = json.load(f)
            except Exception as e:
                logger = __import__("logging").getLogger(__name__)
                logger.error(f"关键词配置加载失败: {e}")
                self.rules = DEFAULT_KEYWORDS
        else:
            # 使用默认规则并保存
            self.rules = DEFAULT_KEYWORDS
            self._save_default()
    
    def _save_default(self):
        """保存默认配置"""
        os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(self.rules, f, ensure_ascii=False, indent=2)
    
    def match(self, user_message):
        """
        匹配用户消息与关键词
        
        Args:
            user_message: 用户消息文本
            
        Returns:
            str or None: 命中的回复内容，未命中返回 None
        """
        msg_lower = user_message.lower().strip()
        
        for rule in self.rules:
            if not rule.get("enabled", True):
                continue
            
            keywords = rule.get("keywords", [])
            mode = rule.get("mode", "fuzzy")
            
            if mode == "exact":
                # 精确匹配
                for kw in keywords:
                    if msg_lower == kw.lower():
                        return rule["reply"]
            else:
                # 模糊匹配（包含即命中）
                for kw in keywords:
                    if kw.lower() in msg_lower:
                        return rule["reply"]
        
        return None
    
    def reload(self):
        """热加载配置文件"""
        self._load_rules()
    
    def get_all_rules(self):
        """获取所有规则（用于管理面板展示）"""
        return self.rules
    
    def update_rule(self, index, new_rule):
        """更新指定规则"""
        if 0 <= index < len(self.rules):
            self.rules[index] = new_rule
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(self.rules, f, ensure_ascii=False, indent=2)
            return True
        return False
    
    def add_rule(self, new_rule):
        """添加新规则"""
        self.rules.append(new_rule)
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(self.rules, f, ensure_ascii=False, indent=2)
    
    def delete_rule(self, index):
        """删除指定规则"""
        if 0 <= index < len(self.rules):
            del self.rules[index]
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(self.rules, f, ensure_ascii=False, indent=2)
            return True
        return False


# 全局单例实例
keyword_service = KeywordService()
