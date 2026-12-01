const searchInput = document.getElementById("search-input");
const searchBtn = document.getElementById("search-btn");
const filterBarEl = document.getElementById("filter-bar");
const resultsEl = document.getElementById("results");
const searchMetaEl = document.getElementById("search-meta");
const fileListEl = document.getElementById("file-list");
const fileInput = document.getElementById("file-input");
const reindexBtn = document.getElementById("reindex-btn");
const statDocs = document.getElementById("stat-docs");
const statVocab = document.getElementById("stat-vocab");
const statTime = document.getElementById("stat-time");

const previewModal = document.getElementById("preview-modal");
const modalTitle = document.getElementById("modal-title");
const modalMeta = document.getElementById("modal-meta");
const modalContent = document.getElementById("modal-content");
const modalClose = document.getElementById("modal-close");

let activeExt = "";

function escapeHtml(str) {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

function highlightTerms(text, terms) {
  let safe = escapeHtml(text);
  if (!terms || terms.length === 0) return safe;
  const escapedTerms = terms.map((t) =>
    t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
  );
  const pattern = new RegExp(`\\b(${escapedTerms.join("|")})\\b`, "gi");
  return safe.replace(pattern, "<mark>$1</mark>");
}

function renderFilters(files) {
  const exts = Array.from(new Set((files || []).map((f) => f.ext))).sort();
  if (exts.length === 0) {
    activeExt = "";
    filterBarEl.innerHTML = "";
    return;
  }

  if (activeExt && !exts.includes(activeExt)) {
    activeExt = "";
  }

  const chips = [
    `<button class="filter-chip ${activeExt === "" ? "active" : ""}" data-ext="">Semua (${files.length})</button>`,
    ...exts.map((ext) => {
      const count = files.filter((f) => f.ext === ext).length;
      const isActive = activeExt === ext ? "active" : "";
      return `<button class="filter-chip ${isActive}" data-ext="${escapeHtml(ext)}">${escapeHtml(ext)} (${count})</button>`;
    }),
  ];

  filterBarEl.innerHTML = chips.join("");

  filterBarEl.querySelectorAll(".filter-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeExt = btn.getAttribute("data-ext") || "";
      filterBarEl.querySelectorAll(".filter-chip").forEach((c) => c.classList.remove("active"));
      btn.classList.add("active");
      if (searchInput.value.trim()) runSearch();
    });
  });
}

async function openPreview(filename, matchedTerms = []) {
  const res = await fetch(`/api/docs/${encodeURIComponent(filename)}`);
  if (!res.ok) return;

  const doc = await res.json();
  modalTitle.textContent = doc.filename;
  modalMeta.textContent = `${doc.ext} · ${doc.size_kb} KB · ${doc.word_count} kata`;
  const text = doc.content.trim() ? doc.content : "(Dokumen kosong atau teks tidak dapat diekstrak)";
  modalContent.innerHTML = highlightTerms(text, matchedTerms);
  previewModal.classList.remove("hidden");
}

function closePreview() {
  previewModal.classList.add("hidden");
}

function renderStats(data) {
  statDocs.textContent = data.total_docs;
  statVocab.textContent = data.vocab_size;
  statTime.textContent = `${data.index_time_ms} ms`;

  renderFilters(data.files);

  if (!data.files || data.files.length === 0) {
    fileListEl.innerHTML = `<li class="empty-item">Belum ada dokumen di folder docs.</li>`;
    return;
  }

  fileListEl.innerHTML = data.files
    .map(
      (f) => `
      <li class="file-item">
        <div class="file-info" data-file="${escapeHtml(f.filename)}">
          <span class="file-name">${escapeHtml(f.filename)}</span>
          <span class="file-meta">${f.size_kb} KB &middot; ${f.word_count} kata</span>
        </div>
        <button class="delete-btn" data-file="${escapeHtml(f.filename)}">Hapus</button>
      </li>
    `
    )
    .join("");

  fileListEl.querySelectorAll(".file-info").forEach((el) => {
    el.addEventListener("click", () => {
      openPreview(el.getAttribute("data-file"));
    });
  });

  fileListEl.querySelectorAll(".delete-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const name = btn.getAttribute("data-file");
      const res = await fetch(`/api/docs/${encodeURIComponent(name)}`, {
        method: "DELETE",
      });
      if (res.ok) {
        const payload = await res.json();
        renderStats(payload.stats);
        if (searchInput.value.trim()) runSearch();
      }
    });
  });
}

async function loadStats() {
  const res = await fetch("/api/stats");
  const data = await res.json();
  renderStats(data);
}

async function runSearch() {
  const query = searchInput.value.trim();
  if (!query) {
    searchMetaEl.textContent = "";
    resultsEl.innerHTML = `<p class="placeholder">Ketik kata kunci untuk mencari dokumen berdasarkan skor relevansi TF-IDF.</p>`;
    return;
  }

  const params = new URLSearchParams({ q: query });
  if (activeExt) params.set("ext", activeExt);

  const res = await fetch(`/api/search?${params.toString()}`);
  const data = await res.json();

  const scopeLabel = activeExt ? ` pada ${activeExt}` : "";
  searchMetaEl.textContent = `${data.total_hits} hasil ditemukan${scopeLabel} dalam ${data.elapsed_ms} ms`;

  if (data.results.length === 0) {
    resultsEl.innerHTML = `<p class="placeholder">Tidak ada dokumen yang cocok dengan "${escapeHtml(query)}".</p>`;
    return;
  }

  resultsEl.innerHTML = data.results
    .map(
      (item, idx) => `
      <article class="result-card" data-idx="${idx}">
        <div class="result-header">
          <h3>${escapeHtml(item.filename)}</h3>
          <span class="score-badge">${item.score}% match</span>
        </div>
        <p class="snippet">${highlightTerms(item.snippet, item.matched_terms)}</p>
        <div class="result-footer">
          <span>Matched: ${item.matched_terms.map(escapeHtml).join(", ")}</span>
          <span>Klik untuk preview &middot; ${item.size_kb} KB</span>
        </div>
      </article>
    `
    )
    .join("");

  resultsEl.querySelectorAll(".result-card").forEach((card) => {
    card.addEventListener("click", () => {
      const idx = Number(card.getAttribute("data-idx"));
      const item = data.results[idx];
      if (item) openPreview(item.filename, item.matched_terms);
    });
  });
}

fileInput.addEventListener("change", async (e) => {
  const files = Array.from(e.target.files);
  if (files.length === 0) return;

  for (const file of files) {
    const formData = new FormData();
    formData.append("file", file);
    const res = await fetch("/api/upload", {
      method: "POST",
      body: formData,
    });
    if (res.ok) {
      const payload = await res.json();
      renderStats(payload.stats);
    }
  }
  fileInput.value = "";
  if (searchInput.value.trim()) runSearch();
});

reindexBtn.addEventListener("click", async () => {
  const res = await fetch("/api/reindex", { method: "POST" });
  const data = await res.json();
  renderStats(data);
  if (searchInput.value.trim()) runSearch();
});

modalClose.addEventListener("click", closePreview);
previewModal.addEventListener("click", (e) => {
  if (e.target === previewModal) closePreview();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !previewModal.classList.contains("hidden")) {
    closePreview();
  }
});

searchBtn.addEventListener("click", runSearch);
searchInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") runSearch();
});

loadStats();