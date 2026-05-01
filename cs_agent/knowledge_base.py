"""知识库管理 - 含简易 TF-IDF 检索"""
import json
import re
import math
from database import (
    get_knowledge_entries, get_knowledge_entry, insert_knowledge_entry,
    update_knowledge_entry, count_knowledge_entries
)

# ── 简易分词 ──
def _tokenize(text: str) -> list[str]:
    """中文简易分词：提取2-4字词组 + 英文单词"""
    tokens = []
    # 英文单词
    eng_words = re.findall(r'[a-zA-Z]+', text)
    tokens.extend(w.lower() for w in eng_words)
    # 中文2-4字词组
    chinese = re.sub(r'[^一-鿿]', '', text)
    for n in [2, 3, 4]:
        for i in range(len(chinese) - n + 1):
            tokens.append(chinese[i:i+n])
    return tokens


def _compute_tf_idf(query: str, documents: list[dict]) -> list[tuple[int, float]]:
    """简易 TF-IDF 检索，返回 [(doc_index, score), ...]"""
    query_tokens = _tokenize(query)
    if not query_tokens or not documents:
        return []

    # 构建文档词频
    doc_tokens_list = []
    all_tokens = set()
    for doc in documents:
        text = doc['title'] + ' ' + doc['content']
        tokens = _tokenize(text)
        doc_tokens_list.append(tokens)
        all_tokens.update(tokens)

    N = len(documents)
    if N == 0:
        return []

    # 计算 IDF
    idf = {}
    for token in all_tokens:
        df = sum(1 for tokens in doc_tokens_list if token in tokens)
        idf[token] = math.log((N + 1) / (df + 1)) + 1

    # 计算每个文档的 TF-IDF 得分
    scores = []
    for idx, doc_tokens in enumerate(doc_tokens_list):
        score = 0
        term_count = {}
        for t in doc_tokens:
            term_count[t] = term_count.get(t, 0) + 1
        for token in query_tokens:
            if token in term_count:
                tf = term_count[token] / len(doc_tokens)
                score += tf * idf.get(token, 0)
        if score > 0:
            scores.append((idx, score))
    scores.sort(key=lambda x: -x[1])
    return scores


def search_knowledge(query: str, top_k: int = 3) -> list[dict]:
    """搜索知识库，返回最匹配的条目列表"""
    entries = get_knowledge_entries(active=True)
    if not entries:
        return []
    scored = _compute_tf_idf(query, entries)
    results = []
    for idx, score in scored[:top_k]:
        entry = entries[idx]
        entry['similarity'] = round(score, 4)
        results.append(entry)
    return results


def add_knowledge_entry(title: str, content: str, category: str = "FAQ",
                         tags: list[str] | None = None, source_conv_id: int | None = None) -> int:
    """添加知识库条目"""
    from datetime import datetime
    now = datetime.now().isoformat()
    entry_id = insert_knowledge_entry({
        'title': title,
        'content': content,
        'category': category,
        'tags': json.dumps(tags or [], ensure_ascii=False),
        'source_conversation_id': source_conv_id,
        'created_at': now,
        'updated_at': now,
    })
    return entry_id


def get_all_entries() -> list[dict]:
    return get_knowledge_entries(active=True)


def get_entry(entry_id: int) -> dict | None:
    return get_knowledge_entry(entry_id)


def deactivate_entry(entry_id: int):
    update_knowledge_entry(entry_id, {'active': False, 'updated_at': __import__('datetime').datetime.now().isoformat()})
