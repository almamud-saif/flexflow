# FlexFlow overnight audit + roadmap (2026-12-23)

## Payment gateway: can bKash / Nagad / Rocket be used?
- YES for Bangladesh, through a local aggregator (SSLCommerz, aamarPay,
  shurjoPay) — one integration gives bKash + Nagad + Rocket + cards.
- Direct bKash merchant API also exists.
- Stripe/PayPal receiving is NOT available for Bangladesh businesses.
- Sandbox/test mode: free, no documents — FlexFlow already simulates this
  flow (method -> mobile number -> OTP -> confirm -> wallet credit).
- Live mode needs: trade licence, TIN, DBID, business bank account.
  Typical aggregator cost seen earlier: setup ~BDT 25,500 (SSLCommerz
  published), ~2-2.75% per transaction — verify officially before signing.
- Money flow design: gateway collects to merchant account -> FlexFlow
  wallet/escrow ledger holds it -> release to freelancer wallet ->
  withdrawal to bKash/Nagad/Rocket (1.5% fee shown upfront).

## Checked tonight
- Backend tests pass; frontend builds.
- Dashboard/Services/Talent empty states traced to stale login token
  after database reset (401) — sign out + sign in fixes it.
- Dark mode contrast sweep; edit-job full form; deleted jobs hidden;
  hire-again/dispute shown only when relevant.
- Wallet: mobile-number validation (01XXXXXXXXX), sandbox OTP step,
  withdraw to bKash/Nagad/Rocket with phone number.

## Next features, priority order
1. Auto sign-out on 401 (stale token) with friendly message.
2. Real aggregator sandbox keys (SSLCommerz test store) behind .env.
3. Email verification + password reset.
4. Bangla UI toggle.
5. PWA / installable mobile version + push notifications.
6. Semantic (embedding) matching over portfolio text.
7. Team/agency accounts; service subscriptions.
8. Admin moderation dashboard (disputes, reports, payouts queue).
9. PostgreSQL + deployment (frontend static host, backend VPS/Render).
10. Analytics: funnel, repeat-client rate, dispute rate.

## GitHub upload checklist (morning)
- .gitignore already excludes backend/.env (API KEYS), db.sqlite3,
  node_modules, .venv, media. NEVER commit .env.
- git init -> git add . -> git status (check .env NOT listed)
  -> git commit -> create repo on github.com -> git push.
- Add screenshots + README demo accounts; note sandbox payment.
- Rotate the Groq/Gemini keys that were shared in chat, put new keys
  only in local backend/.env.

## Full-site audit run (client + freelancer, every page)
- BUG FOUND & FIXED: deleted-jobs filter was accidentally inserted into
  talent and services endpoints -> Find talent and Services returned 500
  and looked empty. Removed; both now return 200 with data.
- All client pages load with data: Dashboard, Post a job, My jobs,
  Services, Find talent (108 freelancers), Messages, Wallet, Profile.
- All freelancer pages load: Dashboard, Opportunities, Browse jobs,
  Services, My contracts, Talent, Messages, Wallet, Profile.
- Mobile home (390px) renders full content.
- Remaining console noise: external font/resource tunnel failures in the
  test environment only, not app errors.

## Interactive ideas (pro web dev list, morning discussion)
Quick wins:
- Live search suggestions + recent searches; filter chips with counts.
- Candidate compare drawer (side-by-side 2-3 freelancers).
- Job post live preview card while typing; budget slider with market hint.
- Drag-drop portfolio ordering; profile completion confetti.
- Chat: message reactions, pinned message, file preview, search in chat.
- Notifications grouped by type; sound toggle.
Medium:
- Kanban drag actually changes stage with rules + undo toast.
- Calendar drag to reschedule deadline; deadline countdown badges.
- AI brief assistant chat (ask missing questions conversationally).
- Match score breakdown chart on hover; "why this rank" explainer.
- Saved talent lists with notes; client CRM-lite pipeline.
Big:
- Video call inside workspace (WebRTC), screen share for demo class.
- Real-time collaborative brief editing; whiteboard for design jobs.
- Gamification: streaks, badges, leaderboard by category (fairness-safe).
- Bangla voice input for job posting; Bangla UI.
- PWA + push; offline drafts.

## Verified re-check (2026-12-23 ~04:10 Dhaka)
- Re-ran backend tests: initially 3 of 14 failed after the payment change.
- REAL BUG FIXED: withdraw deducted wallet balance BEFORE validating
  method/phone, so a rejected withdrawal still took the money.
  Validation now happens first; regression test added.
- Tests updated for the new phone requirement and User.Role enum.
- Result: 14/14 backend tests pass, frontend production build passes.
- Remaining UX debt: many actions still use browser prompt()/alert()
  (pitch, message, dispute, report, consultation, service order).
  Replace with in-app modals = top interactive quick win for morning.
