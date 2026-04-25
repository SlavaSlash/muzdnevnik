(function () {
  const body = document.body;
  const page = body.dataset.page || "";
  const state = body.dataset.state ? JSON.parse(body.dataset.state) : {};

  function qs(selector, root = document) {
    return root.querySelector(selector);
  }

  function qsa(selector, root = document) {
    return Array.from(root.querySelectorAll(selector));
  }

  async function fetchJson(url, options) {
    const response = await fetch(url, options);
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(payload.error || "Request failed");
    }
    return payload;
  }

  function setActiveNav() {
    const current = window.location.pathname;
    qsa("[data-nav-link]").forEach((link) => {
      if (link.getAttribute("href") === current) {
        link.classList.add("is-active");
      }
    });
  }

  function setupFlash() {
    qsa("[data-flash]").forEach((flash) => {
      const close = qs("[data-flash-close]", flash);
      close?.addEventListener("click", () => flash.remove());
      setTimeout(() => {
        if (document.body.contains(flash)) {
          flash.classList.add("flash-fade");
        }
      }, 5000);
    });
  }

  function setupConfirmForms() {
    qsa("form[data-confirm]").forEach((form) => {
      form.addEventListener("submit", (event) => {
        if (!window.confirm(form.dataset.confirm)) {
          event.preventDefault();
        }
      });
    });
  }

  function setupFilters() {
    qsa("[data-filter-input]").forEach((input) => {
      input.addEventListener("input", () => {
        const targetSelector = input.dataset.filterTarget;
        const term = input.value.trim().toLowerCase();
        qsa(targetSelector).forEach((node) => {
          const text = (node.dataset.filterItem || node.textContent || "").toLowerCase();
          node.style.display = !term || text.includes(term) ? "" : "none";
        });
      });
    });
  }

  function setupInviteRoleForm() {
    const select = qs("[data-role-select]");
    const studentFields = qs("[data-student-fields]");
    if (!select || !studentFields) {
      return;
    }

    function sync() {
      const isStudent = select.value === "student";
      studentFields.style.display = isStudent ? "" : "none";
      qsa("input, select, textarea", studentFields).forEach((field) => {
        if (!isStudent) {
          field.value = "";
        }
      });
    }

    select.addEventListener("change", sync);
    sync();
  }

  function shiftIsoDate(value, deltaDays) {
    const date = new Date(`${value}T00:00:00`);
    date.setDate(date.getDate() + deltaDays);
    return date.toISOString().slice(0, 10);
  }

  function shiftMonth(value, delta) {
    const [year, month] = value.split("-").map(Number);
    const date = new Date(year, month - 1 + delta, 1);
    return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
  }

  function csrfHeaders() {
    return {
      "Content-Type": "application/x-www-form-urlencoded",
      "X-Requested-With": "XMLHttpRequest",
      "X-CSRFToken": state.csrf_token || "",
      "X-CSRF-Token": state.csrf_token || "",
    };
  }

  function csrfBody(extra) {
    return new URLSearchParams({
      csrfmiddlewaretoken: state.csrf_token || "",
      csrf_token: state.csrf_token || "",
      ...extra,
    });
  }

  function escapeHtml(value) {
    return String(value || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  let journalTab = "month";
  const wheelTraps = new WeakMap();
  const weekdayNames = ["Вс", "Пн", "Вт", "Ср", "Чт", "Пт", "Сб"];

  function weekdayShort(dateIso) {
    // Keep date stable in local TZ by using midnight time component.
    const d = new Date(`${dateIso}T00:00:00`);
    return weekdayNames[d.getDay()] || "";
  }

  function syncJournalTabs() {
    qsa(".journal-tab").forEach((button) => {
      button.classList.toggle("is-active", button.dataset.journalTab === journalTab);
    });
  }

  function buildProgramSection(data) {
    const notes = escapeHtml(data.specialization.program_notes || "");
    return `
      <section class="panel panel-subsection">
        <div class="panel-header">
          <h2>Программа ученика</h2>
          <p>Укажите произведения, этюды и текущие задачи по этой специальности.</p>
        </div>
        <div class="program-box">
          <textarea id="program-notes" rows="6" placeholder="Например: Бах — Менуэт&#10;Черни — Этюд №1">${notes}</textarea>
          <div class="toolbar-actions">
            <button class="primary-button" type="button" id="program-save">Сохранить программу</button>
          </div>
        </div>
      </section>
    `;
  }

  function buildMonthView(data) {
    const cells = data.days
      .map(
        (item) => `
          <div class="journal-cell ${item.has_homework ? "journal-cell-homework" : ""}">
            <span class="journal-cell-day">
              <span class="journal-cell-daynum">${String(item.day).padStart(2, "0")}</span>
              <span class="journal-cell-weekday">${weekdayShort(item.date)}</span>
            </span>
            <small>${item.has_homework ? "Есть ДЗ" : "Обычный урок"}</small>
            <input data-date="${item.date}" value="${item.mark || ""}" maxlength="3" placeholder="-">
          </div>`
      )
      .join("");

    return `
      <div class="journal-summary">
        <div><span>Ученик</span><strong>${escapeHtml(data.specialization.student_name)}</strong></div>
        <div><span>Предмет</span><strong>${escapeHtml(data.specialization.subject_name)}</strong></div>
        <div><span>Период</span><strong>${escapeHtml(data.month_title)}</strong></div>
        <div><span>Средний балл</span><strong>${data.average || 0}</strong></div>
        <div><span>Пропуски</span><strong>${data.absences}</strong></div>
        <div><span>Уроков</span><strong>${data.lesson_count || 0}</strong></div>
      </div>
      <div class="journal-grid">${cells}</div>
      <p class="muted-line">Допустимые значения: 1, 2, 3, 4, 5, Н или формат 5/4 для двух оценок за день.</p>
      ${buildProgramSection(data)}
    `;
  }

  function buildSheetView(data) {
    const dayHeaders = data.sheet.days.map((day) => `<th>${day}</th>`).join("");
    const dayCols = data.sheet.days.map(() => `<col style="width: 56px">`).join("");
    const rows = (data.sheet.rows || [])
      .map((row) => {
        const marks = row.marks
          .map(
            (item) => `
              <td>
                <input
                  class="sheet-mark-input"
                  data-sheet-specialization="${row.specialization_id}"
                  data-date="${item.date}"
                  value="${escapeHtml(item.mark || "")}"
                  maxlength="3"
                  placeholder="-"
                >
              </td>`
          )
          .join("");
        return `
          <tr>
            <td class="sticky-col"><strong>${escapeHtml(row.student_name)}</strong></td>
            ${marks}
            <td>${row.lessons_count || 0}</td>
            <td>${row.average || "-"}</td>
          </tr>
        `;
      })
      .join("");

    return `
      <section class="panel panel-subsection">
        <div class="panel-header">
          <h2>Сетка журнала</h2>
          <p>Отдельная встроенная таблица. Прокрутка работает только при наведении на таблицу.</p>
        </div>
        <div class="scroll-table" aria-label="Сетка журнала">
          <div class="scroll-table-head-wrap">
            <table class="data-table sheet-table sheet-table-fixed scroll-table-head">
              <colgroup>
                <col style="width: 260px">
                ${dayCols}
                <col style="width: 120px">
                <col style="width: 120px">
              </colgroup>
              <thead>
                <tr>
                  <th class="sticky-col">Ученик</th>
                  ${dayHeaders}
                  <th>Кол-во уроков</th>
                  <th>Средний</th>
                </tr>
              </thead>
            </table>
          </div>
          <div class="scroll-table-body">
            <table class="data-table sheet-table sheet-table-fixed scroll-table-body-table">
              <colgroup>
                <col style="width: 260px">
                ${dayCols}
                <col style="width: 120px">
                <col style="width: 120px">
              </colgroup>
              <tbody>
                ${rows || '<tr><td colspan="99"><div class="empty-state">Нет данных для этой сетки.</div></td></tr>'}
              </tbody>
            </table>
          </div>
        </div>
      </section>
    `;
  }

  function buildQuarterView(data) {
    const rows = (data.quarters.rows || [])
      .map(
        (row) => `
          <tr>
            <td><strong>${escapeHtml(row.student_name)}</strong></td>
            <td><input class="quarter-mark-input" data-quarter-specialization="${row.specialization_id}" data-quarter="I" value="${escapeHtml(row.quarter_1 || "")}" maxlength="1" placeholder="-"></td>
            <td><input class="quarter-mark-input" data-quarter-specialization="${row.specialization_id}" data-quarter="II" value="${escapeHtml(row.quarter_2 || "")}" maxlength="1" placeholder="-"></td>
            <td><input class="quarter-mark-input" data-quarter-specialization="${row.specialization_id}" data-quarter="III" value="${escapeHtml(row.quarter_3 || "")}" maxlength="1" placeholder="-"></td>
            <td><input class="quarter-mark-input" data-quarter-specialization="${row.specialization_id}" data-quarter="IV" value="${escapeHtml(row.quarter_4 || "")}" maxlength="1" placeholder="-"></td>
            <td class="quarter-average"><strong>${row.year_average || "-"}</strong></td>
            <td><input class="quarter-mark-input" data-quarter-specialization="${row.specialization_id}" data-quarter="Y" value="${escapeHtml(row.year_grade || "")}" maxlength="1" placeholder="-"></td>
          </tr>
        `
      )
      .join("");

    return `
      <section class="panel panel-subsection">
        <div class="panel-header">
          <h2>Оценки за четверть</h2>
          <p>${escapeHtml(data.quarters.meta?.subject_name || "")} · учебный год ${escapeHtml(data.quarters.meta?.academic_year || "")}. Прокрутка только при наведении.</p>
        </div>
        <div class="scroll-table" aria-label="Оценки за четверть">
          <div class="scroll-table-head-wrap">
            <table class="data-table quarters-table scroll-table-head">
              <colgroup>
                <col style="width: 260px">
                <col style="width: 92px">
                <col style="width: 92px">
                <col style="width: 92px">
                <col style="width: 92px">
                <col style="width: 120px">
                <col style="width: 92px">
              </colgroup>
              <thead>
                <tr>
                  <th>Ученик</th>
                  <th>I</th>
                  <th>II</th>
                  <th>III</th>
                  <th>IV</th>
                  <th>Средний</th>
                  <th>Год</th>
                </tr>
              </thead>
            </table>
          </div>
          <div class="scroll-table-body">
            <table class="data-table quarters-table scroll-table-body-table">
              <colgroup>
                <col style="width: 260px">
                <col style="width: 92px">
                <col style="width: 92px">
                <col style="width: 92px">
                <col style="width: 92px">
                <col style="width: 120px">
                <col style="width: 92px">
              </colgroup>
              <tbody>
                ${rows || '<tr><td colspan="7"><div class="empty-state">Недостаточно оценок для четвертной сводки.</div></td></tr>'}
              </tbody>
            </table>
          </div>
        </div>
      </section>
    `;
  }

  function buildJournalCard(data) {
    let content = buildMonthView(data);
    if (journalTab === "sheet") {
      content = buildSheetView(data);
    } else if (journalTab === "quarters") {
      content = buildQuarterView(data);
    }
    return content;
  }

  async function saveProgramNotes() {
    const specialization = qs("#journal-specialization");
    const textarea = qs("#program-notes");
    if (!specialization || !textarea) {
      return;
    }
    const button = qs("#program-save");
    if (button) {
      button.disabled = true;
      button.textContent = "Сохранение...";
    }
    try {
      await fetchJson("/api/teacher/program/update", {
        method: "POST",
        headers: csrfHeaders(),
        body: csrfBody({
          specialization_id: specialization.value,
          program_notes: textarea.value,
        }),
      });
      await loadJournal();
    } finally {
      if (button) {
        button.disabled = false;
        button.textContent = "Сохранить программу";
      }
    }
  }

  function attachJournalHandlers(root) {
    qsa("input[data-date]", root).forEach((input) => {
      input.addEventListener("change", async () => {
        const specialization = qs("#journal-specialization");
        try {
          await fetchJson("/api/teacher/journal/update", {
            method: "POST",
            headers: csrfHeaders(),
            body: csrfBody({
              specialization_id: specialization.value,
              lesson_date: input.dataset.date,
              mark: input.value.trim().toUpperCase(),
            }),
          });
          loadJournal();
        } catch (_error) {
          input.classList.add("input-error");
          setTimeout(() => input.classList.remove("input-error"), 1200);
        }
      });
    });

    qsa(".sheet-mark-input", root).forEach((input) => {
      input.addEventListener("change", async () => {
        try {
          await fetchJson("/api/teacher/journal/update", {
            method: "POST",
            headers: csrfHeaders(),
            body: csrfBody({
              specialization_id: input.dataset.sheetSpecialization,
              lesson_date: input.dataset.date,
              mark: input.value.trim().toUpperCase(),
            }),
          });
          loadJournal();
        } catch (_error) {
          input.classList.add("input-error");
          setTimeout(() => input.classList.remove("input-error"), 1200);
        }
      });
    });

    qsa(".quarter-mark-input", root).forEach((input) => {
      input.addEventListener("change", async () => {
        const month = qs("#journal-month");
        try {
          await fetchJson("/api/teacher/quarter/update", {
            method: "POST",
            headers: csrfHeaders(),
            body: csrfBody({
              specialization_id: input.dataset.quarterSpecialization,
              quarter: input.dataset.quarter,
              grade: input.value.trim().toUpperCase(),
              month: month?.value || "",
            }),
          });
          loadJournal();
        } catch (_error) {
          input.classList.add("input-error");
          setTimeout(() => input.classList.remove("input-error"), 1200);
        }
      });
    });

    qs("#program-save", root)?.addEventListener("click", saveProgramNotes);

    qsa(".scroll-table", root).forEach((shell) => {
      const headWrap = qs(".scroll-table-head-wrap", shell);
      const bodyWrap = qs(".scroll-table-body", shell);
      if (!headWrap || !bodyWrap) {
        return;
      }
      bodyWrap.addEventListener("scroll", () => {
        headWrap.scrollLeft = bodyWrap.scrollLeft;
      });

      // Trap mouse wheel while pointer is over the table so the page doesn't scroll.
      if (!wheelTraps.has(bodyWrap)) {
        const onWheel = (event) => {
          // Only handle wheel when we are allowed to scroll this container.
          const canScrollY = bodyWrap.scrollHeight > bodyWrap.clientHeight;
          const canScrollX = bodyWrap.scrollWidth > bodyWrap.clientWidth;
          if (!canScrollX && !canScrollY) {
            return;
          }

          // Always keep scroll inside the table when cursor is over it.
          event.preventDefault();

          const deltaX = event.deltaX || 0;
          const deltaY = event.deltaY || 0;
          if (canScrollY) {
            bodyWrap.scrollTop += deltaY;
          }
          if (canScrollX) {
            // If the mouse wheel has only vertical delta but no horizontal,
            // holding Shift typically maps to horizontal scrolling (browser dependent).
            bodyWrap.scrollLeft += deltaX;
          }
        };

        const onEnter = () => bodyWrap.addEventListener("wheel", onWheel, { passive: false });
        const onLeave = () => bodyWrap.removeEventListener("wheel", onWheel);
        bodyWrap.addEventListener("mouseenter", onEnter);
        bodyWrap.addEventListener("mouseleave", onLeave);

        wheelTraps.set(bodyWrap, { onWheel, onEnter, onLeave });
      }
    });
  }

  async function loadJournal() {
    const root = qs("#journal-root");
    const specialization = qs("#journal-specialization");
    const month = qs("#journal-month");
    if (!root || !specialization || !month) {
      return;
    }
    root.innerHTML = '<div class="loading">Загрузка журнала...</div>';
    try {
      const params = new URLSearchParams({ specialization_id: specialization.value, month: month.value });
      const data = await fetchJson(`/api/teacher/journal?${params.toString()}`);
      syncJournalTabs();
      root.innerHTML = buildJournalCard(data);
      attachJournalHandlers(root);
    } catch (_error) {
      root.innerHTML = '<div class="empty-state">Не удалось загрузить журнал.</div>';
    }
  }

  function buildDiaryCard(data) {
    const monthGrid = (data.month_days || []).length
      ? data.month_days
          .map((item) => {
            const day = item.day || Number(item.date.slice(-2));
            const mark = item.mark ? item.mark : "-";
            return `
              <div class="journal-cell ${item.has_homework ? "journal-cell-homework" : ""}">
                <span class="journal-cell-day">
                  <span class="journal-cell-daynum">${String(day).padStart(2, "0")}</span>
                  <span class="journal-cell-weekday">${weekdayShort(item.date)}</span>
                </span>
                <small>${item.has_homework ? "Есть ДЗ" : "Урок"}</small>
                <input class="journal-mark-readonly" value="${escapeHtml(mark)}" readonly tabindex="-1" aria-label="Оценка">
              </div>
            `;
          })
          .join("")
      : '<div class="empty-state">В этом месяце пока нет отметок.</div>';

    const sheet = data.sheet;
    const sheetHtml =
      sheet && (sheet.rows || []).length
        ? (() => {
            const dayHeaders = (sheet.days || []).map((day) => `<th>${day}</th>`).join("");
            const dayCols = (sheet.days || []).map(() => `<col style="width: 56px">`).join("");
            const rows = (sheet.rows || [])
              .map((row) => {
                const marks = (row.marks || [])
                  .map(
                    (item) => `
                      <td>
                        <input class="sheet-mark-input sheet-mark-readonly" value="${escapeHtml(item.mark || "-")}" readonly tabindex="-1" aria-label="Оценка">
                      </td>`
                  )
                  .join("");
                return `
                  <tr>
                    <td class="sticky-col"><strong>${escapeHtml(row.subject_name)}</strong></td>
                    ${marks}
                    <td>${row.lessons_count || 0}</td>
                    <td>${row.average || "-"}</td>
                  </tr>
                `;
              })
              .join("");

            return `
              <section class="panel panel-subsection">
                <div class="panel-header">
                  <h2>Сетка</h2>
                </div>
                <div class="scroll-table" aria-label="Сетка по предметам">
                  <div class="scroll-table-head-wrap">
                    <table class="data-table sheet-table sheet-table-fixed scroll-table-head">
                      <colgroup>
                        <col style="width: 260px">
                        ${dayCols}
                        <col style="width: 120px">
                        <col style="width: 120px">
                      </colgroup>
                      <thead>
                        <tr>
                          <th class="sticky-col">Предмет</th>
                          ${dayHeaders}
                          <th>Кол-во уроков</th>
                          <th>Средний</th>
                        </tr>
                      </thead>
                    </table>
                  </div>
                  <div class="scroll-table-body">
                    <table class="data-table sheet-table sheet-table-fixed scroll-table-body-table">
                      <colgroup>
                        <col style="width: 260px">
                        ${dayCols}
                        <col style="width: 120px">
                        <col style="width: 120px">
                      </colgroup>
                      <tbody>
                        ${rows || '<tr><td colspan="99"><div class="empty-state">Нет данных для этой сетки.</div></td></tr>'}
                      </tbody>
                    </table>
                  </div>
                </div>
              </section>
            `;
          })()
        : "";

    const items = data.items.length
      ? data.items
          .map(
            (item) => `
              <article class="homework-card">
                <div class="homework-head">
                  <div class="chip-row">
                    <span class="tag">${escapeHtml(item.subject_name)}</span>
                    <span class="tag tag-soft">${item.due_date}</span>
                  </div>
                </div>
                <h3>${escapeHtml(item.title)}</h3>
                <p>${escapeHtml(item.description)}</p>
                <div class="homework-foot">
                  <span>${escapeHtml(item.teacher_name)}</span>
                  <button class="${item.student_done ? "success-button" : "ghost-button"}" data-homework="${item.id}">
                    ${item.student_done ? "Выполнено" : "Отметить выполненным"}
                  </button>
                </div>
                <div class="chip-row">
                  ${item.day_mark ? `<div class="grade-badge">В журнале: ${escapeHtml(item.day_mark)}</div>` : ""}
                  ${item.teacher_grade ? `<div class="grade-badge">Оценка за ДЗ: ${escapeHtml(item.teacher_grade)}</div>` : ""}
                </div>
              </article>`
          )
          .join("")
      : '<div class="empty-state">На выбранный месяц заданий нет.</div>';

    return `
      <section class="panel panel-subsection">
        <div class="panel-header">
          <h2>Журнал</h2>
        </div>
        <div class="journal-grid">${monthGrid}</div>
      </section>
      ${sheetHtml}
      <div class="homework-list">${items}</div>
    `;
  }

  async function loadDiary() {
    const root = qs("#diary-root");
    const specialization = qs("#diary-specialization");
    const month = qs("#diary-month");
    if (!root || !specialization || !month) {
      return;
    }
    root.innerHTML = '<div class="loading">Загрузка дневника...</div>';
    try {
      const params = new URLSearchParams({ specialization_id: specialization.value, month: month.value });
      const data = await fetchJson(`/api/student/diary?${params.toString()}`);
      root.innerHTML = buildDiaryCard(data);

      qsa("[data-homework]", root).forEach((button) => {
        button.addEventListener("click", async () => {
          await fetchJson("/api/student/homework/toggle", {
            method: "POST",
            headers: csrfHeaders(),
            body: csrfBody({ homework_id: button.dataset.homework }),
          });
          loadDiary();
        });
      });
    } catch (_error) {
      root.innerHTML = '<div class="empty-state">Не удалось загрузить дневник.</div>';
    }
  }

  function setupTeacherJournal() {
    const monthInput = qs("#journal-month");
    if (!monthInput) {
      return;
    }
    qs("[data-shift-month='-1']")?.addEventListener("click", () => {
      monthInput.value = shiftMonth(monthInput.value, -1);
      loadJournal();
    });
    qs("[data-shift-month='1']")?.addEventListener("click", () => {
      monthInput.value = shiftMonth(monthInput.value, 1);
      loadJournal();
    });
    qs("[data-current-month]")?.addEventListener("click", () => {
      monthInput.value = new Date().toISOString().slice(0, 7);
      loadJournal();
    });
    qs("#journal-specialization")?.addEventListener("change", loadJournal);
    monthInput.addEventListener("change", loadJournal);
    qsa(".journal-tab").forEach((button) => {
      button.addEventListener("click", () => {
        journalTab = button.dataset.journalTab;
        syncJournalTabs();
        loadJournal();
      });
    });
    syncJournalTabs();
    loadJournal();
  }

  function setupStudentDiary() {
    const monthInput = qs("#diary-month");
    if (!monthInput) {
      return;
    }
    qs("[data-shift-month='-1']")?.addEventListener("click", () => {
      monthInput.value = shiftMonth(monthInput.value, -1);
      loadDiary();
    });
    qs("[data-shift-month='1']")?.addEventListener("click", () => {
      monthInput.value = shiftMonth(monthInput.value, 1);
      loadDiary();
    });
    qs("[data-current-month]")?.addEventListener("click", () => {
      monthInput.value = new Date().toISOString().slice(0, 7);
      loadDiary();
    });
    qs("#diary-specialization")?.addEventListener("change", loadDiary);
    monthInput.addEventListener("change", loadDiary);
    loadDiary();
  }

  setActiveNav();
  setupFlash();
  setupConfirmForms();
  setupFilters();
  setupInviteRoleForm();

  if (page === "teacher-journal-page") {
    setupTeacherJournal();
  }

  if (page === "student-diary-page") {
    setupStudentDiary();
  }
})();
