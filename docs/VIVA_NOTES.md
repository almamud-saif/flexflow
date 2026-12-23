# FlexFlow Viva / Presentation Notes

## One line summary
FlexFlow is a freelance platform where AI refines the job post, a fair
algorithm ranks freelancers best first without burying newcomers, and the
first invited freelancer to accept starts an escrow protected contract.

## Problems it solves
1. **Decision fatigue:** clients on bidding platforms drown in proposals.
   FlexFlow shows a short ranked list instead.
2. **Newcomer invisibility:** experienced freelancers take almost all work.
   Equitable Interleaving reserves visible slots for Rising Talent.
3. **Weak job posts:** short, unclear requirements cause bad matches.
   A free LLM rewrites the draft and extracts the real skills.

## Key design decisions (and why)
- **LLM for language, algorithm for ranking.** An LLM ranking people would be
  a black box. Our score is deterministic and every candidate card shows the
  reasons, so the client can trust and audit it.
- **Weights sum to 100:** skill 45, rating 15, budget fit 15,
  availability/points 15, portfolio evidence 10.
- **Newcomers get a neutral rating prior** instead of 0, and portfolio
  evidence counts, so skill can beat history.
- **Minimum skill threshold (25%)** stops irrelevant profiles being pushed
  up just for being new.
- **Points system:** start 10, accept −2, reject −1, complete +3,
  idle recovery +1 per 6 hours. Busy freelancers naturally rotate out.
- **First to accept is atomic** with a database transaction and row lock,
  so two people can never win the same job. Others become REVOKED.
- **Escrow:** budget is held when the contract starts and released only
  after client approval. Revisions are capped at 3.
- **Free LLM with fallback:** Groq, then OpenRouter, then Gemini, then a
  built-in refiner. The website never breaks when free quota ends.
- **API keys stay on the backend** in `.env`, never in frontend code.

## Tech stack
React + Vite frontend, Django REST Framework backend, Django Channels for the
WebSocket channel, SQLite database, token authentication, role based access
(client / freelancer), automated tests for the core flow.

## Limitations (say these honestly)
- Escrow is simulated with an internal wallet; a real gateway such as
  Stripe Connect or a local payment gateway is future work.
- Matching uses structured skills and profile data; semantic embedding
  matching over portfolio text is a future improvement.
- Free LLM tiers have daily limits, which is why the fallback exists.
- SQLite is for development; production should use PostgreSQL.

## Future work
Real payments and dispute handling, mobile app, semantic matching with
embeddings, multi language and multi currency support, analytics dashboard
for marketplace fairness.
