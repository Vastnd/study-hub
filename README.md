# Study Hub — Team Red Cloud

An all-in-one study space built for the **GlenTech Summit I — AI Hackathon**. Study Hub brings subjects, work tracking, flashcards, and a rule-based AI study assistant together into one connected web app so students know what to study next.



## Who This Is For & The Problem

Our student is a **6th grader** who struggles with **memorizing information** and **forgets deadlines**. Study Hub gives them one place to store subject details, track work and due dates, review flashcards, and get an AI helper that builds a study plan and turns flashcards into notes.



## Features

- **Subjects:** Add and view subject cards with short descriptions, and delete them when no longer needed.
- **Work:** Add tasks with due dates. Tasks are automatically labelled using the current date and time (*Overdue by X days*, *Due today*, *Due tomorrow*, *Due in 2/3 days*), sorted by urgency, and can be toggled done/undone.
- **Learn:** Add flashcards (question and answer) that flip when clicked — click once to reveal the answer, click again to see the question.
- **AI Helper:** A rule-based assistant using only the student's entered data to make notes from flashcards, build a study plan from task due dates, list overdue/upcoming tasks, and answer subject questions — and honestly says when there is no information on a subject.
- **Progress:** Completed and pending task counts are tracked, saved in `data.json`, and persist after a page refresh.
- **Themes:** 5 muted background colour options saved in browser local storage.



## How the Parts Work Together

All sections share one connected backend stored in `data.json`:

- **Subjects** keep specific information (for example, which units are included in each subject).
- **Work** organizes tasks along with their due dates and calculates overdue/upcoming statuses against the current date and time.
- **Learn** stores flashcards for revising and reviewing information.
- **AI Helper** connects all three: it reads subjects, tasks, and flashcards together to generate study plans, notes, and subject answers.


## Honest AI Disclosure

We want to be transparent about how this project was built:

- What AI tools helped build: AI tools wrote the JavaScript code in our program, helped debug and fix errors in our base code, and assisted with drafting parts of the rule-based response logic and documentation.

- What our team did ourselves: We wrote the base code ourselves, chose the 6th-grade student pain point (memorizing and forgetting deadlines), designed the workflow and sections, connected the features, tested the app, checked AI responses for mistakes, and can explain how the project and AI logic work.

- No hardcoded AI content: AI replies are generated live from the user's own entered data, not fixed pre-written replies.


## Tech Stack

- **Backend:** Python (Flask)
- **Frontend:** HTML, CSS, Vanilla JavaScript
- **Storage:** Local `data.json` file



## How to Run Locally

1. Install Python 3 and Flask:
   ```bash
   pip install -r requirements.txt
