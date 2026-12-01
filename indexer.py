import math
import os
import re
import time
from collections import Counter, defaultdict
from pypdf import PdfReader

STOPWORDS = {
    "the", "is", "in", "at", "of", "on", "and", "a", "to", "for", "with", "as",
    "by", "an", "be", "this", "that", "it", "from", "or", "are", "was", "were",
    "yang", "dan", "di", "ke", "dari", "ini", "itu", "untuk", "dengan", "pada",
    "adalah", "sebagai", "dalam", "tidak", "ada", "atau", "juga", "bisa", "akan"
}

ALLOWED_EXT = {
    ".txt", ".md", ".pdf", ".py", ".cpp", ".java", ".js", ".html", ".css", ".json", ".csv"
}


class SearchEngine:
    def __init__(self, docs_dir="docs"):
        self.docs_dir = docs_dir
        os.makedirs(self.docs_dir, exist_ok=True)
        self.documents = {}
        self.inverted_index = defaultdict(dict)
        self.idf = {}
        self.doc_norms = {}
        self.last_index_ms = 0.0

    def read_file_text(self, filepath, ext):
        if ext == ".pdf":
            reader = PdfReader(filepath)
            pages = [page.extract_text() or "" for page in reader.pages]
            return "\n".join(pages)
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()

    def tokenize(self, text):
        words = re.findall(r"[a-zA-Z0-9_]+", text.lower())
        return [w for w in words if len(w) > 1 and w not in STOPWORDS]

    def build_index(self):
        start = time.perf_counter()
        self.documents.clear()
        self.inverted_index.clear()
        self.idf.clear()
        self.doc_norms.clear()

        os.makedirs(self.docs_dir, exist_ok=True)
        doc_tokens = {}

        for filename in sorted(os.listdir(self.docs_dir)):
            ext = os.path.splitext(filename)[1].lower()
            if ext not in ALLOWED_EXT:
                continue
            filepath = os.path.join(self.docs_dir, filename)
            if not os.path.isfile(filepath):
                continue

            try:
                content = self.read_file_text(filepath, ext)
            except Exception:
                continue

            tokens = self.tokenize(content)
            self.documents[filename] = {
                "content": content,
                "ext": ext,
                "size_kb": round(os.path.getsize(filepath) / 1024, 2),
                "word_count": len(tokens),
            }
            doc_tokens[filename] = tokens

            tf_counts = Counter(tokens)
            total_terms = len(tokens) or 1
            for term, count in tf_counts.items():
                self.inverted_index[term][filename] = count / total_terms

        total_docs = len(self.documents)
        if total_docs > 0:
            for term, postings in self.inverted_index.items():
                df = len(postings)
                self.idf[term] = math.log((total_docs + 1) / (df + 1)) + 1.0

            for filename, tokens in doc_tokens.items():
                tf_counts = Counter(tokens)
                total_terms = len(tokens) or 1
                sq_sum = 0.0
                for term, count in tf_counts.items():
                    weight = (count / total_terms) * self.idf[term]
                    sq_sum += weight * weight
                self.doc_norms[filename] = math.sqrt(sq_sum)

        self.last_index_ms = round((time.perf_counter() - start) * 1000, 2)

    def extract_snippet(self, content, terms, window=200):
        clean = re.sub(r"\s+", " ", content).strip()
        if len(clean) <= window:
            return clean

        lower_clean = clean.lower()
        pos = -1
        for term in terms:
            idx = lower_clean.find(term)
            if idx != -1 and (pos == -1 or idx < pos):
                pos = idx

        if pos == -1:
            return clean[:window] + "..."

        start = max(0, pos - 60)
        end = min(len(clean), start + window)
        prefix = "..." if start > 0 else ""
        suffix = "..." if end < len(clean) else ""
        return prefix + clean[start:end].strip() + suffix

    def search(self, query, limit=10, ext_filter=""):
        query_tokens = self.tokenize(query)
        if not query_tokens or not self.documents:
            return []

        normalized_ext = ext_filter.strip().lower()
        if normalized_ext and not normalized_ext.startswith("."):
            normalized_ext = "." + normalized_ext

        q_counts = Counter(query_tokens)
        q_total = len(query_tokens)
        q_vec = {}
        for term, count in q_counts.items():
            if term in self.idf:
                q_vec[term] = (count / q_total) * self.idf[term]

        q_norm = math.sqrt(sum(w * w for w in q_vec.values()))
        if q_norm == 0:
            return []

        scores = defaultdict(float)
        matched = defaultdict(set)

        for term, q_weight in q_vec.items():
            for filename, tf in self.inverted_index[term].items():
                doc_info = self.documents[filename]
                if normalized_ext and doc_info["ext"] != normalized_ext:
                    continue
                doc_weight = tf * self.idf[term]
                scores[filename] += q_weight * doc_weight
                matched[filename].add(term)

        results = []
        for filename, dot_product in scores.items():
            d_norm = self.doc_norms.get(filename, 0.0)
            if d_norm == 0:
                continue
            similarity = dot_product / (q_norm * d_norm)
            doc_info = self.documents[filename]
            matched_list = sorted(matched[filename])
            results.append({
                "filename": filename,
                "ext": doc_info["ext"],
                "score": round(similarity * 100, 1),
                "matched_terms": matched_list,
                "snippet": self.extract_snippet(doc_info["content"], matched_list),
                "size_kb": doc_info["size_kb"],
                "word_count": doc_info["word_count"],
            })

        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:limit]

    def get_document(self, filename):
        doc_info = self.documents.get(filename)
        if not doc_info:
            return None
        return {
            "filename": filename,
            "ext": doc_info["ext"],
            "size_kb": doc_info["size_kb"],
            "word_count": doc_info["word_count"],
            "content": doc_info["content"],
        }

    def stats(self):
        files = [
            {
                "filename": name,
                "ext": info["ext"],
                "size_kb": info["size_kb"],
                "word_count": info["word_count"],
            }
            for name, info in self.documents.items()
        ]
        return {
            "total_docs": len(self.documents),
            "vocab_size": len(self.inverted_index),
            "index_time_ms": self.last_index_ms,
            "files": files,
        }