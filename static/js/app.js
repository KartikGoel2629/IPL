(() => {
  const form = document.getElementById("ask-form");
  const question = document.getElementById("question");
  const count = document.getElementById("count");
  const askBtn = document.getElementById("ask-btn");
  const empty = document.getElementById("empty-state");
  const result = document.getElementById("result");
  const maxChars = Number(question.getAttribute("maxlength") || 300);

  const csrfToken = () => {
    const field = document.querySelector("[name=csrfmiddlewaretoken]");
    if (field && field.value) return field.value;
    const match = document.cookie.match(/csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : "";
  };

  const updateCount = () => {
    count.textContent = `${question.value.length} / ${maxChars}`;
  };

  question.addEventListener("input", updateCount);
  updateCount();

  document.querySelectorAll(".chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      question.value = chip.dataset.question || "";
      updateCount();
      question.focus();
    });
  });

  const tagClass = (status) => {
    if (status === "ok") return "tag-ok";
    if (status === "clarify") return "tag-clarify";
    if (status === "refused") return "tag-refused";
    return "tag-error";
  };

  const sqlSourceLabel = (source) => {
    if (!source) return null;
    if (source === "sarvam") return { text: "SQL: Sarvam", className: "tag-source tag-source-sarvam" };
    if (source === "template") return { text: "SQL: Template", className: "tag-source tag-source-template" };
    return { text: `SQL: ${source}`, className: "tag-source" };
  };

  const escapeHtml = (value) =>
    String(value)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");

  const renderTable = (columns, rows) => {
    if (!columns.length) return "";
    const head = columns.map((col) => `<th scope="col">${escapeHtml(col)}</th>`).join("");
    const body = rows
      .map((row) => {
        const cells = columns
          .map((col) => `<td>${escapeHtml(row[col] ?? "")}</td>`)
          .join("");
        return `<tr>${cells}</tr>`;
      })
      .join("");
    return `<div class="table-wrap"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
  };

  const showLoading = () => {
    empty.hidden = true;
    result.hidden = false;
    result.innerHTML = `
      <div class="skeleton" style="width:30%"></div>
      <div class="skeleton" style="width:90%"></div>
      <div class="skeleton" style="width:70%"></div>
    `;
  };

  const renderResult = (data) => {
    empty.hidden = true;
    result.hidden = false;
    const route = data.route ? escapeHtml(data.route) : "—";
    const sourceMeta = sqlSourceLabel(data.sql_source);
    const sqlSourceTag = sourceMeta
      ? `<span class="tag ${sourceMeta.className}" title="How the SELECT was produced">${escapeHtml(sourceMeta.text)}</span>`
      : "";
    const sql = data.sql
      ? `<details class="sql-block" open><summary>Show SQL</summary><pre><code>${escapeHtml(data.sql)}</code></pre></details>`
      : "";
    const table = renderTable(data.columns || [], data.rows || []);
    const summary = data.summary ? `<p class="message">${escapeHtml(data.summary)}</p>` : "";
    const message = data.message ? `<p class="message">${escapeHtml(data.message)}</p>` : "";
    result.innerHTML = `
      <div class="status-row">
        <span class="tag ${tagClass(data.status)}">${escapeHtml(data.status)}</span>
        <span class="tag tag-ok">${route}</span>
        ${sqlSourceTag}
        <span class="badge-meta">${data.latency_ms || 0} ms</span>
      </div>
      ${message}
      ${summary}
      ${table}
      ${sql}
      <div class="actions">
        <button type="button" class="icon-btn" data-fb="up" aria-pressed="false">Helpful</button>
        <button type="button" class="icon-btn" data-fb="down" aria-pressed="false">Needs work</button>
        <button type="button" class="icon-btn" id="reset-btn">New question</button>
      </div>
    `;
    result.querySelectorAll("[data-fb]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const rating = btn.getAttribute("data-fb");
        const response = await fetch("/api/v1/feedback", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": csrfToken(),
          },
          body: JSON.stringify({ request_id: data.request_id, rating }),
        });
        if (response.ok) {
          result.querySelectorAll("[data-fb]").forEach((el) => el.setAttribute("aria-pressed", "false"));
          btn.setAttribute("aria-pressed", "true");
        }
      });
    });
    result.querySelector("#reset-btn").addEventListener("click", () => {
      result.hidden = true;
      result.innerHTML = "";
      empty.hidden = false;
      question.value = "";
      updateCount();
      question.focus();
    });
  };

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const text = question.value.trim();
    if (!text) {
      question.focus();
      return;
    }
    askBtn.disabled = true;
    showLoading();
    try {
      const response = await fetch("/api/v1/query", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken(),
        },
        body: JSON.stringify({ question: text }),
      });
      const data = await response.json();
      if (!response.ok) {
        const message = data.error?.message || "The request could not be completed.";
        renderResult({
          request_id: "local-error",
          status: response.status === 429 ? "refused" : "error",
          route: null,
          message,
          columns: [],
          rows: [],
          latency_ms: 0,
        });
        return;
      }
      renderResult(data);
    } catch {
      renderResult({
        request_id: "local-error",
        status: "error",
        route: null,
        message: "Could not reach the server. Check that Django is running.",
        columns: [],
        rows: [],
        latency_ms: 0,
      });
    } finally {
      askBtn.disabled = false;
    }
  });
})();
