# FlexFlow Architecture, ERD and API

## Architecture

```text
React + Vite (localhost:5173)
        |  REST API (token auth)          WebSocket ws/notifications/
        v
Django + DRF + Channels (localhost:8000)
        |
        +-- services.py: matching, points, notifications
        +-- services.py: free LLM refine (Groq -> OpenRouter -> Gemini -> built-in)
        v
SQLite database (db.sqlite3)
```

## Entity relationship diagram (Mermaid)

```mermaid
erDiagram
    USER ||--o{ USER_SKILL : has
    SKILL ||--o{ USER_SKILL : "is held by"
    CATEGORY ||--o{ JOB : groups
    USER ||--o{ JOB : "posts (client)"
    USER ||--o{ JOB : "is assigned (freelancer)"
    JOB }o--o{ SKILL : requires
    JOB ||--o{ INVITATION : has
    USER ||--o{ INVITATION : receives
    JOB ||--o{ SUBMISSION : has
    JOB ||--o{ REVIEW : has
    JOB ||--o{ TRANSACTION : has
    JOB ||--o{ MESSAGE : "discussed in"
    USER ||--o{ NOTIFICATION : receives
    USER ||--o{ PORTFOLIO_ITEM : owns
```

## Job status flow

```text
OPEN -> INVITED -> ACTIVE -> IN_REVIEW -> COMPLETED
                     ^          |
                     |          v (client requests changes, max 3)
                     +------- REVISION
```

## REST API

Base URL: `http://127.0.0.1:8000/api/`
Auth: header `Authorization: Token <token>` (from login/register).

| Method | Endpoint | Who | Purpose |
| --- | --- | --- | --- |
| POST | `auth/register/` | public | Create client/freelancer account |
| POST | `auth/login/` | public | Login, returns token |
| GET/PATCH | `me/` | user | View/update profile and skills |
| GET | `stats/` | public | Landing page numbers, categories, skills |
| GET | `dashboard/` | user | Role based dashboard numbers |
| GET | `talent/?q=` | user | Search freelancers |
| POST | `ai/refine/` | user | Free-LLM job refinement + skill extraction |
| GET/POST | `jobs/` | user/client | List my jobs / post a job |
| GET | `jobs/<id>/` | user | Job detail with submissions, reviews, invitations |
| GET | `jobs/<id>/candidates/` | job owner | Ranked candidates with match reasons |
| POST | `jobs/<id>/invite/` | job owner | Send exclusive invitations |
| GET | `invitations/` | freelancer | My invitations |
| POST | `invitations/<id>/respond/` | freelancer | Accept (first wins) or reject |
| POST | `jobs/<id>/submit/` | freelancer | Submit work (notes, link, file) |
| POST | `jobs/<id>/review/` | client | Approve + release escrow, or request revision |
| POST | `jobs/<id>/rate/` | both | Star review after completion |
| GET/POST | `messages/` | user | Conversations |
| GET/POST | `notifications/` | user | List / mark all read |
| GET/POST | `portfolio/` | user | Portfolio items |
| GET | `transactions/` | user | Escrow hold/release history |
