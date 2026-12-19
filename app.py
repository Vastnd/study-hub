# ============================================================
# STUDY HUB — Flask Backend
# Stores everything in a simple data.json file.
# ============================================================
from flask import Flask, render_template, request, jsonify
from datetime import datetime, date, timedelta
import json, os, random, time, re

app = Flask(__name__)

DATA_FILE = os.path.join(os.path.dirname(__file__), "data.json")
DEFAULT_DATA = {"subjects": [], "tasks": [], "flashcards": []}


# ---------- Storage helpers ----------
def load_data():
    """Load the whole database from data.json (or return empty defaults)."""
    if not os.path.exists(DATA_FILE):
        return json.loads(json.dumps(DEFAULT_DATA))   # deep copy
    with open(DATA_FILE) as f:
        return json.load(f)


def save_data(data):
    """Persist the database back to data.json."""
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)


def new_id():
    """Simple unique id generator (milliseconds timestamp)."""
    return int(time.time() * 1000)


# ============================================================
# DATE / TASK STATUS HELPERS
# ============================================================
def parse_due_date(due_str):
    if not due_str:
        return None
    try:
        return datetime.strptime(due_str.strip(), "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def enrich_task(task, today=None):
    """Add status, days_until and a human label based on today's date."""
    if today is None:
        today = date.today()

    due = parse_due_date(task.get("due", ""))
    enriched = dict(task)

    if due is None:
        enriched["status"] = "no_due"
        enriched["days_until"] = None
        enriched["label"] = "No due date"
        enriched["due_date"] = None
    else:
        days_until = (due - today).days
        enriched["days_until"] = days_until
        enriched["due_date"] = due.isoformat()

        if days_until < 0:
            n = abs(days_until)
            enriched["status"] = "overdue"
            enriched["label"] = (
                f"Overdue by {n} day{'s' if n != 1 else ''} — due {due.isoformat()}"
            )
        elif days_until == 0:
            enriched["status"] = "today"
            enriched["label"] = f"Due today — {due.isoformat()}"
        elif days_until == 1:
            enriched["status"] = "tomorrow"
            enriched["label"] = f"Due tomorrow — {due.isoformat()}"
        elif days_until == 2:
            enriched["status"] = "in_2_days"
            enriched["label"] = f"Due in 2 days — {due.isoformat()}"
        elif days_until == 3:
            enriched["status"] = "in_3_days"
            enriched["label"] = f"Due in 3 days — {due.isoformat()}"
        else:
            enriched["status"] = "upcoming"
            enriched["label"] = f"Due in {days_until} days — {due.isoformat()}"

    if task.get("done"):
        enriched["status"] = "done"
        if due is not None:
            enriched["label"] = f"Completed — was due {due.isoformat()}"
        else:
            enriched["label"] = "Completed"

    return enriched


STATUS_PRIORITY = {
    "overdue": 0,
    "today": 1,
    "tomorrow": 2,
    "in_2_days": 3,
    "in_3_days": 4,
    "upcoming": 5,
    "no_due": 6,
    "done": 7,
}


def enrich_tasks(tasks, sort=True):
    today = date.today()
    enriched = [enrich_task(t, today) for t in tasks]

    if sort:
        def sort_key(t):
            done = 1 if t.get("done") else 0
            priority = STATUS_PRIORITY.get(t.get("status"), 99)
            days = t.get("days_until")
            days_key = 9999 if days is None else days
            return (done, priority, days_key, t.get("id", 0))

        enriched.sort(key=sort_key)

    return enriched


# ============================================================
# AI TOPIC HELPERS
# ============================================================
def extract_topic(text):
    """Pull a subject/topic out of common question patterns."""
    t = text.strip()
    patterns = [
        r"^(?:can you\s+)?(?:please\s+)?tell me (?:about|on)\s+(.+?)[?.!]*$",
        r"^(?:can you\s+)?(?:please\s+)?tell me\s+(.+?)[?.!]*$",
        r"^(?:what do you know about|do you know about|information about|info (?:about|on))\s+(.+?)[?.!]*$",
        r"^(?:what is|what's|what are)\s+(.+?)[?.!]*$",
        r"^(?:explain|describe|define)\s+(.+?)[?.!]*$",
        r"^(?:notes? (?:about|on))\s+(.+?)[?.!]*$",
        r"^(?:help (?:me )?(?:with|on|about))\s+(.+?)[?.!]*$",
        r"^(?:study)\s+(.+?)[?.!]*$",
        r"^(?:about)\s+(.+?)[?.!]*$",
    ]
    for p in patterns:
        m = re.match(p, t, re.IGNORECASE)
        if m:
            topic = m.group(1).strip(" ?!.")
            if topic:
                return topic
    return None


def search_topic(topic, subjects, tasks, cards):
    """Search subjects, tasks and flashcards for a topic."""
    topic_l = topic.lower().strip(" ?!.")

    subj = [s for s in subjects
            if topic_l in s["name"].lower()
            or topic_l in s.get("description", "").lower()]
    tsk = [t for t in tasks if topic_l in t["title"].lower()]
    crd = [c for c in cards
           if topic_l in c["front"].lower() or topic_l in c["back"].lower()]

    if subj or tsk or crd:
        return subj, tsk, crd

    stop = {"the", "and", "for", "with", "about", "what", "tell", "explain",
            "study", "help", "notes", "info", "information", "me", "my",
            "is", "are", "on", "of", "to", "a", "an", "do", "know", "can",
            "you", "please"}
    words = [w for w in re.findall(r"[a-z0-9]+", topic_l)
             if len(w) > 2 and w not in stop]

    for w in words:
        subj = [s for s in subjects
                if w in s["name"].lower()
                or w in s.get("description", "").lower()]
        tsk = [t for t in tasks if w in t["title"].lower()]
        crd = [c for c in cards
               if w in c["front"].lower() or w in c["back"].lower()]
        if subj or tsk or crd:
            return subj, tsk, crd

    return [], [], []


def build_topic_reply(subj, tsk, crd, topic):
    """Build a reply from matched subjects/tasks/flashcards, or say no info."""
    # A subject matched by name but has no actual info anywhere
    if subj and not tsk and not crd:
        has_any_info = any(s.get("description", "").strip() for s in subj)
        if not has_any_info:
            names = ", ".join(f"**{s['name']}**" for s in subj)
            return (
                f"Sorry, I can't reply about {names} because there is no relative "
                f"information on that subject yet. Add a description, a task, or a "
                f"flashcard about it first."
            )

    if not subj and not tsk and not crd:
        return (
            f"Sorry, I can't reply because there is no information on "
            f"**{topic}** in your Study Hub. Add a subject, task, or flashcard "
            f"related to it first."
        )

    lines = [f"🔎 **Information on: {topic}**\n"]

    for s in subj:
        lines.append(f"📚 **{s['name']}**")
        if s.get("description", "").strip():
            lines.append(s["description"])
        lines.append("")

    if tsk:
        lines.append("📋 **Related tasks:**")
        for t in tsk:
            lines.append(f"• **{t['title']}** — {t.get('label', t.get('due', 'No due date'))}")
        lines.append("")

    if crd:
        lines.append("🃏 **Related flashcards:**")
        for c in crd:
            lines.append(f"• **{c['front']}** → {c['back']}")
        lines.append("")

    return "\n".join(lines).strip()


# ---------- Page ----------
@app.route("/")
def index():
    return render_template("index.html")


# ============================================================
# SUBJECTS API
# ============================================================
@app.route("/api/subjects", methods=["GET"])
def get_subjects():
    return jsonify(load_data()["subjects"])


@app.route("/api/subjects", methods=["POST"])
def add_subject():
    body = request.get_json()
    name = body.get("name", "").strip()
    if not name:
        return jsonify({"error": "Name required"}), 400
    data = load_data()
    subject = {"id": new_id(), "name": name,
               "description": body.get("description", "").strip()}
    data["subjects"].append(subject)
    save_data(data)
    return jsonify(subject), 201


@app.route("/api/subjects/<int:sid>", methods=["DELETE"])
def delete_subject(sid):
    data = load_data()
    data["subjects"] = [s for s in data["subjects"] if s["id"] != sid]
    save_data(data)
    return jsonify({"ok": True})


# ============================================================
# TASKS API (Work tab)
# ============================================================
@app.route("/api/tasks", methods=["GET"])
def get_tasks():
    data = load_data()
    return jsonify(enrich_tasks(data["tasks"]))


@app.route("/api/tasks", methods=["POST"])
def add_task():
    body = request.get_json()
    title = body.get("title", "").strip()
    if not title:
        return jsonify({"error": "Title required"}), 400
    data = load_data()
    task = {"id": new_id(), "title": title,
            "due": body.get("due", ""), "done": False}
    data["tasks"].append(task)
    save_data(data)
    return jsonify(task), 201


@app.route("/api/tasks/<int:tid>", methods=["PATCH"])
def toggle_task(tid):
    """Flip done/undone."""
    data = load_data()
    for t in data["tasks"]:
        if t["id"] == tid:
            t["done"] = not t["done"]
            save_data(data)
            return jsonify(t)
    return jsonify({"error": "Not found"}), 404


@app.route("/api/tasks/<int:tid>", methods=["DELETE"])
def delete_task(tid):
    data = load_data()
    data["tasks"] = [t for t in data["tasks"] if t["id"] != tid]
    save_data(data)
    return jsonify({"ok": True})


# ============================================================
# FLASHCARDS API (Learn tab)
# ============================================================
@app.route("/api/flashcards", methods=["GET"])
def get_flashcards():
    return jsonify(load_data()["flashcards"])


@app.route("/api/flashcards", methods=["POST"])
def add_flashcard():
    body = request.get_json()
    front = body.get("front", "").strip()
    back = body.get("back", "").strip()
    if not front or not back:
        return jsonify({"error": "Front and back required"}), 400
    data = load_data()
    card = {"id": new_id(), "front": front, "back": back}
    data["flashcards"].append(card)
    save_data(data)
    return jsonify(card), 201


@app.route("/api/flashcards/<int:cid>", methods=["DELETE"])
def delete_flashcard(cid):
    data = load_data()
    data["flashcards"] = [c for c in data["flashcards"] if c["id"] != cid]
    save_data(data)
    return jsonify({"ok": True})


# ============================================================
# SIMPLE AI ASSISTANT
# Uses ONLY data the user entered (subjects, tasks, flashcards).
# ============================================================
@app.route("/api/ai", methods=["POST"])
def ai_assistant():
    body = request.get_json(silent=True) or {}
    msg = (body.get("message") or "").strip()
    if not msg:
        return jsonify({"reply": "Ask me something about your studies!"})

    data = load_data()
    subjects = data.get("subjects", [])
    tasks_raw = data.get("tasks", [])
    cards = data.get("flashcards", [])

    now = datetime.now()
    today = now.date()
    tasks = enrich_tasks(tasks_raw, sort=True)

    text = msg.lower()

    # ---------- Help ----------
    if any(w in text for w in ["help", "what can you do", "how do you"]):
        return jsonify({"reply": (
            "I'm a simple study assistant. I can:\n\n"
            "• 📝 **Make notes** from your flashcards — say *'make notes'*\n"
            "• 📅 **Build a study plan** using today's date/time and due dates — say *'study plan'*\n"
            "• 🔴 **Show overdue tasks** — say *'what is overdue?'*\n"
            "• 🟠 **Show tasks due today / tomorrow** — say *'due today'* or *'due tomorrow'*\n"
            "• 🔎 **Answer questions** about your subjects — say *'tell me about <subject name>'*\n"
            "• 📋 **List your tasks / subjects / flashcards**\n\n"
            "I only use information you've entered on this page. If I don't have info on "
            "a subject, I'll tell you I can't reply."
        )})

    # ---------- Greeting ----------
    if any(w in text for w in ["hello", "hi ", "hey", "greetings", "good morning", "good evening"]):
        return jsonify({"reply": (
            "Hello! 👋 I can help you with notes from your flashcards, "
            "a study plan based on today's date and your due dates, and questions about your subjects. "
            "What would you like?"
        )})

    # ---------- Study plan ----------
    if any(w in text for w in ["plan", "schedule", "timetable", "what should i study", "what to study"]):
        undone = [t for t in tasks if not t.get("done")]
        if not undone:
            return jsonify({"reply": (
                "You have no pending tasks. Add tasks with due dates in the **Work** tab "
                "and I'll build a study plan using today's date and time."
            )})

        buckets = {
            "overdue": [], "today": [], "tomorrow": [],
            "in_2_days": [], "in_3_days": [], "upcoming": [], "no_due": [],
        }
        for t in undone:
            st = t.get("status", "no_due")
            if st in buckets:
                buckets[st].append(t)
            else:
                buckets["upcoming"].append(t)

        lines = [
            f"📅 **Study Plan for {today.strftime('%A, %d %B %Y')}**",
            f"_Current time: {now.strftime('%H:%M')}_",
            ""
        ]

        def add_bucket(key, title, emoji):
            if buckets[key]:
                lines.append(f"{emoji} **{title}**")
                for t in buckets[key]:
                    due = t.get("due", "")
                    if key == "overdue":
                        n = abs(t.get("days_until", 0))
                        lines.append(
                            f"• **{t['title']}** — overdue by {n} day{'s' if n != 1 else ''} (was due {due})"
                        )
                    elif key == "today":
                        lines.append(f"• **{t['title']}** — due today ({due})")
                    elif key == "tomorrow":
                        lines.append(f"• **{t['title']}** — due tomorrow ({due})")
                    elif key == "in_2_days":
                        lines.append(f"• **{t['title']}** — due in 2 days ({due})")
                    elif key == "in_3_days":
                        lines.append(f"• **{t['title']}** — due in 3 days ({due})")
                    elif key == "upcoming":
                        d = t.get("days_until")
                        lines.append(f"• **{t['title']}** — due in {d} days ({due})")
                    else:
                        lines.append(f"• **{t['title']}** — no due date")
                lines.append("")

        add_bucket("overdue", "Overdue — fix these first!", "🔴")
        add_bucket("today", "Due Today", "🟠")
        add_bucket("tomorrow", "Due Tomorrow", "🟡")
        add_bucket("in_2_days", "Due in 2 Days", "🔵")
        add_bucket("in_3_days", "Due in 3 Days", "🟢")
        add_bucket("upcoming", "Later", "⚪")
        add_bucket("no_due", "No Due Date", "⚫")

        if buckets["overdue"]:
            names = ", ".join(f"**{t['title']}**" for t in buckets["overdue"][:3])
            lines.append(f"👉 **Priority:** Start with your overdue tasks first ({names}).")
        elif buckets["today"]:
            names = ", ".join(f"**{t['title']}**" for t in buckets["today"][:3])
            lines.append(f"👉 **Priority:** Focus on today's tasks ({names}).")
        elif buckets["tomorrow"]:
            names = ", ".join(f"**{t['title']}**" for t in buckets["tomorrow"][:3])
            lines.append(f"👉 **Priority:** You're caught up for today. Prepare for tomorrow ({names}).")
        else:
            lines.append("🎉 **You're all caught up for now!** Great work.")

        done_count = len([t for t in tasks if t.get("done")])
        pending_count = len(undone)
        lines.append(f"\n_Progress: {done_count} done, {pending_count} pending_")
        return jsonify({"reply": "\n".join(lines)})

    # ---------- Overdue ----------
    if "overdue" in text:
        overdue = [t for t in tasks if t.get("status") == "overdue" and not t.get("done")]
        if not overdue:
            return jsonify({"reply": (
                f"🎉 You have no overdue tasks as of {today.strftime('%A, %d %B %Y')}."
            )})
        lines = [f"🔴 **Overdue Tasks** (as of {today.strftime('%d %B %Y')})\n"]
        for t in overdue:
            n = abs(t.get("days_until", 0))
            lines.append(
                f"• **{t['title']}** — overdue by {n} day{'s' if n != 1 else ''} (was due {t.get('due','')})"
            )
        lines.append("\n👉 Start with the most overdue task first.")
        return jsonify({"reply": "\n".join(lines)})

    # ---------- Due today ----------
    if ("due today" in text) or ("today" in text and any(w in text for w in ["due", "task", "tasks", "work", "assignment"])):
        todays = [t for t in tasks if t.get("status") == "today" and not t.get("done")]
        if not todays:
            return jsonify({"reply": f"🟠 Nothing is due today ({today.strftime('%d %B %Y')})."})
        lines = [f"🟠 **Due Today** ({today.strftime('%d %B %Y')})\n"]
        for t in todays:
            lines.append(f"• **{t['title']}** — due today ({t.get('due','')})")
        return jsonify({"reply": "\n".join(lines)})

    # ---------- Due tomorrow ----------
    if "tomorrow" in text:
        tomorrow_tasks = [t for t in tasks if t.get("status") == "tomorrow" and not t.get("done")]
        if not tomorrow_tasks:
            return jsonify({"reply": (
                f"🟡 Nothing is due tomorrow ({(today + timedelta(days=1)).strftime('%d %B %Y')})."
            )})
        lines = [f"🟡 **Due Tomorrow** ({(today + timedelta(days=1)).strftime('%d %B %Y')})\n"]
        for t in tomorrow_tasks:
            lines.append(f"• **{t['title']}** — due tomorrow ({t.get('due','')})")
        return jsonify({"reply": "\n".join(lines)})

    # ---------- Generic task list ----------
    if any(w in text for w in ["task", "tasks", "work", "due"]):
        if not tasks:
            return jsonify({"reply": "You haven't added any tasks yet. Use the **Work** tab."})
        lines = [f"📋 **Your Tasks** (as of {today.strftime('%d %B %Y')})\n"]
        for t in tasks:
            status_emoji = "✅" if t.get("done") else "⬜"
            label = t.get("label", "")
            lines.append(f"{status_emoji} **{t['title']}** — {label}")
        return jsonify({"reply": "\n".join(lines)})

    # ---------- Generic flashcards list ----------
    if any(w in text for w in ["flashcard", "flashcards", "card", "cards"]):
        if not cards:
            return jsonify({"reply": "You haven't added any flashcards yet. Use the **Learn** tab."})
        lines = ["🃏 **Your Flashcards**\n"]
        for i, c in enumerate(cards, 1):
            lines.append(f"{i}. {c['front']} → {c['back']}")
        return jsonify({"reply": "\n".join(lines)})

    # ---------- Generic subjects list ----------
    if any(w in text for w in ["subject", "subjects"]):
        if not subjects:
            return jsonify({"reply": "You haven't added any subjects yet. Use the **Subjects** tab."})
        lines = ["📚 **Your Subjects**\n"]
        for s in subjects:
            desc = f" — {s['description']}" if s.get("description") else ""
            lines.append(f"• **{s['name']}**{desc}")
        return jsonify({"reply": "\n".join(lines)})

    # ---------- Direct subject name match ----------
    for s in subjects:
        if re.search(r"\b" + re.escape(s["name"].lower()) + r"\b", text):
            desc = s.get("description", "").strip()
            related_tasks = [t for t in tasks if s["name"].lower() in t["title"].lower()]
            related_cards = [
                c for c in cards
                if s["name"].lower() in c["front"].lower()
                or s["name"].lower() in c["back"].lower()
            ]

            if not desc and not related_tasks and not related_cards:
                return jsonify({"reply": (
                    f"Sorry, I can't reply about **{s['name']}** because there is no "
                    f"relative information on that subject yet. Add a description, a task, "
                    f"or a flashcard about it first."
                )})

            reply = f"📚 **{s['name']}**"
            if desc:
                reply += f"\n\n{desc}"
            if related_tasks:
                reply += "\n\n**Related tasks:**\n"
                for t in related_tasks:
                    reply += f"• {t['title']} — {t.get('label', '')}\n"
            if related_cards:
                reply += "\n\n**Related flashcards:**\n"
                for c in related_cards:
                    reply += f"• {c['front']} → {c['back']}\n"
            return jsonify({"reply": reply.strip()})

    # ---------- Topic question (e.g. "what is biology?", "tell me about X") ----------
    topic = extract_topic(msg)
    if topic:
        topic_low = topic.lower()
        # Don't hijack generic system commands
        if topic_low not in ("subjects", "my subjects", "tasks", "my tasks",
                             "flashcards", "my flashcards", "study plan"):
            subj, tsk, crd = search_topic(topic, subjects, tasks, cards)
            return jsonify({"reply": build_topic_reply(subj, tsk, crd, topic)})

    # ---------- Notes from flashcards ----------
    if any(w in text for w in ["note", "notes", "summarize", "summary", "summarise"]):
        if not cards:
            return jsonify({"reply": (
                "You don't have any flashcards yet. Add some in the **Learn** tab "
                "and I'll turn them into notes."
            )})
        lines = ["📝 **Notes from your flashcards**\n"]
        for i, c in enumerate(cards, 1):
            lines.append(f"{i}. **{c['front']}** → {c['back']}")
        lines.append(f"\n_Total: {len(cards)} flashcards_")
        return jsonify({"reply": "\n".join(lines)})

    # ---------- Fallback: treat as unknown subject/topic ----------
    pending = len([t for t in tasks if not t.get("done")])
    overdue_count = len([t for t in tasks if t.get("status") == "overdue" and not t.get("done")])
    return jsonify({"reply": (
        f"Sorry, I can't reply about that because there is no relative information on "
        f"that subject in your Study Hub.\n\n"
        f"_Your current data (as of {today.strftime('%A, %d %B %Y')} {now.strftime('%H:%M')}):_\n"
        f"📚 Subjects: {len(subjects)}\n"
        f"📋 Tasks: {len(tasks)} ({pending} pending, {overdue_count} overdue)\n"
        f"🃏 Flashcards: {len(cards)}\n\n"
        "Try asking:\n"
        "• 'Make notes from my flashcards'\n"
        "• 'Create a study plan'\n"
        "• 'What is overdue?'\n"
        "• 'Tell me about [subject name]'\n"
        "• 'Help'"
    )})


if __name__ == "__main__":
    app.run(debug=True)