/* 오늘의 상영작 - 프론트엔드 컨트롤러
 * 데이터 파일: ./data/movies.json
 *  {
 *    generated_at: ISO8601,
 *    sources: [{key,label,count,status,error}, ...],
 *    movies:  [{source,title,poster,booking_rate,release_date,rating,rank,detail_url}, ...]
 *  }
 */
(() => {
  "use strict";

  const SOURCE_LABELS = {
    cgv: "CGV",
    lotte: "롯데시네마",
    megabox: "메가박스",
  };

  const state = {
    movies: [],
    sources: [],
    generatedAt: null,
    filterSource: "all",
    keyword: "",
    sort: "rate",
  };

  // ---------- DOM ----------
  const $grid = document.getElementById("grid");
  const $empty = document.getElementById("empty");
  const $updatedAt = document.getElementById("updatedAt");
  const $statusBar = document.getElementById("statusBar");
  const $search = document.getElementById("searchInput");
  const $sort = document.getElementById("sortSelect");
  const $chips = document.querySelectorAll(".chip[data-source]");

  // ---------- Helpers ----------
  function escapeHtml(s) {
    return String(s ?? "").replace(/[&<>"']/g, (c) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[c]));
  }

  function fmtDate(iso) {
    if (!iso) return "개봉일 미상";
    const m = iso.match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (!m) return iso;
    return `${m[1]}.${m[2]}.${m[3]} 개봉`;
  }

  function fmtRate(rate) {
    if (rate === null || rate === undefined) return null;
    const n = Number(rate);
    if (!isFinite(n)) return null;
    return `${n.toFixed(n >= 10 ? 1 : 2)}%`;
  }

  function fmtUpdated(iso) {
    if (!iso) return "—";
    try {
      const d = new Date(iso);
      const pad = (x) => String(x).padStart(2, "0");
      return `최근 갱신: ${d.getFullYear()}.${pad(d.getMonth() + 1)}.${pad(
        d.getDate()
      )} ${pad(d.getHours())}:${pad(d.getMinutes())} (KST)`;
    } catch (_) {
      return iso;
    }
  }

  // ---------- Render ----------
  function applyFilterAndSort(list) {
    let filtered = list;
    if (state.filterSource !== "all") {
      filtered = filtered.filter((m) => m.source === state.filterSource);
    }
    if (state.keyword) {
      const kw = state.keyword.toLowerCase();
      filtered = filtered.filter((m) =>
        (m.title || "").toLowerCase().includes(kw)
      );
    }

    const arr = filtered.slice();
    switch (state.sort) {
      case "rank":
        arr.sort((a, b) => {
          const ra = a.rank ?? 9999;
          const rb = b.rank ?? 9999;
          return ra - rb;
        });
        break;
      case "newest":
        arr.sort((a, b) => (b.release_date || "").localeCompare(a.release_date || ""));
        break;
      case "title":
        arr.sort((a, b) => (a.title || "").localeCompare(b.title || "", "ko"));
        break;
      case "rate":
      default:
        arr.sort((a, b) => (b.booking_rate ?? -1) - (a.booking_rate ?? -1));
    }
    return arr;
  }

  function cardHtml(m) {
    const src = m.source;
    const label = SOURCE_LABELS[src] || src;
    const rate = fmtRate(m.booking_rate);
    const rateClass = rate ? "rate" : "rate dim";
    const rateText = rate ? `예매율 ${rate}` : "예매율 —";
    const date = fmtDate(m.release_date);
    const titleHtml = m.detail_url
      ? `<a href="${escapeHtml(m.detail_url)}" target="_blank" rel="noopener">${escapeHtml(m.title)}</a>`
      : escapeHtml(m.title);

    const posterHtml = m.poster
      ? `<img src="${escapeHtml(m.poster)}" alt="${escapeHtml(m.title)} 포스터" loading="lazy" referrerpolicy="no-referrer"
            onerror="this.replaceWith(Object.assign(document.createElement('div'),{className:'poster-fallback',textContent:'포스터 없음'}));" />`
      : `<div class="poster-fallback">포스터 없음</div>`;

    const rankHtml = m.rank ? `<div class="rank-badge">${m.rank}</div>` : "";

    return `
      <article class="card" data-source="${escapeHtml(src)}">
        <div class="poster">
          ${posterHtml}
          <span class="badge ${escapeHtml(src)}">${escapeHtml(label)}</span>
          ${rankHtml}
        </div>
        <div class="body">
          <h2 class="title">${titleHtml}</h2>
          <div class="meta-row">
            <span class="${rateClass}">${rateText}</span>
            <span>${escapeHtml(date)}</span>
          </div>
        </div>
      </article>
    `;
  }

  function render() {
    const list = applyFilterAndSort(state.movies);
    $empty.hidden = list.length > 0;
    $grid.innerHTML = list.map(cardHtml).join("");
  }

  function renderStatus() {
    const errs = state.sources.filter((s) => s.status !== "ok" || s.count === 0);
    if (!errs.length) {
      $statusBar.hidden = true;
      return;
    }
    const parts = errs.map((s) => {
      if (s.status !== "ok") {
        return `<span class="err">${escapeHtml(s.label)}: 수집 실패</span>`;
      }
      return `<span>${escapeHtml(s.label)}: 데이터 없음</span>`;
    });
    $statusBar.innerHTML = `일부 영화관 데이터를 가져오지 못했습니다 — ${parts.join(" · ")}`;
    $statusBar.hidden = false;
  }

  // ---------- Events ----------
  $chips.forEach((chip) => {
    chip.addEventListener("click", () => {
      $chips.forEach((c) => c.classList.remove("is-active"));
      chip.classList.add("is-active");
      state.filterSource = chip.dataset.source;
      render();
    });
  });

  $search.addEventListener("input", (e) => {
    state.keyword = e.target.value.trim();
    render();
  });

  $sort.addEventListener("change", (e) => {
    state.sort = e.target.value;
    render();
  });

  // ---------- Load ----------
  async function load() {
    try {
      const res = await fetch(`./data/movies.json?_=${Date.now()}`, {
        cache: "no-store",
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      state.movies = Array.isArray(data.movies) ? data.movies : [];
      state.sources = Array.isArray(data.sources) ? data.sources : [];
      state.generatedAt = data.generated_at || null;
      $updatedAt.textContent = fmtUpdated(state.generatedAt);
      renderStatus();
      render();
    } catch (err) {
      $updatedAt.textContent = "데이터 로딩 실패";
      $statusBar.innerHTML = `<span class="err">데이터를 불러오지 못했습니다: ${escapeHtml(
        err.message
      )}</span>`;
      $statusBar.hidden = false;
    }
  }

  load();
})();
