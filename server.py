import os
import time
from flask import Flask, jsonify, request, send_from_directory
from indexer import ALLOWED_EXT, SearchEngine

app = Flask(__name__, static_folder="static")
DOCS_DIR = "docs"
engine = SearchEngine(DOCS_DIR)
engine.build_index()


@app.get("/")
def index():
    return send_from_directory("static", "index.html")


@app.get("/api/stats")
def get_stats():
    return jsonify(engine.stats())


@app.get("/api/search")
def search_docs():
    q = request.args.get("q", "")
    ext = request.args.get("ext", "")
    limit = request.args.get("limit", 10, type=int)
    start = time.perf_counter()
    results = engine.search(q, limit=limit, ext_filter=ext)
    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
    return jsonify({
        "query": q,
        "ext": ext,
        "elapsed_ms": elapsed_ms,
        "total_hits": len(results),
        "results": results,
    })


@app.get("/api/docs/<filename>")
def get_doc(filename):
    safe_name = os.path.basename(filename)
    if safe_name != filename:
        return jsonify({"detail": "Invalid filename"}), 400

    doc = engine.get_document(safe_name)
    if not doc:
        return jsonify({"detail": "File not found"}), 404

    return jsonify(doc)


@app.post("/api/upload")
def upload_doc():
    file = request.files.get("file")
    safe_name = os.path.basename(file.filename) if file and file.filename else ""
    if not safe_name:
        return jsonify({"detail": "Invalid filename"}), 400

    ext = os.path.splitext(safe_name)[1].lower()
    if ext not in ALLOWED_EXT:
        return jsonify({"detail": "Unsupported file type"}), 400

    dest = os.path.join(DOCS_DIR, safe_name)
    file.save(dest)
    engine.build_index()
    return jsonify({"uploaded": safe_name, "stats": engine.stats()})


@app.delete("/api/docs/<filename>")
def delete_doc(filename):
    safe_name = os.path.basename(filename)
    if safe_name != filename:
        return jsonify({"detail": "Invalid filename"}), 400

    target = os.path.join(DOCS_DIR, safe_name)
    if not os.path.isfile(target):
        return jsonify({"detail": "File not found"}), 404

    os.remove(target)
    engine.build_index()
    return jsonify({"deleted": safe_name, "stats": engine.stats()})


@app.post("/api/reindex")
def reindex():
    engine.build_index()
    return jsonify(engine.stats())


if __name__ == "__main__":
    app.run(debug=True, port=8000)