# docsearch

Local document search engine built from scratch using an inverted index, TF-IDF weighting, and cosine similarity, served through a lightweight Flask REST API and vanilla JS interface.

## Features
- Custom tokenizer with English and Indonesian stopword filtering
- Inverted index with TF-IDF and cosine similarity ranking
- Multi-format indexing (`.pdf`, `.txt`, `.md`, `.py`, `.cpp`, `.java`, `.js`, `.html`, `.css`, `.json`, `.csv`)
- Extension filter chips and full-document preview modal with term highlighting

## Setup & Run
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python server.py