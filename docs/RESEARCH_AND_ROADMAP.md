# FlexFlow Research and Roadmap (23 Dec 2026)

## What the big platforms do best
- Upwork: three ways to hire (job post, talent search, Project Catalog packaged
  services), consultations, hourly contracts with time tracking, funded
  milestones, Job Success Score, badge ladder (Rising Talent, Top Rated,
  Top Rated Plus, Expert-Vetted), availability badge, payment-verified clients,
  interview scheduling and video calls.
- Fiverr: packaged gigs with Basic/Standard/Premium tiers, delivery time and
  revisions per package, seller levels with gig limits, queue limit (pause
  orders when full), AI Briefs matching buyers to a small set of sellers,
  Success Score, promoted gigs.
- Toptal: screened premium talent, matching instead of bidding, trial period.
- Contra: commission-free positioning, portfolio-first profiles.
- Guru: WorkRooms (files, invoices, messages in one place), SafePay escrow,
  lower fees for repeat work. PeoplePerHour: Hourlies (fixed-price offers),
  fees that fall as repeat billing grows. Freelancer.com: contests.

## Design lessons from award-winning sites
- Typography carries the design: one strong grotesk + one contrasting serif
  (FlexFlow already pairs Inter with Fraunces).
- Something moves at rest; scroll-linked reveals; hover previews on lists;
  glass pill navigation; one bold accent colour on a calm field.
- For a marketplace, restraint beats spectacle: keep WebGL out of the app,
  use motion for feedback (hover lift, animated counters, skeleton loading,
  page transitions), real imagery/portfolio previews instead of decoration.

## Payment gateway reality for Bangladesh
- Stripe and PayPal receiving are NOT available to Bangladesh-based
  businesses. Do not plan around them.
- Local aggregators give bKash, Nagad, Rocket, cards and internet banking in
  one integration: SSLCommerz (published: BDT 25,500 one-time setup, 2.5%
  per transaction, 3.5% AMEX), aamarPay (about 2.0-2.75% by channel, setup
  quoted), shurjoPay (sandbox available for testing).
- Direct bKash merchant API exists; rate is set in the merchant agreement.
- Live onboarding needs business documents (trade licence, TIN, DBID,
  business bank account). Sandbox/test integration is free and is the right
  next step for FlexFlow.
- Escrow note: gateways collect money to the merchant account; FlexFlow's
  internal wallet/escrow ledger stays, with gateway payment funding the
  escrow and payouts handled as withdrawals (bKash/bank) later.

## Recommended next batches
1. Service packages (Fiverr-style Basic/Standard/Premium) + order flow.
2. Success Score + level ladder + availability badge + payment-verified badge.
3. Hourly contracts with a simple time tracker and weekly invoice view.
4. Consultations booking (30/60 min paid calls).
5. Sandbox payment gateway checkout (SSLCommerz/aamarPay/shurjoPay) funding
   escrow, with success/fail callbacks verified server-side.
6. Video intro on profiles, interview scheduling, file workroom per contract.
7. Motion polish: animated counters, skeleton loaders, scroll reveals,
   hover previews, glass navigation.
8. Trust and safety: identity verification badge, dispute centre, report/block.
