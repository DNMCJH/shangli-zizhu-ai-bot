# -*- coding: utf-8 -*-
"""
爬虫测试脚本 - 测试从上理官网抓取资助通知
"""
import os
import sys

# 设置 API Embedding 模式
os.environ["EMBEDDING_METHOD"] = "api"
os.environ["API_EMBEDDING_MODEL"] = "text-embedding-v3"
os.environ["API_EMBEDDING_DIMENSIONS"] = "512"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

print("=" * 60)
print("  上理资助 - 爬虫测试")
print("=" * 60)

# 第一步：测试页面抓取
print("\n[1/3] 测试页面访问...")
from services.kb_crawler import fetch_page, parse_list_page, get_total_pages

url = "https://xsc.usst.edu.cn/12853/list.htm"
html = fetch_page(url)

if html:
    print(f"✅ 页面获取成功 ({len(html)} 字符)")
    
    # 第二步：测试列表解析
    print("\n[2/3] 解析通知列表...")
    items = parse_list_page(html, "https://xsc.usst.edu.cn/", "学生处-学生资助")
    
    if items:
        print(f"✅ 解析到 {len(items)} 个通知条目:")
        for i, item in enumerate(items[:10]):
            print(f"  {i+1}. [{item.get('date', '?')}] {item['title'][:50]}")
        
        # 第三步：测试分页
        total_pages = get_total_pages(html)
        print(f"\n  总页数: {total_pages}")
    else:
        print("⚠️ 未解析到条目（可能需要调整选择器）")
else:
    print("❌ 无法访问上理网站！检查网络连接")

# 第四步：测试文章详情页解析
print("\n[3/3] 测试详情页解析...")
if items and items[0].get("url"):
    detail_url = items[0]["url"]
    detail_html = fetch_page(detail_url)
    if detail_html:
        from services.kb_crawler import parse_article_content
        content = parse_article_content(detail_html, detail_url)
        print(f"✅ 详情页解析成功: {items[0]['title']}")
        print(f"   正文长度: {len(content)} 字符")
        print(f"   前200字预览:\n{content[:200]}...")
    else:
        print("❌ 详情页获取失败")

print("\n" + "=" * 60)
print("[完成] 列表页测试通过，接下来运行完整爬虫...")
print("=" * 60)

# 第五步：运行完整爬虫（同步模式）
print("\n[4/4] 运行完整爬虫流程（抓取→去重→入库）...\n")

from services.kb_crawler import run_crawler

report = run_crawler()

print(f"\n{'='*60}")
print(f"📊 爬虫报告:")
print(f"  发现通知: {report['summary']['total_found']} 条")
print(f"  新增文章: {report['summary']['new_articles']} 篇")
print(f"  入库成功: {report['summary']['added_to_kb']} 篇")
print(f"  重复跳过: {report['summary']['skipped_duplicates']} 条")
print(f"  失败数量: {report['summary']['failed_count']} 条")
print(f"  耗时:     {report['summary']['duration_seconds']}s")

if report["new_documents"]:
    print(f"\n📝 新增文档:")
    for doc in report["new_documents"]:
        print(f"  ✅ {doc['title'][:50]}... ({doc['chunks']} chunks)")

if report["errors"]:
    print(f"\n⚠️ 错误:")
    for err in report["errors"]:
        print(f"  ❌ {err}")

print(f"\n{'='*60}")
