import json
import os
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

GAPS_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "kb_gaps.json")


def _load():
    if not os.path.exists(GAPS_FILE):
        return []
    with open(GAPS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _save(data):
    os.makedirs(os.path.dirname(GAPS_FILE), exist_ok=True)
    with open(GAPS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def record_gap(query, category, ai_reply="", score_total=0):
    gaps = _load()
    for g in gaps:
        if g["query"] == query:
            return
    gaps.append({
        "id": len(gaps) + 1,
        "query": query,
        "category": category,
        "ai_reply_preview": ai_reply[:100],
        "score": score_total,
        "resolved": False,
        "created_at": datetime.now().isoformat(),
    })
    _save(gaps)
    logger.info(f"知识库盲区记录: {query[:30]}")


def get_gaps(include_resolved=False):
    gaps = _load()
    if not include_resolved:
        gaps = [g for g in gaps if not g.get("resolved")]
    return gaps


def resolve_gap(gap_id):
    gaps = _load()
    for g in gaps:
        if g["id"] == gap_id:
            g["resolved"] = True
            g["resolved_at"] = datetime.now().isoformat()
            _save(gaps)
            return True
    return False
