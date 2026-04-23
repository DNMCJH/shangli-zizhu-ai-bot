# RAG 知识库服务
"""
基于 ChromaDB 的本地知识库，支持：
- 文档加载（TXT / MD / PDF / JSON）
- 文本切片（递归字符分割）
- 向量化存储（DeepSeek Embedding API 或 sentence-transformers）
- 语义检索（相似度匹配）

设计说明：
- ChromaDB 新版(0.5+)的 EmbeddingFunction 接口变化频繁
- 本模块采用"手动管理向量"方式：自己计算 embeddings → 存入 ChromaDB
- 避免了自定义 EF 的接口兼容性问题
"""

import os
import json
import hashlib
import logging
from datetime import datetime
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)

# ==================== 配置 ====================

KNOWLEDGE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "knowledge")
CHROMA_PERSIST_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "chroma_db")

# 切片配置
CHUNK_SIZE = 500
CHUNK_OVERLAP = 100
TOP_K = 3

# Embedding 方式
EMBEDDING_METHOD = os.getenv("EMBEDDING_METHOD", "api")   # api 或 local
LOCAL_EMBEDDING_MODEL = os.getenv("LOCAL_EMBEDDING_MODEL", "paraphrase-multilingual-MiniLM-L12-v2")

# API Embedding（DeepSeek / OpenAI 兼容）
API_EMBEDDING_MODEL = os.getenv("API_EMBEDDING_MODEL", "text-embedding-v3")
API_EMBEDDING_BASE_URL = os.getenv("EMBEDDING_BASE_URL", "")
API_EMBEDDING_DIMENSIONS = int(os.getenv("API_EMBEDDING_DIMENSIONS", "512"))

# 集合名（使用固定 embedding 维度后缀避免冲突）
COLLECTION_NAME = f"shangli_zizhu_kb_{API_EMBEDDING_DIMENSIONS}d"


class KnowledgeBase:
    """RAG 知识库引擎 - 手动管理 Embedding 向量"""

    def __init__(self):
        self.knowledge_dir = KNOWLEDGE_DIR
        self.chroma_dir = CHROMA_PERSIST_DIR
        self.collection_name = COLLECTION_NAME
        self.chunk_size = CHUNK_SIZE
        self.chunk_overlap = CHUNK_OVERLAP
        self.top_k = TOP_K
        self.embedding_method = EMBEDDING_METHOD.lower()

        self._embedder = None
        self._chroma_client = None
        self._collection = None
        self._doc_metadata = {}

        os.makedirs(self.knowledge_dir, exist_ok=True)
        os.makedirs(self.chroma_dir, exist_ok=True)
        self._load_metadata()

    # ==================== Embedding 后端 ====================

    def _get_embedder(self):
        """延迟初始化 Embedding 引擎"""
        if self._embedder is None:
            if self.embedding_method == "api":
                from openai import OpenAI
                from config import AI_API_KEY, AI_BASE_URL
                base_url = API_EMBEDDING_BASE_URL or AI_BASE_URL
                logger.info(f"Using API Embedding: {base_url} model={API_EMBEDDING_MODEL}")
                self._embedder = _APIEmbeddingClient(
                    api_key=AI_API_KEY,
                    base_url=base_url,
                    model=API_EMBEDDING_MODEL,
                    dimensions=API_EMBEDDING_DIMENSIONS,
                )
            else:
                from sentence_transformers import SentenceTransformer
                logger.info(f"Loading local model: {LOCAL_EMBEDDING_MODEL}")
                self._embedder = _LocalEmbeddingClient(LOCAL_EMBEDDING_MODEL)
        return self._embedder

    # ==================== ChromaDB（手动向量管理）====================

    def _get_chroma(self):
        """初始化 ChromaDB（不使用自定义 embedding function）"""
        if self._chroma_client is None:
            import chromadb
            self._chroma_client = chromadb.PersistentClient(path=self.chroma_dir)
            logger.info("ChromaDB PersistentClient ready")

        if self._collection is None:
            # 使用内置的 default embedding function（我们手动提供向量）
            self._collection = self._chroma_client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"},
            )
            count = self._collection.count()
            logger.info(f"Collection '{self.collection_name}' ready, chunks: {count}")

        return self._collection

    # ==================== 元数据 ====================

    def _metadata_path(self):
        return os.path.join(self.chroma_dir, "doc_metadata.json")

    def _load_metadata(self):
        path = self._metadata_path()
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    self._doc_metadata = json.load(f)
            except Exception:
                self._doc_metadata = {}

    def _save_metadata(self):
        with open(self._metadata_path(), "w", encoding="utf-8") as f:
            json.dump(self._doc_metadata, f, ensure_ascii=False, indent=2)

    @staticmethod
    def _doc_id_from_filename(filename: str) -> str:
        return hashlib.md5(filename.encode()).hexdigest()[:12]

    # ==================== 文档处理 ====================

    def _read_file(self, filepath: str) -> str:
        ext = os.path.splitext(filepath)[1].lower()
        try:
            if ext in (".txt", ".md", ".markdown"):
                with open(filepath, "r", encoding="utf-8") as f:
                    return f.read()
            elif ext == ".json":
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        return "\n\n".join(item.get("content", item.get("text", str(item))) for item in data)
                    elif isinstance(data, dict):
                        return json.dumps(data, ensure_ascii=False, indent=2)
                    return str(data)
            elif ext == ".pdf":
                try:
                    import PyPDF2
                    parts = []
                    with open(filepath, "rb") as f:
                        reader = PyPDF2.PdfReader(f)
                        for page in reader.pages:
                            t = page.extract_text()
                            if t:
                                parts.append(t)
                    return "\n\n".join(parts)
                except ImportError:
                    raise ImportError("Need PyPDF2: pip install PyPDF2")
            elif ext in (".html", ".htm"):
                try:
                    from bs4 import BeautifulSoup
                    with open(filepath, "r", encoding="utf-8") as f:
                        soup = BeautifulSoup(f.read(), "html.parser")
                    for tag in soup(["script", "style"]):
                        tag.decompose()
                    return soup.get_text(separator="\n", strip=True)
                except ImportError:
                    raise ImportError("Need beautifulsoup4")
            else:
                with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                    return f.read()
        except Exception as e:
            raise ValueError(f"Cannot read file [{filepath}]: {e}")

    def _split_text(self, text: str, filename: str) -> List[Dict]:
        chunks = []
        paragraphs = text.split("\n\n")
        current_chunk = ""
        chunk_index = 0

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            if len(para) > self.chunk_size:
                if current_chunk.strip():
                    chunks.append({"text": current_chunk.strip(), "metadata": {"source": filename, "chunk_index": chunk_index}})
                    chunk_index += 1
                    current_chunk = ""
                sentences = para.replace("。", "。\n").replace("！", "！\n").replace("？", "？\n").split("\n")
                temp = ""
                for sent in sentences:
                    sent = sent.strip()
                    if not sent:
                        continue
                    if len(temp) + len(sent) > self.chunk_size and temp:
                        chunks.append({"text": temp.strip(), "metadata": {"source": filename, "chunk_index": chunk_index}})
                        chunk_index += 1
                        temp = sent + " "
                    else:
                        temp += sent + " "
                if temp.strip():
                    current_chunk = temp
            else:
                if len(current_chunk) + len(para) > self.chunk_size and current_chunk:
                    chunks.append({"text": current_chunk.strip(), "metadata": {"source": filename, "chunk_index": chunk_index}})
                    chunk_index += 1
                    current_chunk = para + "\n\n"
                else:
                    current_chunk += para + "\n\n"
        if current_chunk.strip():
            chunks.append({"text": current_chunk.strip(), "metadata": {"source": filename, "chunk_index": chunk_index}})

        return chunks

    # ==================== 核心 CRUD ====================

    def add_document(self, content: str, filename: str, source: str = "") -> Dict:
        doc_id = self._doc_id_from_filename(filename)
        if doc_id in self._doc_metadata:
            self.remove_document(doc_id)

        chunks = self._split_text(content, filename)
        if not chunks:
            return {"doc_id": doc_id, "chunk_count": 0, "message": "Empty content"}

        embedder = self._get_embedder()

        # 手动计算所有文本的 embeddings
        all_texts = [c["text"] for c in chunks]
        all_embeddings = embedder.embed(all_texts)

        ids, documents, metadatas, embeddings = [], [], [], []
        for i, chunk in enumerate(chunks):
            ids.append(f"{doc_id}_{i}")
            documents.append(chunk["text"])
            meta = chunk["metadata"]
            meta["doc_id"] = doc_id
            meta["source_desc"] = source or filename
            metadatas.append(meta)
            embeddings.append(all_embeddings[i])

        collection = self._get_chroma()
        collection.add(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
            embeddings=embeddings,  # 手动传入预计算的向量
        )

        self._doc_metadata[doc_id] = {
            "filename": filename,
            "upload_time": datetime.now().isoformat(),
            "chunk_count": len(chunks),
            "source": source or filename,
        }
        self._save_metadata()

        logger.info(f"Doc added: {filename} ({len(chunks)} chunks)")
        return {"doc_id": doc_id, "chunk_count": len(chunks), "message": f"Added \"{filename}\", {len(chunks)} chunks"}

    def add_document_from_file(self, filepath: str) -> Dict:
        filename = os.path.basename(filepath)
        content = self._read_file(filepath)
        return self.add_document(content, filename, source=filepath)

    def remove_document(self, doc_id: str) -> bool:
        collection = self._get_chroma()
        results = collection.get(where={"doc_id": doc_id}, include=[])
        if results["ids"]:
            collection.delete(ids=results["ids"])
            logger.info(f"Deleted doc {doc_id}: {len(results['ids'])} chunks")
        if doc_id in self._doc_metadata:
            del self._doc_metadata[doc_id]
            self._save_metadata()
        return True

    def search(self, query: str, top_k: int = None) -> List[Dict]:
        if top_k is None:
            top_k = self.top_k

        collection = self._get_chroma()
        if collection.count() == 0:
            return []

        try:
            embedder = self._get_embedder()
            query_embedding = embedder.embed([query])[0]

            results = collection.query(
                query_embeddings=[query_embedding],
                n_results=min(top_k, collection.count()),
                include=["documents", "metadatas", "distances"],
            )
        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []

        if not results["documents"] or not results["documents"][0]:
            return []

        items = []
        for i, doc in enumerate(results["documents"][0]):
            distance = results["distances"][0][i] if results.get("distances") else 0
            score = round(1 - distance, 4)
            meta = results["metadatas"][0][i] if results.get("metadatas") else {}
            items.append({
                "text": doc,
                "score": score,
                "source": meta.get("source_desc", ""),
                "doc_id": meta.get("doc_id", ""),
            })
        return items

    def build_context_for_query(self, query: str, max_chars: int = 1500) -> str:
        results = self.search(query)
        if not results:
            return ""
        context_parts = [f"【参考资料 {i+1}】（相关度 {r['score']:.0%}）\n{r['text']}" for i, r in enumerate(results)]
        context = "\n\n".join(context_parts)
        if len(context) > max_chars:
            context = context[:max_chars] + "\n...（内容已截断）"
        return context

    # ==================== 管理接口 ====================

    def list_documents(self) -> List[Dict]:
        return [{"doc_id": k, **v} for k, v in self._doc_metadata.items()]

    def get_stats(self) -> Dict:
        total_chunks = self._collection.count() if self._collection else 0
        model_name = API_EMBEDDING_MODEL if self.embedding_method == "api" else LOCAL_EMBEDDING_MODEL
        return {
            "total_documents": len(self._doc_metadata),
            "total_chunks": total_chunks,
            "embedding_model": model_name,
            "embedding_method": self.embedding_method,
            "collection_name": self.collection_name,
        }

    def clear_all(self):
        collection = self._get_chroma()
        self._chroma_client.delete_collection(self.collection_name)
        self._collection = None
        self._doc_metadata = {}
        self._save_metadata()
        logger.warning("Knowledge base cleared")


# ==================== Embedding 客户端 ====================

class _APIEmbeddingClient:
    """通过 OpenAI 兼容 API 获取文本向量"""

    def __init__(self, api_key: str, base_url: str, model: str, dimensions: int):
        from openai import OpenAI
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model
        self.dimensions = dimensions

    def embed(self, texts: List[str]) -> List[List[float]]:
        all_embeddings = []
        batch_size = 10  # DeepSeek API limit: max 10 per request
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            retries = 3
            for attempt in range(retries):
                try:
                    response = self.client.embeddings.create(
                        model=self.model,
                        input=batch,
                        dimensions=self.dimensions,
                    )
                    batch_emb = [item.embedding for item in response.data]
                    all_embeddings.extend(batch_emb)
                    break
                except Exception as e:
                    if attempt < retries - 1:
                        logger.warning(f"Embedding retry {attempt+1}/{retries}: {e}")
                        import time; time.sleep(1)
                    else:
                        logger.error(f"Embedding failed: {e}")
                        all_embeddings.extend([[0.0] * self.dimensions] * len(batch))
        return all_embeddings


class _LocalEmbeddingClient:
    """本地 sentence-transformers 模型"""

    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(model_name)

    def embed(self, texts: List[str]) -> List[List[float]]:
        embeddings = self.model.encode(texts, normalize_embeddings=True)
        return embeddings.tolist()


# ==================== 全局单例 ====================
_kb_instance = None


def get_knowledge_base() -> KnowledgeBase:
    global _kb_instance
    if _kb_instance is None:
        _kb_instance = KnowledgeBase()
    return _kb_instance
