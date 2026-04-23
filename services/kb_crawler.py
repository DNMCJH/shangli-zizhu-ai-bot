# 知识库自动爬虫服务
"""
定期从上海理工大学学生处官网抓取资助相关通知，
自动提取正文 → 去重 → 入库到 RAG 知识库。

数据源：
  1. 学生处-学生资助（主站）: https://xsc.usst.edu.cn/12853/list.htm
  2. 信息公开网-资助政策:   https://xxgk.usst.edu.cn/xsgljxjwzxjwzxdkhqgjxdsqygl/list.htm

使用方式：
  - 手动运行: python -c "from services.kb_crawler import run_crawler; print(run_crawler())"
  - API 触发: POST /api/kb/crawl
  - 定时任务: 通过 automation / cron 每周调用一次
"""

import os
import re
import json
import hashlib
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

# ==================== 配置 ====================

# 爬虫状态文件路径（记录已抓取的 URL，用于去重）
CRAWLER_STATE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "crawler_state")
CRAWLED_URLS_FILE = os.path.join(CRAWLER_STATE_DIR, "crawled_urls.json")
CRAWL_LOG_FILE = os.path.join(CRAWLER_STATE_DIR, "crawl_log.json")

# 数据源配置
DATA_SOURCES = [
    {
        "name": "学生处-学生资助",
        "list_url": "https://xsc.usst.edu.cn/12853/list.htm",
        "base_url": "https://xsc.usst.edu.cn/",
        "enabled": True,
        "priority": 1,
    },
    {
        "name": "信息公开网-资助政策",
        "list_url": "https://xxgk.usst.edu.cn/xsgljxjwzxjwzxdkhqgjxdsqygl/list.htm",
        "base_url": "https://xxgk.usst.edu.cn/",
        "enabled": True,
        "priority": 2,
    },
]

# 请求头（模拟浏览器）
REQUEST_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Connection": "keep-alive",
}

# 请求超时（秒）
REQUEST_TIMEOUT = 15


# ==================== 状态管理 ====================

class CrawlerState:
    """管理爬虫状态：已抓取的 URL、历史日志等"""

    def __init__(self):
        self.state_dir = CRAWLER_STATE_DIR
        self.urls_file = CRAWLED_URLS_FILE
        self.log_file = CRAWL_LOG_FILE
        os.makedirs(self.state_dir, exist_ok=True)
        self._crawled_urls = set()
        self._load_state()

    def _load_state(self):
        """加载已抓取的 URL 记录"""
        if os.path.exists(self.urls_file):
            try:
                with open(self.urls_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self._crawled_urls = set(data.get("urls", []))
            except Exception as e:
                logger.warning(f"加载爬虫状态失败: {e}")
                self._crawled_urls = set()

    def _save_state(self):
        """保存已抓取的 URL 记录"""
        with open(self.urls_file, "w", encoding="utf-8") as f:
            json.dump({
                "urls": list(self._crawled_urls),
                "last_updated": datetime.now().isoformat(),
            }, f, ensure_ascii=False, indent=2)

    def is_crawled(self, url: str) -> bool:
        """检查该 URL 是否已经抓取过"""
        return url in self._crawled_urls

    def mark_crawled(self, url: str):
        """标记某个 URL 为已抓取"""
        self._crawled_urls.add(url)
        self._save_state()

    def mark_batch_crawled(self, urls: List[str]):
        """批量标记为已抓取"""
        self._crawled_urls.update(urls)
        self._save_state()

    def get_crawled_count(self) -> int:
        return len(self._crawled_urls)

    def append_log(self, entry: Dict):
        """追加一条爬虫日志"""
        logs = []
        if os.path.exists(self.log_file):
            try:
                with open(self.log_file, "r", encoding="utf-8") as f:
                    logs = json.load(f)
            except Exception:
                logs = []
        entry["timestamp"] = datetime.now().isoformat()
        logs.append(entry)
        # 只保留最近 100 条日志
        logs = logs[-100:]
        with open(self.log_file, "w", encoding="utf-8") as f:
            json.dump(logs, f, ensure_ascii=False, indent=2)

    def get_recent_logs(self, limit: int = 10) -> List[Dict]:
        """获取最近的爬虫日志"""
        if not os.path.exists(self.log_file):
            return []
        try:
            with open(self.log_file, "r", encoding="utf-8") as f:
                logs = json.load(f)
            return logs[-limit:]
        except Exception:
            return []


# ==================== 页面解析 ====================

def fetch_page(url: str, timeout: int = REQUEST_TIMEOUT) -> Optional[str]:
    """
    获取页面 HTML 内容
    
    Returns:
        HTML 文本，失败返回 None
    """
    try:
        resp = requests.get(url, headers=REQUEST_HEADERS, timeout=timeout)
        resp.encoding = resp.apparent_encoding or "utf-8"
        if resp.status_code == 200:
            return resp.text
        else:
            logger.warning(f"HTTP {resp.status_code}: {url}")
            return None
    except requests.exceptions.Timeout:
        logger.error(f"请求超时: {url}")
        return None
    except Exception as e:
        logger.error(f"获取页面失败 [{url}]: {e}")
        return None


def parse_list_page(html: str, base_url: str, source_name: str) -> List[Dict]:
    """
    解析列表页，提取所有通知条目
    
    Args:
        html: 列表页 HTML
        base_url: 网站 base URL（用于拼接相对链接）
        source_name: 数据源名称
        
    Returns:
        条目列表: [{"title": "...", "url": "...", "date": "..."}, ...]
    """
    soup = BeautifulSoup(html, "html.parser")
    items = []

    # 上理网站常见的列表项选择器（按优先级尝试）
    selectors = [
        "ul.list li",           # 常见 ul.list > li 结构
        "div.list li",          # div 容器版本
        ".news_list li",        # 新闻列表
        "table tr",             # 表格形式
        "li[class*='list']",    # 含 list 的 li
        ".content li",          # 内容区的 li
    ]

    found_elements = []
    for sel in selectors:
        found_elements = soup.select(sel)
        if found_elements:
            break

    # 如果上面都没找到，尝试找所有包含 <a> 标签的 li
    if not found_elements:
        all_lis = soup.find_all("li")
        found_elements = [li for li in all_lis if li.find("a")]

    for elem in found_elements:
        try:
            link_tag = elem.find("a")
            if not link_tag:
                continue

            title = link_tag.get_text(strip=True)
            href = link_tag.get("href", "")

            if not title or not href:
                continue

            # 过滤掉明显不是通知的链接（导航、JS 等）
            if href.startswith(("javascript:", "#", "mailto:")):
                continue
            # 过滤太短的标题
            if len(title) < 5:
                continue

            # 拼接完整 URL
            full_url = urljoin(base_url, href)

            # 提取日期
            date_text = ""
            # 方式1：从 <span> 或时间标签提取
            date_tag = elem.find("span", class_=re.compile(r"time|date"))
            if date_tag:
                date_text = date_tag.get_text(strip=True)
            
            # 方式2：用正则从文本中提取日期
            if not date_text:
                text = elem.get_text()
                date_match = re.search(r'(\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{4}-\d{1,2}-\d{1,2})', text)
                if date_match:
                    date_text = date_match.group(1)

            items.append({
                "title": title,
                "url": full_url,
                "date": date_text,
                "source": source_name,
            })
        except Exception as e:
            logger.debug(f"解析条目失败: {e}")
            continue

    return items


def parse_article_content(html: str, url: str) -> str:
    """
    解析文章详情页，提取正文内容
    
    尝试多种常见的内容区域选择器
    """
    soup = BeautifulSoup(html, "html.parser")

    # 移除无用标签
    for tag in soup(["script", "style", "nav", "header", "footer", "iframe"]):
        tag.decompose()

    # 按优先级尝试找到正文区域
    content_selectors = [
        {"sel": ".v_news_content", "desc": "上理常用：文章内容区"},
        {"sel": ".article-content", "desc": "通用：文章内容"},
        {"sel": "#vsb_content", "desc": "高校站群系统"},
        {"sel": ".content", "desc": "通用内容区"},
        {"sel": ".main-content", "desc": "主内容"},
        {"sel": ".post-content", "desc": "帖子内容"},
        {"sel": "article", "desc": "HTML5 article 标签"},
        {"sel": ".detail-content", "desc": "详情内容"},
    ]

    content_elem = None
    for selector_info in content_selectors:
        elem = soup.select_one(selector_info["sel"])
        if elem and len(elem.get_text(strip=True)) > 50:
            content_elem = elem
            break

    # 如果上面的都找不到，回退到 body
    if not content_elem:
        body = soup.find("body")
        content_elem = body if body else soup

    # 提取纯文本
    text = content_elem.get_text(separator="\n", strip=True)

    # 清理多余空白
    lines = [line.strip() for line in text.split("\n")]
    lines = [line for line in lines if line]
    
    # 合并成段落，过滤过短行和噪音
    clean_lines = []
    for line in lines:
        # 过滤噪音行（纯数字、单个字符等）
        if len(line) < 3 and not any(c.isalpha() or "\u4e00" <= c <= "\u9fff" for c in line):
            continue
        clean_lines.append(line)

    result = "\n".join(clean_lines)

    # 截断过长内容（超过 5000 字就截断）
    if len(result) > 5000:
        result = result[:5000] + "\n\n...（内容过长，已截断）"

    return result


# ==================== 分页支持 ====================

def get_total_pages(html: str) -> int:
    """检测总页数"""
    soup = BeautifulSoup(html, "html.parser")

    # 方式1：查找分页组件中的最大页码
    page_patterns = [
        r"[共Total]\s*(\d+)\s*[页Pp]",           # "共 X 页"
        r"(?:^|\D)(\d+)\s*/\s*\d+\s*$",           # "X/Y" 格式
    ]
    text = soup.get_text()

    for pattern in page_patterns:
        match = re.search(pattern, text)
        if match:
            try:
                pages = int(match.group(1))
                if 1 <= pages <= 50:  # 合理范围
                    return pages
            except ValueError:
                pass

    # 方式2：查找分页链接中的最大数字
    page_links = soup.find_all("a", href=re.compile(r"list\d*\.htm"))
    max_page = 1
    for a in page_links:
        href = a.get("href", "")
        # 匹配 list1.htm, list2.htm, list12.htm 等
        match = re.search(r"list(\d+)\.htm", href)
        if match:
            try:
                p = int(match.group(1))
                max_page = max(max_page, p)
            except ValueError:
                pass

    # 方式3：查找 .Paging 或类似组件
    paging = soup.find(class_=re.compile(r"Paging|paging|page|fenye", re.I))
    if paging:
        numbers = paging.find_all(text=re.compile(r"^\d+$"))
        for n in numbers:
            try:
                p = int(n.strip())
                max_page = max(max_page, p)
            except ValueError:
                pass

    return max_page


def build_paged_url(list_url: str, page: int) -> str:
    """构建分页 URL（适配上理网站的 list.htm / list1.htm / list2.htm 格式）"""
    if page <= 1:
        return list_url

    # 检测当前 URL 是否已经是分页格式
    base_pattern = re.sub(r"list(\d*)\.htm$", "", list_url)
    if base_pattern != list_url:
        # 已经是 list*.htm 格式
        return f"{base_pattern}list{page}.htm"
    else:
        # 是 list.htm，改为 list{page}.htm
        return re.sub(r"\.htm$", f"list{page}.htm", list_url)


# ==================== 核心爬虫引擎 ====================

class KnowledgeBaseCrawler:
    """
    知识库爬虫引擎
    
    流程：
      1. 遍历数据源 → 抓取列表页（含分页）
      2. 解析出所有通知条目（标题+URL+日期）
      3. 与已抓取记录对比 → 找出新条目
      4. 对新条目抓取详情页 → 提取正文
      5. 正文入库到 RAG 知识库
      6. 记录日志
    """

    def __init__(self):
        self.state = CrawlerState()
        self.results = {
            "total_found": 0,
            "new_articles": 0,
            "skipped_duplicate": 0,
            "failed": [],
            "added_docs": [],
            "sources_summary": {},
        }

    def crawl_one_source(self, source_config: Dict) -> List[Dict]:
        """
        爬取一个数据源的所有页面
        
        Returns:
            新发现的文章列表
        """
        name = source_config["name"]
        list_url = source_config["list_url"]
        base_url = source_config["base_url"]

        logger.info(f"开始爬取: {name} ({list_url})")
        new_articles = []

        # 1. 获取第一页
        html = fetch_page(list_url)
        if not html:
            logger.error(f"无法访问 {name} 首页")
            self.results["failed"].append({"source": name, "error": "无法访问首页"})
            self.results["sources_summary"][name] = {"status": "error", "message": "无法访问首页"}
            return new_articles

        # 2. 解析第一页的条目
        all_items = parse_list_page(html, base_url, name)

        # 3. 检查是否有分页
        total_pages = get_total_pages(html)
        
        # 限制最多爬 4 页（避免一次性请求太多）
        total_pages = min(total_pages, 4)

        if total_pages > 1:
            for page in range(2, total_pages + 1):
                paged_url = build_paged_url(list_url, page)
                page_html = fetch_page(paged_url)
                if page_html:
                    page_items = parse_list_page(page_html, base_url, name)
                    all_items.extend(page_items)
                else:
                    logger.warning(f"第 {page} 页获取失败: {paged_url}")

        logger.info(f"{name}: 共发现 {len(all_items)} 个通知条目 ({total_pages} 页)")
        self.results["total_found"] += len(all_items)

        # 4. 过滤已抓取的条目 → 得到新条目
        fresh_items = []
        for item in all_items:
            url = item["url"]
            if self.state.is_crawled(url):
                self.results["skipped_duplicate"] += 1
            else:
                fresh_items.append(item)

        logger.info(f"{name}: 其中 {len(fresh_items)} 篇是新的")

        # 5. 抓取每篇新文章的详情页
        for item in fresh_items:
            try:
                detail_html = fetch_page(item["url"])
                if not detail_html:
                    self.results["failed"].append({"title": item["title"], "error": "详情页获取失败"})
                    continue

                content = parse_article_content(detail_html, item["url"])
                
                # 内容太短说明可能是无效页面
                if len(content.strip()) < 20:
                    self.results["failed"].append({"title": item["title"], "error": f"正文过短 ({len(content)}字)"})
                    self.state.mark_crawled(item["url"])  # 即使失败也标记避免重复尝试
                    continue

                item["content"] = content
                item["crawled_at"] = datetime.now().isoformat()
                new_articles.append(item)
                
                # 标记为已抓取
                self.state.mark_crawled(item["url"])

                logger.info(f"✅ 新文章: {item['title']} ({len(content)} 字)")

            except Exception as e:
                logger.error(f"抓取文章失败 [{item['title']}]: {e}")
                self.results["failed"].append({"title": item["title"], "error": str(e)})

        self.results["new_articles"] += len(new_articles)
        self.results["sources_summary"][name] = {
            "status": "ok",
            "total_items": len(all_items),
            "new_items": len(new_articles),
            "pages_scanned": total_pages,
        }
        return new_articles

    def run(self, force_all: bool = False) -> Dict:
        """
        执行完整爬虫流程
        
        Args:
            force_all: 是否强制重新抓取所有文章（忽略已抓取记录）
            
        Returns:
            爬虫执行结果报告
        """
        start_time = datetime.now()
        logger.info("=" * 50)
        logger.info("知识库爬虫开始执行")
        logger.info("=" * 50)

        # 如果强制模式，清空已抓取记录
        if force_all:
            from services.knowledge_base import get_knowledge_base
            kb = get_knowledge_base()
            kb.clear_all()
            logger.warning("⚠️ 强制模式：已清空知识库重新抓取")

        all_new_articles = []

        # 遍历所有数据源
        for source in DATA_SOURCES:
            if not source.get("enabled", True):
                logger.info(f"跳过未启用的数据源: {source['name']}")
                continue
            
            try:
                articles = self.crawl_one_source(source)
                all_new_articles.extend(articles)
            except Exception as e:
                logger.error(f"数据源 [{source['name']}] 异常: {e}")
                self.results["failed"].append({"source": source["name"], "error": str(e)})

        # 6. 将新文章入库到知识库
        added_count = 0
        if all_new_articles:
            try:
                from services.knowledge_base import get_knowledge_base
                kb = get_knowledge_base()

                for article in all_new_articles:
                    # 用标题作为文件名
                    safe_title = re.sub(r'[\\/:*?"<>|]', '_', article["title"][:80])
                    filename = f"[{article.get('date', '未知日期')}] {safe_title}.md"

                    # 构建文档元信息
                    doc_source = f"{article['source']} | {article['url']}"

                    result = kb.add_document(
                        content=article["content"],
                        filename=filename,
                        source=doc_source,
                    )

                    self.results["added_docs"].append({
                        "title": article["title"],
                        "doc_id": result.get("doc_id"),
                        "chunks": result.get("chunk_count", 0),
                        "url": article["url"],
                    })
                    added_count += 1

            except Exception as e:
                logger.error(f"入库失败: {e}")
                self.results["failed"].append({"step": "knowledge_base_add", "error": str(e)})

        # 7. 生成报告
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()

        report = {
            "success": True,
            "summary": {
                "start_time": start_time.isoformat(),
                "end_time": end_time.isoformat(),
                "duration_seconds": round(duration, 2),
                "total_found": self.results["total_found"],
                "new_articles": self.results["new_articles"],
                "added_to_kb": added_count,
                "skipped_duplicates": self.results["skipped_duplicate"],
                "failed_count": len(self.results["failed"]),
                "total_crawled_urls": self.state.get_crawled_count(),
            },
            "sources": self.results["sources_summary"],
            "new_documents": self.results["added_docs"],
            "errors": self.results["failed"] if self.results["failed"] else [],
        }

        # 写入日志
        self.state.append_log({
            "type": "crawl_run",
            "new_count": self.results["new_articles"],
            "added_count": added_count,
            "duration": duration,
            "errors": len(self.results["failed"]),
        })

        logger.info(f"爬虫完成! 新增 {self.results['new_articles']} 篇, 入库 {added_count} 篇, 耗时 {duration:.1f}s")

        return report


# 全局爬虫实例
_crawler_instance = None


def get_crawler() -> KnowledgeBaseCrawler:
    global _crawler_instance
    if _crawler_instance is None:
        _crawler_instance = KnowledgeBaseCrawler()
    return _crawler_instance


def run_crawler(force_all: bool = False) -> Dict:
    """便捷函数：执行一次完整的爬虫任务并返回报告"""
    crawler = get_crawler()
    return crawler.run(force_all=force_all)


# ==================== CLI 入口 ====================
if __name__ == "__main__":
    import sys
    
    print("=" * 60)
    print("  上理资助 - 知识库爬虫")
    print("=" * 60)
    
    force = "--force" in sys.argv or "-f" in sys.argv
    
    report = run_crawler(force_all=force)
    
    print(f"\n📊 爬虫报告:")
    print(f"  发现通知: {report['summary']['total_found']} 条")
    print(f"  新增文章: {report['summary']['new_articles']} 篇")
    print(f"  入库成功: {report['summary']['added_to_kb']} 篇")
    print(f"  重复跳过: {report['summary']['skipped_duplicates']} 条")
    print(f"  失败数量: {report['summary']['failed_count']} 条")
    print(f"  耗时:     {report['summary']['duration_seconds']}s")
    
    if report["new_documents"]:
        print(f"\n📝 新增文档:")
        for doc in report["new_documents"]:
            print(f"  ✅ {doc['title']} ({doc['chunks']} chunks)")
    
    if report["errors"]:
        print(f"\n⚠️ 错误:")
        for err in report["errors"]:
            print(f"  ❌ {err}")
