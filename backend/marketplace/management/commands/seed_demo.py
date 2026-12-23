"""Seed demo data: python manage.py seed_demo

Demo logins (local development only, change before any real deployment):
  client      / demo12345
  freelancer  / demo12345
"""
from django.core.management.base import BaseCommand

from marketplace.models import (Category, Job, PortfolioItem, ServicePackage, Skill, User,
                                UserSkill)

CATEGORIES = ["Web Development", "Mobile App", "UI/UX Design", "Data & AI",
              "Writing", "Marketing", "Video & Animation"]

FREELANCERS = [
    # username, name, headline, rate, completed, skills[(name, level)]
    ("freelancer", "Arif Rahman", "Full stack developer, React and Django", 25, 1,
     [("React", 4), ("Django", 4), ("Python", 4), ("JavaScript", 5), ("REST API", 4)]),
    ("tanvir", "Tanvir Hasan", "Senior React developer", 45, 18,
     [("React", 5), ("TypeScript", 5), ("JavaScript", 5), ("Tailwind", 4)]),
    ("nusrat", "Nusrat Jahan", "UI/UX designer for web and mobile", 30, 12,
     [("Figma", 5), ("UI/UX", 5), ("HTML", 4), ("CSS", 4)]),
    ("shakib", "Shakib Ahmed", "Flutter developer, new on FlexFlow", 18, 0,
     [("Flutter", 4), ("Firebase", 3), ("UI/UX", 3)]),
    ("farhana", "Farhana Islam", "Data analyst and ML enthusiast", 28, 6,
     [("Python", 5), ("Machine Learning", 4), ("Data Analysis", 5), ("SQL", 4)]),
    ("rakib", "Rakibul Islam", "WordPress and SEO specialist", 15, 9,
     [("WordPress", 5), ("SEO", 4), ("PHP", 3), ("Content Writing", 3)]),
    ("mim", "Mim Akter", "Frontend developer, rising talent", 16, 0,
     [("React", 3), ("JavaScript", 4), ("HTML", 5), ("CSS", 5), ("Tailwind", 3)]),
    ("imran_dev", "Imran Chowdhury", "Backend engineer, APIs and databases", 40, 15,
     [("Python", 5), ("Django", 5), ("PostgreSQL", 5), ("REST API", 5), ("Git", 4)]),
]


class Command(BaseCommand):
    help = "Create demo categories, users, skills and jobs"

    def handle(self, *args, **options):
        for name in CATEGORIES:
            Category.objects.get_or_create(name=name)

        client, created = User.objects.get_or_create(
            username="client",
            defaults={"email": "client@flexflow.local", "role": User.Role.CLIENT,
                      "first_name": "Sarah", "last_name": "Khan",
                      "headline": "Product manager at a Dhaka startup",
                      "wallet_balance": 5000})
        if created:
            client.set_password("demo12345")
            client.save()

        for username, name, headline, rate, completed, skills in FREELANCERS:
            first, _, last = name.partition(" ")
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"email": f"{username}@flexflow.local",
                          "role": User.Role.FREELANCER, "first_name": first,
                          "last_name": last, "headline": headline,
                          "hourly_rate": rate, "completed_jobs": completed,
                          "bio": f"{headline}. Based in Bangladesh, "
                                 "available for remote work worldwide."})
            if created:
                user.set_password("demo12345")
                user.save()
            for skill_name, level in skills:
                skill, _ = Skill.objects.get_or_create(name=skill_name)
                UserSkill.objects.update_or_create(
                    user=user, skill=skill, defaults={"level": level, "years": level})
            if not user.portfolio.exists():
                PortfolioItem.objects.create(
                    user=user, title=f"{headline.split(',')[0]} portfolio project",
                    description="Sample work showing process, result and handover.",
                    tags=[s for s, _ in skills[:3]])

        if not Job.objects.filter(client=client).exists():
            web = Category.objects.get(name="Web Development")
            job = Job.objects.create(
                client=client, category=web,
                title="Build a React dashboard for a small e-commerce shop",
                description="We need a clean React dashboard to manage products, "
                            "orders and customers. It should connect to our REST API, "
                            "work well on mobile, and be easy for non-technical staff.",
                budget=450, experience_level="Intermediate", status=Job.Status.OPEN)
            for skill_name in ["React", "JavaScript", "REST API", "Tailwind"]:
                skill, _ = Skill.objects.get_or_create(name=skill_name)
                job.skills.add(skill)

        # Demo service packages (Basic/Standard/Premium)
        demo_services = [
            ("tanvir", "Web Development", "I will build a fast React website for your business",
             [("Basic", 150, 5, 2), ("Standard", 300, 7, 3), ("Premium", 550, 12, 5)]),
            ("nusrat", "UI/UX Design", "I will design a clean mobile app UI in Figma",
             [("Basic", 80, 3, 2), ("Standard", 160, 5, 3), ("Premium", 320, 9, 5)]),
            ("shakib", "Mobile App", "I will build a Flutter app for Android and iOS",
             [("Basic", 250, 7, 2), ("Standard", 500, 12, 3), ("Premium", 900, 20, 5)]),
            ("farhana", "Data & AI", "I will analyse your data and build a clear dashboard",
             [("Basic", 90, 4, 2), ("Standard", 190, 7, 3), ("Premium", 380, 12, 5)]),
        ]
        for username, cat_name, title, tiers in demo_services:
            owner = User.objects.filter(username=username).first()
            if not owner or ServicePackage.objects.filter(freelancer=owner, title=title).exists():
                continue
            ServicePackage.objects.create(
                freelancer=owner, category=Category.objects.filter(name=cat_name).first(),
                title=title,
                description="Clear scope, friendly communication, on-time delivery.",
                tiers=[{"name": n, "price": pr, "days": d, "revisions": r,
                        "features": [f"{d}-day delivery", f"{r} revisions", "Source files"]}
                       for n, pr, d, r in tiers],
                orders_count=owner.completed_jobs)

        # ---- bulk demo marketplace: 100 freelancers + 100 open jobs ----
        import datetime, random
        from django.utils import timezone
        rng = random.Random(20261223)
        first = ["Arif","Tanvir","Nusrat","Shakib","Farhana","Rakib","Mim","Imran",
                 "Sabbir","Priya","Hasan","Fatema","Rafi","Sharmin","Nabil","Tania",
                 "Mehedi","Ayesha","Fahim","Rumana","Sakib","Nabila","Arman","Shanto",
                 "Ishrat","Ratul","Mousumi","Jahid","Laboni","Siam"]
        last = ["Rahman","Hasan","Jahan","Ahmed","Islam","Akter","Chowdhury","Khan",
                "Hossain","Sultana","Mahmud","Karim","Uddin","Begum","Das","Roy"]
        skill_pool = {
            "Web Development": ["React","JavaScript","HTML","CSS","Django","Python",
                                "WordPress","PHP","REST API","Tailwind","TypeScript","Node.js"],
            "Mobile App": ["Flutter","React Native","Firebase","Kotlin","Swift","UI/UX"],
            "UI/UX Design": ["Figma","UI/UX","Adobe XD","Illustrator","Photoshop"],
            "Data & AI": ["Python","Machine Learning","Data Analysis","SQL","Excel","NLP"],
            "Writing": ["Content Writing","Copywriting","SEO","Translation","Proofreading"],
            "Marketing": ["SEO","Social Media","Facebook Ads","Google Ads","Email Marketing"],
            "Video & Animation": ["Video Editing","Premiere Pro","After Effects","Motion Graphics"],
        }
        headlines = {
            "Web Development": "Web developer", "Mobile App": "Mobile app developer",
            "UI/UX Design": "UI/UX designer", "Data & AI": "Data and AI specialist",
            "Writing": "Content writer", "Marketing": "Digital marketer",
            "Video & Animation": "Video editor",
        }
        demo_hash = User.objects.get(username="freelancer").password
        existing = User.objects.filter(username__startswith="talent").count()
        bulk_freelancers = []
        for i in range(existing, 100):
            cat_name = CATEGORIES[i % len(CATEGORIES)]
            name = f"{first[i % len(first)]} {last[(i * 7) % len(last)]}"
            completed = [0, 0, 1, 2, 4, 7, 11, 16, 24, 35][i % 10]
            user, created = User.objects.get_or_create(
                username=f"talent{i+1:03d}",
                defaults={"email": f"talent{i+1:03d}@flexflow.local",
                          "role": User.Role.FREELANCER,
                          "first_name": name.split()[0],
                          "last_name": " ".join(name.split()[1:]),
                          "headline": f"{headlines[cat_name]}, {cat_name.lower()}",
                          "bio": f"{headlines[cat_name]} based in Bangladesh, "
                                 "available for remote work worldwide.",
                          "hourly_rate": rng.choice([10, 12, 15, 18, 20, 25, 30, 35, 40, 50]),
                          "completed_jobs": completed,
                          "consultation_rate": rng.choice([15, 20, 25, 30]),
                          "identity_verified": i % 3 == 0,
                          "location": rng.choice(["Dhaka, Bangladesh", "Chattogram, Bangladesh",
                                                  "Khulna, Bangladesh", "Sylhet, Bangladesh",
                                                  "Rajshahi, Bangladesh"])})
            if created:
                user.password = demo_hash
                user.save()
                for skill_name in rng.sample(skill_pool[cat_name],
                                             min(4, len(skill_pool[cat_name]))):
                    skill, _ = Skill.objects.get_or_create(name=skill_name)
                    UserSkill.objects.get_or_create(
                        user=user, skill=skill,
                        defaults={"level": rng.randint(3, 5), "years": rng.randint(1, 6),
                                  "verified": rng.random() < 0.3})
                PortfolioItem.objects.create(
                    user=user, title=f"{cat_name} portfolio project",
                    description="Sample work showing process, result and handover.",
                    tags=skill_pool[cat_name][:3])
            bulk_freelancers.append(user)

        clients = []
        for i in range(20):
            c, created = User.objects.get_or_create(
                username=f"buyer{i+1:02d}",
                defaults={"email": f"buyer{i+1:02d}@flexflow.local",
                          "role": User.Role.CLIENT,
                          "first_name": first[(i * 3) % len(first)],
                          "last_name": last[(i * 5) % len(last)],
                          "headline": rng.choice(["Startup founder", "Shop owner",
                                                  "Agency manager", "Product manager",
                                                  "Small business owner"]),
                          "payment_verified": i % 2 == 0})
            if created:
                c.password = demo_hash
                c.save()
            clients.append(c)

        job_templates = {
            "Web Development": [
                "Build a {thing} website for my business",
                "Fix and speed up my {thing} website",
                "Create a landing page for {thing}"],
            "Mobile App": [
                "Build a mobile app for {thing}",
                "Add new features to my {thing} app"],
            "UI/UX Design": [
                "Design UI for a {thing} app",
                "Redesign my {thing} website interface"],
            "Data & AI": [
                "Analyse sales data for {thing}",
                "Build a dashboard for {thing} reports"],
            "Writing": [
                "Write blog posts about {thing}",
                "Write product descriptions for {thing}"],
            "Marketing": [
                "Run Facebook ads for {thing}",
                "SEO audit and fixes for {thing}"],
            "Video & Animation": [
                "Edit promotional videos for {thing}",
                "Create a short animated intro for {thing}"],
        }
        things = ["a clothing shop", "a restaurant", "an online course", "a clinic",
                  "a travel agency", "a grocery store", "a fitness studio",
                  "a real estate agency", "a coaching centre", "a bakery",
                  "a fashion brand", "a pharmacy", "a logistics company",
                  "a beauty salon", "an electronics shop"]
        existing_jobs = Job.objects.filter(title__contains=" (demo)").count()
        for i in range(existing_jobs, 100):
            cat_name = CATEGORIES[i % len(CATEGORIES)]
            thing = things[(i * 3) % len(things)]
            title = rng.choice(job_templates[cat_name]).format(thing=thing) + " (demo)"
            budget = rng.choice([50, 80, 100, 150, 200, 300, 450, 600, 900, 1200])
            job = Job.objects.create(
                client=clients[i % len(clients)],
                category=Category.objects.get(name=cat_name),
                title=title,
                description=(f"We need help with {thing}. Clear scope, friendly "
                             "communication, and on-time delivery matter most. "
                             "Please share similar past work when you express interest."),
                budget=budget,
                deadline=(timezone.now() + datetime.timedelta(
                    days=rng.randint(5, 45))).date(),
                experience_level=rng.choice(["Beginner", "Intermediate", "Expert"]),
                contract_type="HOURLY" if i % 5 == 4 else "FIXED",
                hourly_rate=rng.choice([15, 20, 25, 30]) if i % 5 == 4 else 0,
                status=Job.Status.OPEN)
            for skill_name in rng.sample(skill_pool[cat_name],
                                         min(3, len(skill_pool[cat_name]))):
                skill, _ = Skill.objects.get_or_create(name=skill_name)
                job.skills.add(skill)

        self.stdout.write(self.style.SUCCESS(
            "Demo data ready. Login: client/demo12345 or freelancer/demo12345"))
