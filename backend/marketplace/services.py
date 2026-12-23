"""Core FlexFlow logic: fair matching, points, notifications, free-LLM refine.

Improvements over the original course design (kept explainable for viva):
- Matching weights sum to 100 (the report's 50+20+15+5 = 90).
- Skill evidence (level + portfolio) counts, not only past platform jobs,
  so a skilled newcomer is not buried by a zero rating.
- Equitable Interleaving reserves visible slots for Rising Talent, but a
  minimum skill threshold stops irrelevant profiles being pushed up.
- The LLM only rewrites/extracts; ranking is deterministic and auditable.
"""
import json
import re
from datetime import timedelta

import requests
from django.conf import settings
from django.utils import timezone

from .models import Notification, User

WEIGHTS = {"skill": 45, "rating": 15, "budget": 15, "availability": 15, "evidence": 10}
MIN_SKILL_MATCH = 0.25  # at least 25% of required skills

# Semantic layer: common spellings map to one canonical skill, and closely
# related skills earn partial credit instead of zero.
ALIASES = {
    "js": "javascript", "reactjs": "react", "react.js": "react",
    "node": "node.js", "nodejs": "node.js", "ts": "typescript",
    "py": "python", "ui/ux": "figma", "ui design": "figma",
    "ux design": "figma", "ml": "machine learning", "ai": "machine learning",
    "wp": "wordpress", "postgres": "postgresql", "rest": "rest api",
    "apis": "rest api", "tailwindcss": "tailwind", "nextjs": "next.js",
    "vuejs": "vue", "golang": "go", "cpp": "c++", "csharp": "c#",
}
RELATED = {
    "react": {"javascript", "typescript", "next.js", "html", "css"},
    "javascript": {"react", "typescript", "node.js", "vue"},
    "typescript": {"javascript", "react", "node.js"},
    "node.js": {"javascript", "express", "rest api"},
    "django": {"python", "rest api", "postgresql"},
    "python": {"django", "machine learning", "data analysis"},
    "flutter": {"dart", "mobile ui"},
    "figma": {"ui design", "prototyping", "css"},
    "machine learning": {"python", "data analysis"},
    "wordpress": {"php", "seo", "html", "css"},
    "laravel": {"php", "mysql"},
    "php": {"laravel", "wordpress", "mysql"},
}


def canonical(name):
    n = (name or "").strip().lower()
    return ALIASES.get(n, n)


def notify(user, title, body="", link=""):
    return Notification.objects.create(user=user, title=title, body=body, link=link)


def recover_points(user):
    """+1 point per 6 idle hours, capped at 10 (original design rule)."""
    now = timezone.now()
    hours = (now - user.last_point_recovery).total_seconds() / 3600
    gained = int(hours // 6)
    if gained and user.active_jobs_count == 0:
        user.points = min(10, user.points + gained)
        user.last_point_recovery = now
        user.save(update_fields=["points", "last_point_recovery"])
    return user.points


def score_freelancer(job, freelancer):
    required = {canonical(s.name): s for s in job.skills.all()}
    owned = {canonical(us.skill.name): us for us in freelancer.user_skills.select_related("skill")}
    matched = [name for name in required if name in owned]
    # Related skills (React for a JavaScript job, Django for Python...) earn
    # half credit, so near-miss profiles are ranked sensibly, not zeroed.
    related_hits = []
    credit = float(len(matched))
    for name in required:
        if name in owned:
            continue
        if RELATED.get(name, set()) & set(owned):
            credit += 0.5
            related_hits.append(name)
    skill_ratio = credit / len(required) if required else 0
    level_bonus = (sum(owned[m].level for m in matched) / (5 * len(matched))) if matched else 0
    skill_score = min(1.0, skill_ratio) * (0.7 + 0.3 * level_bonus)
    # Text relevance: required skills mentioned in headline/bio/portfolio tags
    # are weak evidence of experience even if not listed as formal skills.
    profile_text = " ".join([
        freelancer.headline or "", freelancer.bio or "",
        " ".join(" ".join(item.tags or []) for item in freelancer.portfolio.all()),
    ]).lower()
    text_hits = [n for n in required if n not in owned and n in profile_text]
    if text_hits:
        skill_score = min(1.0, skill_score + 0.05 * len(text_hits))

    rating = freelancer.average_rating
    # Newcomers get a neutral prior instead of 0, so they are judged on skill.
    rating_score = (rating / 5) if rating else 0.6

    rate = float(freelancer.hourly_rate or 0)
    budget = float(job.budget or 0)
    if rate and budget:
        # Rough fit: assume the budget should cover at least ~10 hours.
        budget_score = max(0.0, min(1.0, budget / (rate * 10)))
    else:
        budget_score = 0.6

    recover_points(freelancer)
    availability_score = max(0.0, min(1.0, freelancer.points / 10))
    availability_score *= 1.0 if freelancer.online_now else 0.7
    availability_score = max(0.0, availability_score - 0.15 * freelancer.active_jobs_count)

    portfolio_count = freelancer.portfolio.filter(is_public=True).count()
    evidence_score = min(1.0, portfolio_count / 4)

    total = round(100 * (
        WEIGHTS["skill"] / 100 * skill_score
        + WEIGHTS["rating"] / 100 * rating_score
        + WEIGHTS["budget"] / 100 * budget_score
        + WEIGHTS["availability"] / 100 * availability_score
        + WEIGHTS["evidence"] / 100 * evidence_score
    ), 1)

    reasons = []
    if matched:
        reasons.append(f"Matches {len(matched)}/{len(required)} required skills: "
                       + ", ".join(sorted(required[m].name for m in matched)))
    if related_hits:
        reasons.append("Related experience counts toward: "
                       + ", ".join(sorted(required[m].name for m in related_hits)))
    if text_hits:
        reasons.append("Portfolio/profile mentions: "
                       + ", ".join(sorted(required[m].name for m in text_hits)))
    if freelancer.is_rising_talent:
        reasons.append("Rising Talent: skilled newcomer given fair visibility")
    if rating:
        reasons.append(f"Rated {rating}/5 from completed work")
    if freelancer.online_now:
        reasons.append("Online now")
    if freelancer.active_jobs_count == 0:
        reasons.append("No active jobs, fully available")
    return {
        "score": total,
        "skill_match": round(min(1.0, skill_ratio) * 100),
        "reasons": reasons,
        "breakdown": {
            "skill": round(skill_score * WEIGHTS["skill"], 1),
            "rating": round(rating_score * WEIGHTS["rating"], 1),
            "budget": round(budget_score * WEIGHTS["budget"], 1),
            "availability": round(availability_score * WEIGHTS["availability"], 1),
            "evidence": round(evidence_score * WEIGHTS["evidence"], 1),
        },
    }


def rank_candidates(job, limit=24):
    """Best-match serial with Equitable Interleaving of Rising Talent."""
    freelancers = (User.objects.filter(role=User.Role.FREELANCER, is_active=True)
                   .exclude(id=job.client_id)
                   .prefetch_related("user_skills__skill", "portfolio"))
    scored = []
    for f in freelancers:
        result = score_freelancer(job, f)
        if result["skill_match"] >= MIN_SKILL_MATCH * 100:
            scored.append((f, result))
    scored.sort(key=lambda pair: pair[1]["score"], reverse=True)

    veterans = [p for p in scored if not p[0].is_rising_talent]
    rising = [p for p in scored if p[0].is_rising_talent]

    # Pattern: V R V V R V V R ... newcomers stay visible near the top,
    # while the strongest overall matches still lead the list.
    ordered, vi, ri, slot = [], 0, 0, 0
    while (vi < len(veterans) or ri < len(rising)) and len(ordered) < limit:
        want_rising = slot % 3 == 1
        if want_rising and ri < len(rising):
            ordered.append(rising[ri]); ri += 1
        elif vi < len(veterans):
            ordered.append(veterans[vi]); vi += 1
        elif ri < len(rising):
            ordered.append(rising[ri]); ri += 1
        slot += 1
    return ordered


# ---------------------------------------------------------------- free LLM --
KNOWN_SKILLS = [
    "React", "JavaScript", "TypeScript", "Python", "Django", "PHP", "Laravel",
    "Flutter", "Java", "C++", "HTML", "CSS", "Tailwind", "Node.js", "SQL",
    "MySQL", "PostgreSQL", "MongoDB", "Figma", "UI/UX", "WordPress", "SEO",
    "Machine Learning", "Data Analysis", "Video Editing", "Logo Design",
    "Content Writing", "REST API", "Git", "Firebase", "Kotlin", "Swift",
]

REFINE_PROMPT = """You help a client write a clear freelance job post.
The MOST IMPORTANT rule: tailor everything to THIS specific job. Read the
title and draft, work out exactly what kind of product/work it is (for example
an e-commerce website, a mobile app, a logo, a data dashboard, a restaurant
site), and suggest the best features/options for THAT kind of work. Never
write a generic template that could fit any job.
Structure the refined description with short headed sections:
1. Project overview (2-3 sentences, specific to this product and its users)
2. Key features to build (5-8 bullets, the best options for this exact type
   of product, e.g. for e-commerce: product catalogue, search/filters, cart,
   checkout, bKash/card payment, order tracking, admin panel; for a mobile
   app: onboarding/login, core screens, push notifications, offline behaviour,
   Play Store/App Store release)
3. Deliverables and quality expectations (specific to this work)
Do not invent a budget, deadline, or company name. Keep it under 320 words.
Also extract the required skills for this exact work, and list anything
important that is missing as short questions for the client.
Reply with ONLY valid JSON in this shape:
{{"refined": "...", "skills": ["..."], "missing": ["..."], "suggested_title": "..."}}
Draft title: {title}
Category: {category}
Budget (USD): {budget}
Draft: {draft}"""


def _parse_llm_json(text):
    match = re.search(r"\{.*\}", text or "", re.S)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    if not data.get("refined"):
        return None
    return {
        "refined": str(data["refined"]).strip(),
        "skills": [str(s) for s in data.get("skills", [])][:10],
        "missing": [str(s) for s in data.get("missing", [])][:6],
        "suggested_title": str(data.get("suggested_title", "")).strip(),
    }


def _call_openai_compatible(url, key, model, prompt):
    resp = requests.post(
        url,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={"model": model,
              "messages": [{"role": "user", "content": prompt}],
              "temperature": 0.4},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


DOMAIN_PROFILES = [
    (["e-commerce", "ecommerce", "online shop", "shop", "store", "product sell",
      "cart", "checkout"],
     "e-commerce website",
     ["Product catalogue with categories, search and filters (price, size, brand)",
      "Product detail pages with photos, stock status and related products",
      "Shopping cart and smooth checkout (guest checkout option)",
      "Payment options: bKash/Nagad and card, plus cash on delivery if needed",
      "Customer accounts with order history and order tracking",
      "Admin panel: add/edit products, manage orders, discount/coupon codes",
      "Mobile-friendly design, fast loading, basic SEO for product pages"],
     ["React", "JavaScript", "REST API", "HTML", "CSS"],
     ["How many products will you sell at the start?",
      "Which payment methods do you need (bKash, card, cash on delivery)?",
      "Do you already have product photos and descriptions?"]),
    (["mobile app", "android app", "ios app", "flutter app", "app banabo", "application"],
     "mobile app",
     ["Simple onboarding and login (phone/email or Google sign-in)",
      "Core screens designed first in Figma, then built pixel-clean",
      "Push notifications for important updates",
      "Works smoothly on low-end Android phones; offline behaviour where it matters",
      "Backend/API integration with secure data handling",
      "Testing on real devices and Play Store (and App Store) release support"],
     ["Flutter", "Firebase", "REST API", "UI/UX"],
     ["Android only, or Android and iOS both?",
      "Do you have a design ready, or should the freelancer design it too?",
      "Will users need accounts/login?"]),
    (["dashboard", "admin panel", "management system", "inventory", "crm", "erp"],
     "dashboard / management system",
     ["Secure login with roles (admin, staff, viewer)",
      "Overview page with the key numbers at a glance (charts and totals)",
      "Search, filters and export (Excel/PDF) for records",
      "Add/edit/delete flows with confirmation and activity history",
      "Clean tables that stay fast with thousands of rows"],
     ["React", "JavaScript", "REST API", "SQL"],
     ["Who will use it, and how many people?",
      "What reports do you need to see every day?"]),
    (["restaurant", "cafe", "food", "menu", "hotel", "booking"],
     "restaurant / booking website",
     ["Beautiful menu pages with photos and prices",
      "Online table booking or food ordering flow",
      "Location map, opening hours and one-tap call/WhatsApp button",
      "Gallery and customer reviews section",
      "Fast mobile experience for customers on the go"],
     ["HTML", "CSS", "JavaScript", "WordPress"],
     ["Online ordering needed, or only menu and booking?",
      "Do you have food photos ready?"]),
    (["logo", "brand", "branding", "poster", "banner", "flyer"],
     "logo / brand design",
     ["3 initial concepts to choose from, then refinement of the chosen one",
      "Final files: PNG, JPG, SVG/PDF source, transparent background",
      "Colour and black-and-white versions for every use",
      "Simple brand sheet: colours and fonts used"],
     ["Logo Design", "Illustrator", "Photoshop", "Figma"],
     ["What does your business do, and who are your customers?",
      "Any colours or styles you like or must avoid?"]),
    (["data", "machine learning", "ml model", "analysis", "excel", "report"],
     "data / AI project",
     ["Clean and prepare the dataset, with problems documented",
      "Analysis/model with clear accuracy or insight summary",
      "Charts/dashboard that a non-technical person can understand",
      "Short written report: what was found and what to do next",
      "Reproducible notebook/code handed over"],
     ["Python", "Data Analysis", "Machine Learning", "SQL"],
     ["Where is the data, and how large is it?",
      "What decision will this analysis help you make?"]),
    (["video", "reels", "youtube", "animation", "editing"],
     "video editing project",
     ["Clean cuts, captions/subtitles and background music",
      "Colour correction and smooth transitions",
      "Formats for YouTube, Facebook and Reels/Shorts as needed",
      "Thumbnail included for each video",
      "2 revision rounds included"],
     ["Video Editing", "Premiere Pro", "After Effects"],
     ["How long is the raw footage and final video?",
      "Do you have a reference style you like?"]),
    (["seo", "marketing", "facebook ads", "google ads", "social media"],
     "marketing project",
     ["Audit of current presence and competitors first",
      "Clear plan: audience, channels, budget split, expected results",
      "Ad creatives/copy prepared and tested in small batches",
      "Weekly report with numbers that matter (reach, leads, cost per lead)"],
     ["SEO", "Social Media", "Content Writing"],
     ["What is your monthly ad budget?",
      "Who is your target customer?"]),
    (["blog", "article", "content", "writing", "copywriting"],
     "content writing project",
     ["Original, human-sounding writing matched to your audience",
      "SEO-friendly headings and keywords used naturally",
      "Proper structure: intro, sections, clear conclusion/call to action",
      "Proofread final draft, ready to publish"],
     ["Content Writing", "SEO", "Copywriting"],
     ["How many words per piece, and how many pieces?",
      "What tone: formal, friendly, or sales-focused?"]),
    (["landing page", "portfolio", "website", "web site", "site banabo"],
     "website",
     ["Modern, clean design that matches your brand",
      "Sections that sell: hero, services/features, testimonials, contact",
      "Fully responsive on mobile, tablet and desktop",
      "Contact form / WhatsApp button wired up and tested",
      "Basic SEO setup and fast loading (images optimised)"],
     ["HTML", "CSS", "JavaScript", "React"],
     ["How many pages do you need?",
      "Do you have logo, text and photos ready?"]),
]


def _detect_domain(title, draft, category):
    text = f"{title} {draft} {category}".lower()
    for keywords, name, features, skills, questions in DOMAIN_PROFILES:
        if any(k in text for k in keywords):
            return name, features, skills, questions
    return None


def _fallback_refine(title, draft, category, budget):
    """Domain-aware refine with no API key / when free quota is exhausted."""
    found = [s for s in KNOWN_SKILLS if s.lower() in draft.lower()]
    clean = " ".join(draft.split())
    if clean and clean[-1] not in ".!":
        clean += "."
    domain = _detect_domain(title, draft, category)
    if domain:
        name, features, domain_skills, questions = domain
        skills = list(dict.fromkeys(found + domain_skills))[:8]
        feature_lines = "\n".join(f"- {f}" for f in features)
        refined = (
            f"Project overview\n"
            f"We need this {name}: {title}. {clean} "
            f"The result should feel polished, load fast, and be easy for "
            f"non-technical users.\n\n"
            f"Key features to build\n{feature_lines}\n\n"
            f"Deliverables\n"
            f"- Complete working {name} with source files\n"
            f"- Short handover note explaining how to update content\n"
            f"- Reasonable revisions until it matches this brief\n\n"
            f"Please share similar {name} work you have done before."
        )
        missing = list(questions)
    else:
        skills = found
        refined = (
            f"Project overview\n{title}. {clean}\n\n"
            "What we expect\n"
            "- Clean, well organised work that is easy to review\n"
            "- Regular progress updates and honest communication\n"
            "- Final files/source with a short handover note\n\n"
            "Please share relevant past work when you respond."
        )
        missing = ["Exact deliverables and deadline could be clearer"]
    if not budget:
        missing.append("Budget is not set yet")
    return {"refined": refined, "skills": skills, "missing": missing[:6],
            "suggested_title": title, "provider": "built-in"}


def refine_job(title, draft, category="", budget=""):
    prompt = REFINE_PROMPT.format(title=title, category=category or "General",
                                  budget=budget or "not set", draft=draft)
    providers = []
    if settings.GROQ_API_KEY:
        providers.append(("Groq (free)", "https://api.groq.com/openai/v1/chat/completions",
                          settings.GROQ_API_KEY, settings.GROQ_MODEL))
    if settings.OPENROUTER_API_KEY:
        providers.append(("OpenRouter (free)", "https://openrouter.ai/api/v1/chat/completions",
                          settings.OPENROUTER_API_KEY, settings.OPENROUTER_MODEL))
    for name, url, key, model in providers:
        try:
            parsed = _parse_llm_json(_call_openai_compatible(url, key, model, prompt))
            if parsed:
                parsed["provider"] = name
                return parsed
        except Exception:
            continue  # quota/network problem -> next provider, then fallback
    if settings.GEMINI_API_KEY:
        try:
            url = ("https://generativelanguage.googleapis.com/v1beta/models/"
                   f"{settings.GEMINI_MODEL}:generateContent?key={settings.GEMINI_API_KEY}")
            resp = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}]},
                                 timeout=30)
            resp.raise_for_status()
            text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            parsed = _parse_llm_json(text)
            if parsed:
                parsed["provider"] = "Gemini (free)"
                return parsed
        except Exception:
            pass
    # Free, no-key AI providers (rate-limited; best is a free Groq key).
    try:
        resp = requests.post(
            "https://api.llm7.io/v1/chat/completions",
            json={"model": "default",
                  "messages": [{"role": "user", "content": prompt}]},
            timeout=60)
        resp.raise_for_status()
        text = resp.json()["choices"][0]["message"]["content"]
        parsed = _parse_llm_json(text)
        if parsed:
            parsed["provider"] = "Free AI (LLM7, no key)"
            return parsed
    except Exception:
        pass
    try:
        from urllib.parse import quote
        resp = requests.get(
            "https://text.pollinations.ai/" + quote(prompt) + "?model=openai",
            timeout=60)
        resp.raise_for_status()
        text = resp.text
        parsed = _parse_llm_json(text)
        if parsed:
            parsed["provider"] = "Free AI (Pollinations, no key)"
            return parsed
    except Exception:
        pass
    return _fallback_refine(title, draft, category, budget)
