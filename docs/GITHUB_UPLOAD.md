# Uploading FlexFlow to GitHub

## The .env rule (important)
- `backend/.env` holds YOUR private API keys. It is listed in `.gitignore`,
  so git will never upload it. Never remove that line, never force-add it.
- If a key ever reaches GitHub, anyone can use it on your quota/account.
  Delete/rotate that key immediately.
- `backend/.env.example` is the safe template that DOES get uploaded:
  it shows which keys exist, with empty values.

## Then how does AI work for people who clone it?
1. They copy `backend/.env.example` to `backend/.env`.
2. They paste THEIR OWN free key (Groq/OpenRouter/Gemini) into it.
3. No key at all? FlexFlow still runs: free no-key providers are tried,
   then the built-in domain-aware refiner. AI refine is better with a key,
   but nothing breaks without one.

## Upload steps (Windows)
1. Install Git: https://git-scm.com
2. Create an empty repo on github.com (no README/.gitignore added there).
3. In the flexflow folder, open terminal:
   git init
   git add .
   git status        <- check backend/.env is NOT in the list
   git commit -m "FlexFlow: AI-matched freelance marketplace"
   git branch -M main
   git remote add origin https://github.com/YOUR-USERNAME/flexflow.git
   git push -u origin main
4. On GitHub, add repo description + topics: django, react, ai, freelance,
   marketplace. Pin the repo on your profile.

## Before pushing, double-check
- git status shows no .env, no db.sqlite3, no node_modules, no .venv
- README demo accounts are fine to publish (demo12345 is a demo password)
- Rotate any key that was ever shared in chat/screenshots
