// ============================================================
// SHORTCUTS + API HELPER
// ============================================================
const $ = (sel) => document.querySelector(sel);

async function api(url, options = {}) {
    const res = await fetch(url, {
        headers: { "Content-Type": "application/json" },
        ...options
    });
    return res.json();
}

function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
}

// Clean SVG cross icon (replaces the trash emoji)
const CROSS_ICON = `
    <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16"
         viewBox="0 0 24 24" fill="none" stroke="currentColor"
         stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
        <line x1="18" y1="6" x2="6" y2="18"></line>
        <line x1="6" y1="6" x2="18" y2="18"></line>
    </svg>
`;

// Convert a small subset of markdown (bold, italic, newlines) to HTML.
// User-supplied text is escaped first.
function formatAiReply(text) {
    return escapeHtml(text)
        .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
        .replace(/_(.+?)_/g, "<em>$1</em>")
        .replace(/\n/g, "<br>");
}

// ============================================================
// TABS — scroll to the matching section
// ============================================================
const tabs = document.querySelectorAll(".tab");
tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
        tabs.forEach((t) => t.classList.remove("active"));
        tab.classList.add("active");
        document.getElementById(tab.dataset.target)
                .scrollIntoView({ behavior: "smooth" });
    });
});

// ============================================================
// SUBJECTS
// ============================================================
async function loadSubjects() {
    const subjects = await api("/api/subjects");
    const list = $("#subject-list");
    list.innerHTML = "";
    subjects.forEach((s) => {
        const div = document.createElement("div");
        div.className = "subject-card";
        div.innerHTML = `
            <h4>${escapeHtml(s.name)}</h4>
            <p>${escapeHtml(s.description || "No description")}</p>
            <button class="delete-btn" title="Delete">${CROSS_ICON}</button>
        `;
        div.querySelector(".delete-btn").addEventListener("click", async () => {
            await api(`/api/subjects/${s.id}`, { method: "DELETE" });
            loadSubjects();
        });
        list.appendChild(div);
    });
}

$("#subject-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const name = $("#subject-name").value.trim();
    const description = $("#subject-desc").value.trim();
    if (!name) return;

    await api("/api/subjects", {
        method: "POST",
        body: JSON.stringify({ name, description })
    });
    e.target.reset();
    loadSubjects();
});

// ============================================================
// TASKS — with live overdue/upcoming labels from backend
// ============================================================
async function loadTasks() {
    const tasks = await api("/api/tasks");
    const list = $("#task-list");
    list.innerHTML = "";
    tasks.forEach((t) => {
        const li = document.createElement("li");
        li.className = "task-item" + (t.done ? " done" : "");

        const statusClass = t.status ? `due-${t.status}` : "";
        const label = t.label || (t.due ? `Due: ${t.due}` : "No due date");

        li.innerHTML = `
            <button class="task-toggle">${t.done ? "✅" : "⬜"}</button>
            <span class="task-title">${escapeHtml(t.title)}</span>
            <span class="task-due ${statusClass}">${escapeHtml(label)}</span>
            <button class="task-delete" title="Delete">${CROSS_ICON}</button>
        `;

        li.querySelector(".task-toggle").addEventListener("click", async () => {
            await api(`/api/tasks/${t.id}`, { method: "PATCH" });
            loadTasks();
        });
        li.querySelector(".task-delete").addEventListener("click", async () => {
            await api(`/api/tasks/${t.id}`, { method: "DELETE" });
            loadTasks();
        });
        list.appendChild(li);
    });
}

$("#task-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const title = $("#task-title").value.trim();
    const due = $("#task-due").value;
    if (!title) return;

    await api("/api/tasks", {
        method: "POST",
        body: JSON.stringify({ title, due })
    });
    e.target.reset();
    loadTasks();
});

// Update the "Today is ..." label in the Work section
function updateTodayLabel() {
    const el = $("#work-today");
    if (!el) return;

    const now = new Date();
    const dateStr = now.toLocaleDateString(undefined, {
        weekday: "long",
        year: "numeric",
        month: "long",
        day: "numeric"
    });
    const timeStr = now.toLocaleTimeString(undefined, {
        hour: "2-digit",
        minute: "2-digit"
    });

    el.textContent = `Today is ${dateStr} — ${timeStr}`;
}

updateTodayLabel();
setInterval(updateTodayLabel, 30000);

// ============================================================
// FLASHCARDS — flip cards
// ============================================================
async function loadFlashcards() {
    const cards = await api("/api/flashcards");
    const list = $("#card-list");
    list.innerHTML = "";

    cards.forEach((c) => {
        const wrapper = document.createElement("div");
        wrapper.className = "flashcard-wrapper";
        wrapper.dataset.id = c.id;

        wrapper.innerHTML = `
            <div class="flashcard-item" tabindex="0" role="button"
                 aria-label="Flashcard: click to reveal answer">
                <div class="flashcard-inner">
                    <div class="flashcard-face flashcard-front">
                        <span class="flashcard-label">Question</span>
                        <span class="flashcard-content">${escapeHtml(c.front)}</span>
                        <span class="flashcard-hint">Click to see answer</span>
                    </div>
                    <div class="flashcard-face flashcard-back">
                        <span class="flashcard-label">Answer</span>
                        <span class="flashcard-content">${escapeHtml(c.back)}</span>
                        <span class="flashcard-hint">Click to see question</span>
                    </div>
                </div>
            </div>
            <button class="flashcard-delete" title="Delete">${CROSS_ICON}</button>
        `;

        const item = wrapper.querySelector(".flashcard-item");
        const toggle = () => item.classList.toggle("flipped");

        item.addEventListener("click", toggle);
        item.addEventListener("keydown", (e) => {
            if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                toggle();
            }
        });

        wrapper.querySelector(".flashcard-delete")
            .addEventListener("click", async (e) => {
                e.stopPropagation();
                await api(`/api/flashcards/${c.id}`, { method: "DELETE" });
                loadFlashcards();
            });

        list.appendChild(wrapper);
    });
}

$("#flashcard-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const front = $("#card-front").value.trim();
    const back = $("#card-back").value.trim();
    if (!front || !back) return;

    await api("/api/flashcards", {
        method: "POST",
        body: JSON.stringify({ front, back })
    });
    e.target.reset();
    loadFlashcards();
});

// ============================================================
// AI ASSISTANT PANEL
// ============================================================
const aiPanel    = $("#ai-panel");
const aiMessages = $("#ai-messages");
const aiForm     = $("#ai-form");
const aiInput    = $("#ai-input");

function openAiPanel() {
    aiPanel.classList.add("open");
    setTimeout(() => aiInput.focus(), 300);
}

function closeAiPanel() {
    aiPanel.classList.remove("open");
}

$("#ai-btn").addEventListener("click", () => {
    aiPanel.classList.contains("open") ? closeAiPanel() : openAiPanel();
});

$("#ai-close").addEventListener("click", closeAiPanel);

document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeAiPanel();
});

function appendAiMessage(text, isUser) {
    const div = document.createElement("div");
    div.className = "ai-message " + (isUser ? "ai-user" : "ai-bot");
    if (isUser) {
        div.textContent = text;
    } else {
        div.innerHTML = formatAiReply(text);
    }
    aiMessages.appendChild(div);
    aiMessages.scrollTop = aiMessages.scrollHeight;
    return div;
}

aiForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const message = aiInput.value.trim();
    if (!message) return;

    appendAiMessage(message, true);
    aiInput.value = "";

    const typing = appendAiMessage("…", false);
    typing.classList.add("ai-typing");

    try {
        const res = await api("/api/ai", {
            method: "POST",
            body: JSON.stringify({ message })
        });
        typing.remove();
        appendAiMessage(res.reply || "Sorry, I couldn't respond.", false);
    } catch {
        typing.remove();
        appendAiMessage("⚠️ Something went wrong. Please try again.", false);
    }
});

// ============================================================
// HELP MODAL
// ============================================================
$("#help-btn").addEventListener("click", () => {
    $("#help-modal").classList.remove("hidden");
});
$("#help-close").addEventListener("click", () => {
    $("#help-modal").classList.add("hidden");
});

// ============================================================
// BACKGROUND THEME SWITCHER
// ============================================================
const themeSelect = $("#theme-select");

themeSelect.addEventListener("change", () => {
    if (themeSelect.value) {
        document.body.dataset.theme = themeSelect.value;
    } else {
        delete document.body.dataset.theme;
    }
    localStorage.setItem("studyhub-theme", themeSelect.value);
});

const savedTheme = localStorage.getItem("studyhub-theme");
if (savedTheme) {
    themeSelect.value = savedTheme;
    document.body.dataset.theme = savedTheme;
}

// ============================================================
// INITIAL LOAD
// ============================================================
loadSubjects();
loadTasks();
loadFlashcards();