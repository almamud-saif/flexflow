# FlexFlow — Intelligent Freelance Platform

**Live demo:** https://flexflow-almamud.onrender.com  
Demo login: `client / demo12345` or `freelancer / demo12345` (free hosting, first load may take up to a minute to wake up)


FlexFlow is a freelance marketplace without bidding wars. A client writes a
short job draft, a **free LLM** refines it into a professional brief and
extracts the required skills, then a fair matching algorithm ranks freelancers
best first while keeping skilled newcomers (**Rising Talent**) visible through
**Equitable Interleaving**. Matched freelancers receive exclusive invitations;
the **first to accept** starts the contract, the budget is held in **escrow**,
and payment is released after the client approves the submitted work.

Built from scratch: **React + Vite** frontend, **Django + DRF + Channels**
backend, **SQLite** database.

![FlexFlow landing page](screenshots/01-landing.png)

## Features

- **AI job refine** — short draft in, professional domain-specific brief out
  (e-commerce, mobile app, dashboard and more each refine differently);
  editable, refine again as many times as you like
- **Fair matching** — explainable score (skill 45, rating 15, budget 15,
  availability 15, portfolio 10) with Equitable Interleaving so Rising
  Talent newcomers stay visible
- **First-to-accept invitations** with atomic contract locking and escrow
- **Two-way interaction** — freelancers browse jobs, message clients and
  express interest with an AI-drafted pitch
- **Real-life chat** — photos/files, voice notes, emoji, replies, edit/delete,
  typing indicator, read receipts, online/last-active presence
- **Service packages** (Basic/Standard/Premium), hourly contracts with time
  tracking, consultations, milestones, disputes, report/block
- **Sandbox payments** — bKash/Nagad/Rocket/card checkout with OTP step,
  wallet, withdrawals with upfront fees
- **100 demo freelancers + 100 demo jobs** seeded for instant exploration
- Dark mode, onboarding tour, skill verification quiz, forgot password

![Candidate matching](screenshots/06-candidates.png)
![Real-life chat](screenshots/22-real-chat.png)

---

## 1. What you need installed

| Tool | Version | Check command |
| --- | --- | --- |
| Python | 3.10 or newer | `python --version` |
| Node.js | 18 or newer | `node --version` |
| npm | comes with Node | `npm --version` |

## 2. Setup (first time only)

### Step A — Backend

Open a terminal in the project folder, then:

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment:

- **Windows (PowerShell):** `.venv\Scripts\Activate.ps1`
- **Windows (cmd):** `.venv\Scripts\activate.bat`
- **Mac / Linux:** `source .venv/bin/activate`

Then install and prepare the database:

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
```

### Step B — Free LLM key (optional but recommended)

The AI refine step works **without any key** (built-in fallback), but a free
LLM gives much better writing. Get ONE free key:

1. **Groq (recommended):** sign up at <https://console.groq.com> → API Keys →
   Create API Key. No card needed.
2. Or **OpenRouter:** <https://openrouter.ai/settings/keys> → Create Key
   (free models are used).
3. Or **Google AI Studio (Gemini):** <https://aistudio.google.com/apikey>.

Copy `backend/.env.example` to `backend/.env` and paste your key:

```text
GROQ_API_KEY=your_key_here
```

Never put the key in the frontend and never share the `.env` file.

### Step C — Frontend

Open a **second** terminal in the project folder:

```bash
cd frontend
npm install
```

## 3. Run the project (every time)

Terminal 1 (backend):

```bash
cd backend
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Mac / Linux
python manage.py runserver
```

Terminal 2 (frontend):

```bash
cd frontend
npm run dev
```

Open **<http://localhost:5173>** in your browser.

### Demo accounts (created by `seed_demo`)

| Role | Username | Password |
| --- | --- | --- |
| Client | `client` | `demo12345` |
| Freelancer | `freelancer` | `demo12345` |

There are also 7 more demo freelancers (tanvir, nusrat, shakib, farhana,
rakib, mim, imran_dev), all with password `demo12345`, so matching and
Rising Talent interleaving can be demonstrated properly.

## 4. How to demo the full flow (2 minutes)

1. Sign in as **Demo client** → **Post a job**.
2. Write a short draft, for example:
   *"need react dashboard for my shop, product list, orders, mobile friendly"*
   → **Refine with AI**. Compare your draft with the AI version.
3. **Use AI version and find talent** → candidates appear best match first,
   with match %, reasons, and Rising Talent badges.
4. Select 2–3 freelancers → **Send exclusive invitations**.
5. Sign out, sign in as **Demo freelancer** → **Opportunities** →
   **Accept and start**. The other invitations are automatically revoked.
6. In the workspace, **Submit work** with notes and a link.
7. Sign back in as client → open the job → **Approve and release payment**.
8. Leave a star review. Check **Wallet** for the escrow hold/release records.

## 5. Run the tests

```bash
cd backend
python manage.py test marketplace
```

Tests cover: fair ranking (newcomer included, irrelevant profile excluded),
AI refine fallback without a key, first-to-accept revoking other invitations,
escrow release on approval, reviews, and role permissions.

## 6. Project structure

```text
flexflow/
├── backend/                  Django + DRF API
│   ├── config/               settings, urls, ASGI (WebSocket)
│   ├── marketplace/
│   │   ├── models.py         User, Job, Invitation, Submission, Review,
│   │   │                     Transaction, Message, Notification, Portfolio
│   │   ├── services.py       matching algorithm, points, free-LLM refine
│   │   ├── views.py          REST API endpoints
│   │   ├── tests.py          automated tests
│   │   └── management/commands/seed_demo.py
│   ├── requirements.txt
│   └── .env.example          copy to .env and add your free LLM key
├── frontend/                 React + Vite
│   └── src/App.jsx           all pages: landing, auth, dashboard, post job,
│                             candidates, opportunities, workspace, messages,
│                             talent, profile, wallet
├── docs/                     architecture, API list, ERD, viva notes
├── screenshots/              screenshots of the running website
└── README.md                 this guideline
```

## 7. How matching works (for viva)

Score out of 100, fully explainable on every candidate card:

| Factor | Weight |
| --- | --- |
| Skill match (required skills + skill level) | 45 |
| Rating (newcomers get a neutral prior, not zero) | 15 |
| Budget fit (job budget vs hourly rate) | 15 |
| Availability (fairness points, online status, active jobs) | 15 |
| Portfolio evidence | 10 |

- A freelancer must match at least **25% of required skills** to be listed.
- **Equitable Interleaving:** the list follows the pattern
  Veteran → Rising → Veteran → Veteran → Rising …, so newcomers stay visible
  near the top without hiding the strongest matches.
- **Points:** everyone starts at 10. Accepting work −2, rejecting a matched
  invitation −1, completing work +3, idle recovery +1 every 6 hours (max 10).
- **First to accept** is atomic (`select_for_update` inside a transaction):
  two freelancers can never win the same job.
- The **LLM only rewrites and extracts skills**; ranking is deterministic,
  so every score can be explained and audited.

## 8. Troubleshooting

| Problem | Fix |
| --- | --- |
| `python` not found | Install Python and tick "Add to PATH", or use `py` on Windows |
| Port 8000 / 5173 already in use | Close the other program, or run `python manage.py runserver 8001` and set `VITE_API_URL` in `frontend/.env` |
| Frontend loads but login fails | Backend is not running, or you skipped `python manage.py seed_demo` |
| AI refine says "built-in" | No LLM key in `backend/.env`, or the free daily quota is finished. The site still works. |
| `npm install` fails | Check Node version (`node --version` should be 18+) |
| Want a fresh database | Delete `backend/db.sqlite3`, then run `migrate` and `seed_demo` again |

## 9. Notes for real deployment

This is a complete working project for demonstration and further development.
Before putting it on the public internet: set `DJANGO_DEBUG=0`, a strong
`DJANGO_SECRET_KEY`, real `DJANGO_ALLOWED_HOSTS`, switch SQLite to
PostgreSQL, connect a real payment gateway (for example Stripe Connect or a
local gateway) instead of the simulated escrow wallet, and change all demo
passwords.

## Author

**Md. Al Mamud**

- GitHub: https://github.com/almamud-saif
- Portfolio: https://mdalmamud.netlify.app

Copyright (c) 2026 Md. Al Mamud. Released under the [MIT License](LICENSE); please keep the copyright notice when reusing this work.