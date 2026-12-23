from decimal import Decimal

from django.contrib.auth import authenticate
from django.db import transaction as db_transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from . import services
from .models import (Block, Category, Consultation, Dispute, Interview, Invitation, Job, JobInterest,
                     Message, Milestone, Notification, PaymentIntent,
                     PortfolioItem, Report, Review, SavedJob, SavedSearch, SavedTalent,
                     ServicePackage, Skill,
                     Submission, TimeEntry, Transaction, Withdrawal,
                     User, UserSkill)
from .serializers import (CategorySerializer, ConsultationSerializer, DisputeSerializer,
                          InterviewSerializer, InvitationSerializer, JobInterestSerializer,
                          JobSerializer, MessageSerializer, MilestoneSerializer, PaymentIntentSerializer,
                          NotificationSerializer, PortfolioItemSerializer,
                          ReviewSerializer, SavedSearchSerializer, ServicePackageSerializer,
                          SkillSerializer,
                          SubmissionSerializer, TimeEntrySerializer, TransactionSerializer,
                          UserSerializer)


def err(message, code=status.HTTP_400_BAD_REQUEST):
    return Response({"detail": message}, status=code)


def auth_payload(user):
    token, _ = Token.objects.get_or_create(user=user)
    return {"token": token.key, "user": UserSerializer(user).data}


# ------------------------------------------------------------------- auth --
def touch_presence(user):
    """Mark the user as seen right now (real online status)."""
    from django.utils import timezone
    now = timezone.now()
    if not user.last_seen or (now - user.last_seen).total_seconds() > 30:
        user.last_seen = now
        user.is_online = True
        user.save(update_fields=["last_seen", "is_online"])


@api_view(["POST"])
@permission_classes([AllowAny])
def register(request):
    data = request.data
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""
    role = data.get("role") or User.Role.FREELANCER
    if not username or not email or len(password) < 8:
        return err("Username, email and a password of at least 8 characters are required.")
    if User.objects.filter(username=username).exists():
        return err("That username is already taken.")
    if User.objects.filter(email=email).exists():
        return err("That email is already registered.")
    if role not in [User.Role.CLIENT, User.Role.FREELANCER]:
        return err("Role must be CLIENT or FREELANCER.")
    name_parts = (data.get("name") or username).split(" ", 1)
    user = User.objects.create_user(
        username=username, email=email, password=password, role=role,
        first_name=name_parts[0], last_name=name_parts[1] if len(name_parts) > 1 else "",
        headline=data.get("headline", ""), hourly_rate=data.get("hourly_rate") or 0,
    )
    for skill_name in data.get("skills", []):
        skill, _ = Skill.objects.get_or_create(name=str(skill_name).strip())
        UserSkill.objects.get_or_create(user=user, skill=skill)
    services.notify(user, "Welcome to FlexFlow",
                    "Complete your profile so matching can find the right work for you.")
    return Response(auth_payload(user), status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([AllowAny])
def login(request):
    user = authenticate(username=request.data.get("username"),
                        password=request.data.get("password"))
    if not user:
        return err("Invalid username or password.", status.HTTP_401_UNAUTHORIZED)
    touch_presence(user)
    touch_presence(user)
    return Response(auth_payload(user))


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def me(request):
    touch_presence(request.user)
    user = request.user
    if request.method == "PATCH":
        for field in ["headline", "bio", "location", "hourly_rate", "is_available", "video_intro_url", "consultation_rate", "queue_limit",
                      "min_budget", "vacation_mode", "faq"]:
            if field in request.data:
                setattr(user, field, request.data[field])
        if "name" in request.data:
            parts = str(request.data["name"]).split(" ", 1)
            user.first_name = parts[0]
            user.last_name = parts[1] if len(parts) > 1 else ""
        user.save()
        if "skills" in request.data:
            user.user_skills.all().delete()
            for item in request.data["skills"]:
                if isinstance(item, dict):
                    name, level = item.get("name"), item.get("level", 3)
                else:
                    name, level = item, 3
                if name:
                    skill, _ = Skill.objects.get_or_create(name=str(name).strip())
                    UserSkill.objects.create(user=user, skill=skill,
                                             level=max(1, min(5, int(level))))
    return Response(UserSerializer(user).data)


@api_view(["GET"])
@permission_classes([AllowAny])
def public_stats(request):
    return Response({
        "freelancers": User.objects.filter(role=User.Role.FREELANCER).count(),
        "clients": User.objects.filter(role=User.Role.CLIENT).count(),
        "open_jobs": Job.objects.filter(status__in=["OPEN", "INVITED"]).count(),
        "completed_jobs": Job.objects.filter(status="COMPLETED").count(),
        "categories": CategorySerializer(Category.objects.all(), many=True).data,
        "skills": [s.name for s in Skill.objects.all().order_by("name")],
        "top_freelancers": UserSerializer(
            sorted(User.objects.filter(role=User.Role.FREELANCER)
                   .prefetch_related("user_skills__skill", "portfolio"),
                   key=lambda u: -(u.average_rating or 3.0))[:4], many=True).data,
        "all_freelancers": UserSerializer(
            User.objects.filter(role=User.Role.FREELANCER)
            .prefetch_related("user_skills__skill", "portfolio"), many=True).data,
        "services": ServicePackageSerializer(
            ServicePackage.objects.filter(is_active=True)
            .select_related("freelancer", "category")[:6], many=True).data,
        "latest_jobs": JobSerializer(
            Job.objects.filter(status__in=["OPEN", "INVITED"])
            .select_related("client", "category").prefetch_related("skills")[:6],
            many=True).data,
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def talent(request):
    query = request.query_params.get("q", "")
    skill = request.query_params.get("skill", "")
    max_rate = request.query_params.get("max_rate", "")
    rising = request.query_params.get("rising", "") == "1"
    sort = request.query_params.get("sort", "rating")
    users = User.objects.filter(role=User.Role.FREELANCER).prefetch_related(
        "user_skills__skill", "portfolio")
    if query:
        users = users.filter(Q(first_name__icontains=query) | Q(last_name__icontains=query)
                             | Q(headline__icontains=query)
                             | Q(user_skills__skill__name__icontains=query)).distinct()
    if skill:
        users = users.filter(user_skills__skill__name__iexact=skill).distinct()
    if max_rate:
        users = users.filter(hourly_rate__lte=max_rate)
    users = list(users)
    if rising:
        users = [u for u in users if u.is_rising_talent]
    if sort == "rate_low":
        users.sort(key=lambda u: float(u.hourly_rate or 0))
    elif sort == "jobs":
        users.sort(key=lambda u: -u.completed_jobs)
    elif sort == "new":
        users.sort(key=lambda u: u.date_joined, reverse=True)
    else:  # rating, newcomers keep a fair neutral position
        users.sort(key=lambda u: -(u.average_rating or 3.0))
    return Response(UserSerializer(users, many=True).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def talent_detail(request, user_id):
    user = get_object_or_404(
        User.objects.prefetch_related("user_skills__skill", "portfolio"), id=user_id)
    data = UserSerializer(user).data
    data["portfolio"] = PortfolioItemSerializer(
        user.portfolio.filter(is_public=True), many=True).data
    data["reviews"] = ReviewSerializer(
        Review.objects.filter(target=user).select_related("reviewer", "job"),
        many=True).data
    return Response(data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def change_password(request):
    user = request.user
    if not user.check_password(request.data.get("current_password", "")):
        return err("Current password is incorrect.")
    new = request.data.get("new_password", "")
    if len(new) < 8:
        return err("New password must be at least 8 characters.")
    user.set_password(new)
    user.save()
    return Response({"detail": "Password changed."})


# ------------------------------------------------------------------- jobs --
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def ai_refine(request):
    title = (request.data.get("title") or "").strip()
    draft = (request.data.get("description") or "").strip()
    if len(draft) < 10:
        return err("Write at least a short draft first, then let AI refine it.")
    result = services.refine_job(title or "Untitled job", draft,
                                 request.data.get("category", ""),
                                 request.data.get("budget", ""))
    return Response(result)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def jobs(request):
    user = request.user
    if request.method == "POST":
        if user.role != User.Role.CLIENT:
            return err("Only clients can post jobs.", status.HTTP_403_FORBIDDEN)
        data = request.data
        if not data.get("title") or not data.get("description"):
            return err("Title and description are required.")
        category = None
        if data.get("category"):
            category, _ = Category.objects.get_or_create(name=data["category"])
        job = Job.objects.create(
            client=user, category=category, title=data["title"],
            original_description=data.get("original_description", ""),
            description=data["description"], budget=data.get("budget") or 0,
            deadline=data.get("deadline") or None,
            experience_level=data.get("experience_level", "Intermediate"),
            ai_suggestions=data.get("ai_suggestions", []),
            contract_type=data.get("contract_type", "FIXED"),
            hourly_rate=data.get("hourly_rate") or 0,
            status=Job.Status.OPEN,
        )
        for skill_name in data.get("skills", []):
            skill, _ = Skill.objects.get_or_create(name=str(skill_name).strip())
            job.skills.add(skill)
        # Saved-search alerts: notify freelancers watching for this kind of job.
        haystack = (job.title + " " + job.description + " "
                    + " ".join(s.name for s in job.skills.all())).lower()
        for search in SavedSearch.objects.select_related("user"):
            if search.category and (not job.category or search.category != job.category.name):
                continue
            if search.query and search.query.lower() not in haystack:
                continue
            services.notify(search.user, "New job matches your saved search",
                            f'"{job.title}" ({job.category.name if job.category else "General"})',
                            link=f"job:{job.id}")
        return Response(JobSerializer(job).data, status=status.HTTP_201_CREATED)

    scope = request.query_params.get("scope", "mine")
    if scope == "open":
        qs = Job.objects.filter(status__in=["OPEN", "INVITED"])
    elif scope == "saved":
        qs = Job.objects.filter(saved_by__user=user)
    elif user.role == User.Role.CLIENT:
        qs = Job.objects.filter(client=user)
    else:
        qs = Job.objects.filter(Q(freelancer=user)
                                | Q(invitations__freelancer=user)).distinct()
    if scope not in ["open", "saved"]:
        # Deleted jobs vanish from My jobs (record kept for reason history).
        qs = qs.exclude(Q(status=Job.Status.CANCELLED) & ~Q(delete_reason=""))
    query = request.query_params.get("q", "")
    if query:
        qs = qs.filter(Q(title__icontains=query) | Q(description__icontains=query)
                       | Q(skills__name__icontains=query)).distinct()
    if request.query_params.get("category"):
        qs = qs.filter(category__name=request.query_params["category"])
    if request.query_params.get("status"):
        qs = qs.filter(status=request.query_params["status"])
    data = JobSerializer(qs.select_related("client", "freelancer", "category")
                         .prefetch_related("skills"), many=True).data
    saved_ids = set(SavedJob.objects.filter(user=user).values_list("job_id", flat=True))
    job_objs = {j.id: j for j in qs}
    for item in data:
        item["is_saved"] = item["id"] in saved_ids
        if user.role == User.Role.FREELANCER and item["id"] in job_objs:
            item["my_match"] = services.score_freelancer(job_objs[item["id"]], user)["score"]
    if request.query_params.get("sort") == "match":
        data.sort(key=lambda i: -(i.get("my_match") or 0))
    return Response(data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def toggle_save_job(request, job_id):
    job = get_object_or_404(Job, id=job_id)
    saved, created = SavedJob.objects.get_or_create(user=request.user, job=job)
    if not created:
        saved.delete()
    return Response({"job_id": job.id, "is_saved": created})


@api_view(["GET", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def job_detail(request, job_id):
    job = get_object_or_404(Job.objects.select_related("client", "freelancer", "category")
                            .prefetch_related("skills"), id=job_id)
    if request.method in ["PATCH", "DELETE"]:
        if job.client != request.user:
            return err("Only the job owner can edit or delete this job.",
                       status.HTTP_403_FORBIDDEN)
        if request.method == "DELETE":
            reason = (request.data.get("reason") or "").strip()
            if len(reason) < 5:
                return err("Please give a reason for deleting this job.")
            if job.status in [Job.Status.ACTIVE, Job.Status.IN_REVIEW,
                              Job.Status.REVISION]:
                return err("An active contract cannot be deleted. "
                           "Finish it or open a dispute instead.")
            job.status = Job.Status.CANCELLED
            job.delete_reason = reason
            job.save(update_fields=["status", "delete_reason"])
            for inv in job.invitations.filter(status=Invitation.Status.PENDING):
                inv.status = Invitation.Status.REVOKED
                inv.save(update_fields=["status"])
                services.notify(inv.freelancer, "Job removed",
                       f'The client removed "{job.title}". Reason: {reason}')
            for interest in job.interests.filter(status=JobInterest.Status.PENDING):
                services.notify(interest.freelancer, "Job removed",
                       f'The client removed "{job.title}". Reason: {reason}')
            return Response({"ok": True, "message": "Job deleted with reason saved."})
        data_in = request.data
        for field in ["title", "description", "budget", "deadline",
                      "experience_level", "contract_type", "hourly_rate"]:
            if field in data_in and data_in[field] not in [None, ""]:
                setattr(job, field, data_in[field])
        if data_in.get("category"):
            category, _ = Category.objects.get_or_create(name=data_in["category"])
            job.category = category
        job.save()
        if data_in.get("skills") is not None:
            skills = []
            for name in data_in["skills"]:
                skill, _ = Skill.objects.get_or_create(name=name.strip())
                skills.append(skill)
            job.skills.set(skills)
        return Response(JobSerializer(job).data)
    data = JobSerializer(job).data
    data["submissions"] = SubmissionSerializer(job.submissions.all(), many=True).data
    data["reviews"] = ReviewSerializer(job.reviews.all(), many=True).data
    data["invitations"] = InvitationSerializer(job.invitations.all(), many=True).data
    if request.user.id == job.client_id:
        data["interests"] = JobInterestSerializer(job.interests.all(), many=True).data
    data["milestones"] = MilestoneSerializer(job.milestones.all(), many=True).data
    entries = job.time_entries.all()
    data["time_entries"] = TimeEntrySerializer(entries, many=True).data
    total_minutes = sum(e.minutes for e in entries)
    data["tracked_hours"] = round(total_minutes / 60, 2)
    data["hourly_total"] = float(round(
        Decimal(total_minutes) / 60 * (job.hourly_rate or 0), 2))
    data["interviews"] = InterviewSerializer(job.interviews.all(), many=True).data
    data["disputes"] = DisputeSerializer(job.disputes.all(), many=True).data
    mine = job.interests.filter(freelancer=request.user).first()
    data["my_interest"] = JobInterestSerializer(mine).data if mine else None
    return Response(data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def express_interest(request, job_id):
    """Freelancer reaches out to the client who posted an open job."""
    if request.user.role != User.Role.FREELANCER:
        return err("Only freelancers can express interest in a job.",
                   status.HTTP_403_FORBIDDEN)
    job = get_object_or_404(Job, id=job_id)
    if job.status not in ["OPEN", "INVITED"]:
        return err("This job is no longer open.")
    message = (request.data.get("message") or "").strip()
    if len(message) < 10:
        return err("Write a short message (at least 10 characters) to the client.")
    interest, created = JobInterest.objects.get_or_create(
        job=job, freelancer=request.user, defaults={"message": message})
    if not created:
        return err("You already expressed interest in this job.")
    services.notify(job.client, f"{request.user.display_name} is interested in your job",
                    f'"{job.title}": {message[:140]}', link=f"job:{job.id}")
    return Response(JobInterestSerializer(interest).data,
                    status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def respond_interest(request, interest_id):
    """Client accepts (sends a formal invitation) or declines an interest."""
    interest = get_object_or_404(JobInterest.objects.select_related("job", "freelancer"),
                                 id=interest_id)
    job = interest.job
    if job.client != request.user:
        return err("Only the client who posted this job can respond.",
                   status.HTTP_403_FORBIDDEN)
    action = request.data.get("action")
    if action == "accept":
        interest.status = JobInterest.Status.ACCEPTED
        interest.save(update_fields=["status"])
        result = services.score_freelancer(job, interest.freelancer)
        Invitation.objects.get_or_create(
            job=job, freelancer=interest.freelancer,
            defaults={"match_score": result["score"],
                      "match_reasons": result["reasons"]})
        if job.status == Job.Status.OPEN:
            job.status = Job.Status.INVITED
            job.save(update_fields=["status"])
        services.notify(interest.freelancer, "Your interest was accepted",
                        f'The client invited you to "{job.title}". '
                        "Accept the invitation to start the contract.",
                        link=f"job:{job.id}")
    elif action == "decline":
        interest.status = JobInterest.Status.DECLINED
        interest.save(update_fields=["status"])
        services.notify(interest.freelancer, "Interest update",
                        f'The client chose another direction for "{job.title}". '
                        "Keep going, fair matching will surface more work.")
    else:
        return err("Action must be accept or decline.")
    return Response(JobInterestSerializer(interest).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def candidates(request, job_id):
    job = get_object_or_404(Job, id=job_id)
    if job.client != request.user:
        return err("Only the client who posted this job can view candidates.",
                   status.HTTP_403_FORBIDDEN)
    invited = set(job.invitations.values_list("freelancer_id", flat=True))
    results = []
    for freelancer, result in services.rank_candidates(job):
        data = UserSerializer(freelancer).data
        data.update({"match_score": result["score"], "skill_match": result["skill_match"],
                     "match_reasons": result["reasons"], "breakdown": result["breakdown"],
                     "already_invited": freelancer.id in invited})
        results.append(data)
    return Response(results)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def invite(request, job_id):
    job = get_object_or_404(Job, id=job_id)
    if job.client != request.user:
        return err("Only the job owner can send invitations.", status.HTTP_403_FORBIDDEN)
    if job.status not in [Job.Status.OPEN, Job.Status.INVITED]:
        return err("This job is no longer open for invitations.")
    freelancer_ids = request.data.get("freelancer_ids", [])
    if not freelancer_ids:
        return err("Select at least one freelancer.")
    created = 0
    for fid in freelancer_ids:
        freelancer = User.objects.filter(id=fid, role=User.Role.FREELANCER).first()
        if not freelancer:
            continue
        result = services.score_freelancer(job, freelancer)
        _, was_created = Invitation.objects.get_or_create(
            job=job, freelancer=freelancer,
            defaults={"match_score": result["score"], "match_reasons": result["reasons"]})
        if was_created:
            created += 1
            services.notify(freelancer, f"Exclusive invitation: {job.title}",
                            "You were matched for this job. First to accept gets the contract.",
                            f"/opportunities")
    job.status = Job.Status.INVITED
    job.save(update_fields=["status"])
    return Response({"invited": created, "job": JobSerializer(job).data})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_invitations(request):
    qs = (Invitation.objects.filter(freelancer=request.user)
          .select_related("job", "job__client").prefetch_related("job__skills"))
    return Response(InvitationSerializer(qs, many=True).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def respond_invitation(request, invitation_id):
    """First-to-accept: atomic lock, everyone else is revoked."""
    action = request.data.get("action")
    with db_transaction.atomic():
        invitation = get_object_or_404(
            Invitation.objects.select_for_update().select_related("job"),
            id=invitation_id, freelancer=request.user)
        job = Job.objects.select_for_update().get(id=invitation.job_id)
        if invitation.status != Invitation.Status.PENDING:
            return err("This invitation is no longer pending.")
        if action == "reject":
            invitation.status = Invitation.Status.REJECTED
            invitation.responded_at = timezone.now()
            invitation.save()
            request.user.points = max(0, request.user.points - 1)
            request.user.save(update_fields=["points"])
            return Response(InvitationSerializer(invitation).data)
        if action != "accept":
            return err("Action must be accept or reject.")
        if job.freelancer_id or job.status not in [Job.Status.OPEN, Job.Status.INVITED]:
            invitation.status = Invitation.Status.REVOKED
            invitation.save()
            return err("This job has already been taken by another freelancer.",
                       status.HTTP_409_CONFLICT)
        invitation.status = Invitation.Status.ACCEPTED
        invitation.responded_at = timezone.now()
        invitation.save()
        job.invitations.filter(status=Invitation.Status.PENDING).update(
            status=Invitation.Status.REVOKED)
        job.freelancer = request.user
        job.status = Job.Status.ACTIVE
        job.escrow_held = True
        job.save()
        request.user.points = max(0, request.user.points - 2)
        request.user.save(update_fields=["points"])
        Transaction.objects.create(job=job, payer=job.client, receiver=request.user,
                                   amount=job.budget, kind=Transaction.Kind.ESCROW_HOLD)
        services.notify(job.client, f"Contract started: {job.title}",
                        f"{request.user.display_name} accepted first. Budget is held in escrow.",
                        f"/workspace/{job.id}")
        for other in job.invitations.filter(status=Invitation.Status.REVOKED):
            services.notify(other.freelancer, f"Filled: {job.title}",
                            "Another freelancer accepted first. New matches are on the way.")
    return Response({"invitation": InvitationSerializer(invitation).data,
                     "job": JobSerializer(job).data})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def submit_work(request, job_id):
    job = get_object_or_404(Job, id=job_id)
    if job.freelancer != request.user:
        return err("Only the assigned freelancer can submit work.", status.HTTP_403_FORBIDDEN)
    if job.status not in [Job.Status.ACTIVE, Job.Status.REVISION]:
        return err("Work can only be submitted on an active contract.")
    message = (request.data.get("message") or "").strip()
    if not message:
        return err("Submission notes are required.")
    submission = Submission.objects.create(
        job=job, freelancer=request.user, message=message,
        link=request.data.get("link", ""), file=request.FILES.get("file"))
    job.status = Job.Status.IN_REVIEW
    job.save(update_fields=["status"])
    services.notify(job.client, f"Work submitted: {job.title}",
                    "Review the delivery, then approve or request a revision.",
                    f"/workspace/{job.id}")
    return Response(SubmissionSerializer(submission).data, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def review_submission(request, job_id):
    job = get_object_or_404(Job, id=job_id)
    if job.client != request.user:
        return err("Only the client can review this delivery.", status.HTTP_403_FORBIDDEN)
    if job.status != Job.Status.IN_REVIEW:
        return err("There is no delivery waiting for review.")
    action = request.data.get("action")
    if action == "revision":
        if job.revisions_remaining <= 0:
            return err("No revisions left on this contract.")
        job.revisions_remaining -= 1
        job.status = Job.Status.REVISION
        job.save(update_fields=["revisions_remaining", "status"])
        services.notify(job.freelancer, f"Revision requested: {job.title}",
                        request.data.get("note", "Please check the workspace."),
                        f"/workspace/{job.id}")
        return Response(JobSerializer(job).data)
    if action != "approve":
        return err("Action must be approve or revision.")
    with db_transaction.atomic():
        job.status = Job.Status.COMPLETED
        job.escrow_held = False
        job.save(update_fields=["status", "escrow_held"])
        freelancer = job.freelancer
        freelancer.wallet_balance += Decimal(job.budget)
        freelancer.completed_jobs += 1
        freelancer.points = min(10, freelancer.points + 3)
        freelancer.save(update_fields=["wallet_balance", "completed_jobs", "points"])
        Transaction.objects.create(job=job, payer=job.client, receiver=freelancer,
                                   amount=job.budget, kind=Transaction.Kind.ESCROW_RELEASE)
        services.notify(freelancer, f"Payment released: {job.title}",
                        f"${job.budget} was released from escrow to your wallet.")
    return Response(JobSerializer(job).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def leave_review(request, job_id):
    job = get_object_or_404(Job, id=job_id)
    if job.status != Job.Status.COMPLETED:
        return err("Reviews open after the contract is completed.")
    if request.user not in [job.client, job.freelancer]:
        return err("Only the client and freelancer can review this job.",
                   status.HTTP_403_FORBIDDEN)
    rating = int(request.data.get("rating") or 0)
    comment = (request.data.get("comment") or "").strip()
    if not 1 <= rating <= 5 or not comment:
        return err("Give a rating from 1 to 5 and write a short comment.")
    target = job.freelancer if request.user == job.client else job.client
    review, created = Review.objects.get_or_create(
        job=job, reviewer=request.user,
        defaults={"target": target, "rating": rating, "comment": comment})
    if not created:
        return err("You already reviewed this job.")
    services.notify(target, f"New {rating}-star review", comment)
    return Response(ReviewSerializer(review).data, status=status.HTTP_201_CREATED)


# ------------------------------------------------------- messages & misc --
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def messages(request):
    user = request.user
    if request.method == "POST":
        recipient = get_object_or_404(User, id=request.data.get("recipient"))
        if Block.objects.filter(blocker=recipient, blocked=user).exists():
            return err("You cannot message this user.", status.HTTP_403_FORBIDDEN)
        content = (request.data.get("content") or "").strip()
        attachment = request.FILES.get("attachment")
        if not content and not attachment:
            return err("Message cannot be empty.")
        if attachment and attachment.size > 10 * 1024 * 1024:
            return err("Attachment must be under 10 MB.")
        job = Job.objects.filter(id=request.data.get("job")).first()
        reply_to = Message.objects.filter(
            id=request.data.get("reply_to")).first()
        message = Message.objects.create(
            sender=user, recipient=recipient, content=content, job=job,
            attachment=attachment, reply_to=reply_to)
        preview = content[:120] or "Sent an attachment"
        services.notify(recipient, f"Message from {user.display_name}", preview,
                        "/messages")
        return Response(MessageSerializer(message).data, status=status.HTTP_201_CREATED)
    qs = Message.objects.filter(Q(sender=user) | Q(recipient=user)).select_related("sender")
    partner = request.query_params.get("partner")
    if partner:
        qs = qs.filter(Q(sender_id=partner) | Q(recipient_id=partner))
        Message.objects.filter(sender_id=partner, recipient=user, is_read=False).update(is_read=True)
    return Response(MessageSerializer(qs, many=True).data)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def message_detail(request, pk):
    message = get_object_or_404(Message, id=pk, sender=request.user)
    if request.method == "DELETE":
        message.is_deleted = True
        message.content = ""
        message.attachment = None
        message.save(update_fields=["is_deleted", "content", "attachment"])
        return Response(MessageSerializer(message).data)
    content = (request.data.get("content") or "").strip()
    if not content:
        return err("Message cannot be empty.")
    message.content = content
    message.is_edited = True
    message.save(update_fields=["content", "is_edited"])
    return Response(MessageSerializer(message).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def messages_unread(request):
    return Response({"unread": Message.objects.filter(
        recipient=request.user, is_read=False).count()})


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def notifications(request):
    touch_presence(request.user)
    if request.method == "POST":
        request.user.notifications.filter(is_read=False).update(is_read=True)
        return Response({"ok": True})
    return Response(NotificationSerializer(request.user.notifications.all()[:50],
                                           many=True).data)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def portfolio(request):
    if request.method == "POST":
        item = PortfolioItem.objects.create(
            user=request.user, title=request.data.get("title", "Untitled"),
            description=request.data.get("description", ""),
            link=request.data.get("link", ""), tags=request.data.get("tags", []))
        return Response(PortfolioItemSerializer(item).data, status=status.HTTP_201_CREATED)
    return Response(PortfolioItemSerializer(request.user.portfolio.all(), many=True).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def dashboard(request):
    touch_presence(request.user)
    user = request.user
    if user.role == User.Role.CLIENT:
        jobs_qs = Job.objects.filter(client=user)
        return Response({
            "role": user.role,
            "total_jobs": jobs_qs.count(),
            "active": jobs_qs.filter(status__in=["ACTIVE", "IN_REVIEW", "REVISION"]).count(),
            "completed": jobs_qs.filter(status="COMPLETED").count(),
            "total_spent": str(sum((j.budget for j in jobs_qs.filter(status="COMPLETED")),
                                   Decimal(0))),
            "recent_jobs": JobSerializer(jobs_qs[:6], many=True).data,
        })
    invitations = Invitation.objects.filter(freelancer=user)
    return Response({
        "role": user.role,
        "pending_invitations": invitations.filter(status="PENDING").count(),
        "active": user.active_jobs_count,
        "completed": user.completed_jobs,
        "points": user.points,
        "wallet_balance": str(user.wallet_balance),
        "rating": user.average_rating,
        "recent_jobs": JobSerializer(
            Job.objects.filter(freelancer=user)[:6], many=True).data,
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def transactions(request):
    qs = Transaction.objects.filter(Q(payer=request.user) | Q(receiver=request.user))
    return Response(TransactionSerializer(qs.order_by("-created_at"), many=True).data)


# ------------------------------------------------- milestones / alerts --
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def add_milestone(request, job_id):
    job = get_object_or_404(Job, id=job_id)
    if request.user.id not in [job.client_id, job.freelancer_id]:
        return err("Only contract parties can add milestones.",
                   status.HTTP_403_FORBIDDEN)
    title = (request.data.get("title") or "").strip()
    try:
        amount = Decimal(str(request.data.get("amount")))
    except Exception:
        return err("Enter a valid milestone amount.")
    if not title or amount <= 0:
        return err("Milestone title and a positive amount are required.")
    milestone = Milestone.objects.create(job=job, title=title, amount=amount)
    if job.freelancer:
        services.notify(job.freelancer, "New milestone added",
                        f'"{title}" (${amount}) on "{job.title}"', link=f"job:{job.id}")
    return Response(MilestoneSerializer(milestone).data, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def release_milestone(request, milestone_id):
    milestone = get_object_or_404(
        Milestone.objects.select_related("job", "job__freelancer", "job__client"),
        id=milestone_id)
    job = milestone.job
    if job.client != request.user:
        return err("Only the client can release a milestone.", status.HTTP_403_FORBIDDEN)
    if milestone.status == Milestone.Status.RELEASED:
        return err("This milestone was already released.")
    if not job.freelancer:
        return err("Assign a freelancer before releasing milestones.")
    milestone.status = Milestone.Status.RELEASED
    milestone.released_at = timezone.now()
    milestone.save(update_fields=["status", "released_at"])
    freelancer = job.freelancer
    freelancer.wallet_balance += milestone.amount
    freelancer.save(update_fields=["wallet_balance"])
    Transaction.objects.create(job=job, payer=request.user, receiver=freelancer,
                               amount=milestone.amount, kind=Transaction.Kind.ESCROW_RELEASE)
    services.notify(freelancer, "Milestone payment released",
                    f'${milestone.amount} for "{milestone.title}" is in your wallet.',
                    link=f"job:{job.id}")
    return Response(MilestoneSerializer(milestone).data)


@api_view(["GET", "POST", "DELETE"])
@permission_classes([IsAuthenticated])
def saved_searches(request):
    if request.method == "POST":
        query = (request.data.get("query") or "").strip()
        category = (request.data.get("category") or "").strip()
        if not query and not category:
            return err("Give a keyword or a category to watch.")
        search, _ = SavedSearch.objects.get_or_create(
            user=request.user, query=query, category=category)
        return Response(SavedSearchSerializer(search).data, status=status.HTTP_201_CREATED)
    if request.method == "DELETE":
        SavedSearch.objects.filter(user=request.user,
                                   id=request.data.get("id")).delete()
        return Response({"ok": True})
    return Response(SavedSearchSerializer(request.user.saved_searches.all(),
                                          many=True).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def skill_test(request):
    """Short skill quiz result; 70%+ earns a Verified badge on that skill."""
    skill_name = (request.data.get("skill") or "").strip()
    # Server-side scoring: client sends chosen answer indexes only.
    QUIZ_ANSWERS = [0, 1, 1]
    answers = request.data.get("answers")
    if not isinstance(answers, list) or len(answers) != len(QUIZ_ANSWERS):
        return err("Answer all quiz questions.")
    correct = sum(1 for given, right in zip(answers, QUIZ_ANSWERS)
                  if given == right)
    score = round(100 * correct / len(QUIZ_ANSWERS))
    skill = Skill.objects.filter(name__iexact=skill_name).first()
    user_skill = UserSkill.objects.filter(user=request.user, skill=skill).first()
    if not user_skill:
        return err("Add this skill to your profile first.")
    passed = score >= 70
    if passed:
        user_skill.verified = True
        user_skill.save(update_fields=["verified"])
    return Response({"skill": skill.name, "score": score, "passed": passed,
                     "verified": user_skill.verified})


# Typing indicators: tiny in-memory store, fine for a single-server demo.
_TYPING = {}


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def typing(request):
    import time
    if request.method == "POST":
        _TYPING[(request.user.id, int(request.data.get("partner", 0)))] = time.time()
        return Response({"ok": True})
    partner = int(request.query_params.get("partner", 0))
    last = _TYPING.get((partner, request.user.id), 0)
    return Response({"typing": (time.time() - last) < 4})


# ------------------------------------------- services / hourly / trust --
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def services_list(request):
    if request.method == "POST":
        if request.user.role != User.Role.FREELANCER:
            return err("Only freelancers can publish service packages.",
                       status.HTTP_403_FORBIDDEN)
        data = request.data
        tiers = data.get("tiers") or []
        if not data.get("title") or not tiers:
            return err("Title and at least one pricing tier are required.")
        category = None
        if data.get("category"):
            category, _ = Category.objects.get_or_create(name=data["category"])
        service = ServicePackage.objects.create(
            freelancer=request.user, category=category, title=data["title"],
            description=data.get("description", ""), tiers=tiers)
        return Response(ServicePackageSerializer(service).data,
                        status=status.HTTP_201_CREATED)
    qs = ServicePackage.objects.filter(is_active=True).select_related("freelancer", "category")
    query = request.query_params.get("q", "")
    if query:
        qs = qs.filter(Q(title__icontains=query) | Q(description__icontains=query))
    if request.query_params.get("category"):
        qs = qs.filter(category__name=request.query_params["category"])
    return Response(ServicePackageSerializer(qs, many=True).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def order_service(request, service_id):
    """Ordering a package creates a contract job directly (escrow held)."""
    if request.user.role != User.Role.CLIENT:
        return err("Only clients can order services.", status.HTTP_403_FORBIDDEN)
    service = get_object_or_404(ServicePackage, id=service_id, is_active=True)
    tier_name = request.data.get("tier", "Standard")
    tier = next((t for t in service.tiers if t.get("name") == tier_name),
                service.tiers[0] if service.tiers else None)
    if not tier:
        return err("This service has no pricing tiers.")
    price = Decimal(str(tier.get("price", 0)))
    job = Job.objects.create(
        client=request.user, freelancer=service.freelancer, category=service.category,
        title=f"{service.title} ({tier.get('name', 'Package')})",
        description=(request.data.get("requirements") or service.description),
        budget=price, experience_level="Intermediate",
        revisions_remaining=int(tier.get("revisions", 2)),
        status=Job.Status.ACTIVE, escrow_held=True)
    Transaction.objects.create(job=job, payer=request.user,
                               receiver=service.freelancer, amount=price,
                               kind=Transaction.Kind.ESCROW_HOLD)
    service.orders_count += 1
    service.save(update_fields=["orders_count"])
    services.notify(service.freelancer, "New service order",
                    f'{request.user.display_name} ordered "{service.title}" '
                    f'({tier.get("name")}, ${price}).', link=f"job:{job.id}")
    return Response(JobSerializer(job).data, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def log_time(request, job_id):
    job = get_object_or_404(Job, id=job_id)
    if job.freelancer != request.user:
        return err("Only the assigned freelancer can log time.",
                   status.HTTP_403_FORBIDDEN)
    try:
        minutes = int(request.data.get("minutes", 0))
    except (TypeError, ValueError):
        return err("Enter minutes as a number.")
    if minutes <= 0 or minutes > 24 * 60:
        return err("Minutes must be between 1 and 1440.")
    entry = TimeEntry.objects.create(job=job, freelancer=request.user,
                                     minutes=minutes,
                                     note=request.data.get("note", ""))
    return Response(TimeEntrySerializer(entry).data, status=status.HTTP_201_CREATED)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def consultations(request):
    if request.method == "POST":
        freelancer = get_object_or_404(User, id=request.data.get("freelancer"))
        minutes = int(request.data.get("minutes", 30))
        rate = freelancer.consultation_rate or freelancer.hourly_rate or Decimal("20")
        price = (rate * Decimal(minutes) / Decimal(60)).quantize(Decimal("0.01"))
        booking = Consultation.objects.create(
            freelancer=freelancer, client=request.user, minutes=minutes,
            price=price, slot=request.data.get("slot"),
            meeting_link=f"https://meet.flexflow.example/demo-{freelancer.username}-{minutes}m")
        services.notify(freelancer, "Consultation booked",
                        f"{request.user.display_name} booked {minutes} minutes "
                        f"for ${price}.", link="/messages")
        return Response(ConsultationSerializer(booking).data,
                        status=status.HTTP_201_CREATED)
    qs = Consultation.objects.filter(
        Q(client=request.user) | Q(freelancer=request.user)).select_related(
        "client", "freelancer")
    return Response(ConsultationSerializer(qs, many=True).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def payment_checkout(request):
    """Start a sandbox gateway checkout (bKash/Nagad/card via aggregator)."""
    import uuid
    try:
        amount = Decimal(str(request.data.get("amount")))
    except Exception:
        return err("Enter a valid amount.")
    if amount <= 0:
        return err("Amount must be positive.")
    method = request.data.get("method", "bkash")
    phone = (request.data.get("phone") or "").strip()
    if method in ["bkash", "nagad", "rocket"]:
        digits = "".join(ch for ch in phone if ch.isdigit())
        if not (digits.startswith("01") and len(digits) == 11):
            return err("Enter a valid 11-digit mobile number (01XXXXXXXXX) "
                       f"for {method}.")
    intent = PaymentIntent.objects.create(
        user=request.user, amount=amount,
        method=method,
        tran_id=f"FF{uuid.uuid4().hex[:14].upper()}")
    return Response({**PaymentIntentSerializer(intent).data,
                     "gateway": "sandbox",
                     "message": "Sandbox checkout created. Confirm to simulate "
                                "a successful gateway callback."},
                    status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def payment_confirm(request):
    """Simulated server-verified gateway callback; credits the wallet."""
    intent = get_object_or_404(PaymentIntent, tran_id=request.data.get("tran_id"),
                               user=request.user)
    if intent.status == PaymentIntent.Status.PAID:
        return err("This payment was already confirmed.")
    if request.data.get("result") == "fail":
        intent.status = PaymentIntent.Status.FAILED
        intent.save(update_fields=["status"])
        return Response(PaymentIntentSerializer(intent).data)
    intent.status = PaymentIntent.Status.PAID
    intent.save(update_fields=["status"])
    request.user.wallet_balance += intent.amount
    request.user.payment_verified = True
    request.user.save(update_fields=["wallet_balance", "payment_verified"])
    services.notify(request.user, "Payment successful",
                    f"${intent.amount} added to your wallet via {intent.method} "
                    f"(sandbox). Transaction {intent.tran_id}.")
    return Response(PaymentIntentSerializer(intent).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def schedule_interview(request, job_id):
    job = get_object_or_404(Job, id=job_id)
    freelancer = get_object_or_404(User, id=request.data.get("freelancer"))
    if job.client != request.user:
        return err("Only the client can schedule interviews.",
                   status.HTTP_403_FORBIDDEN)
    interview = Interview.objects.create(
        job=job, client=request.user, freelancer=freelancer,
        slot=request.data.get("slot"),
        meeting_link=f"https://meet.flexflow.example/interview-{job.id}")
    services.notify(freelancer, "Interview scheduled",
                    f'For "{job.title}" at {interview.slot}. '
                    f"Join: {interview.meeting_link}", link=f"job:{job.id}")
    return Response(InterviewSerializer(interview).data,
                    status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def raise_dispute(request, job_id):
    job = get_object_or_404(Job, id=job_id)
    if request.user.id not in [job.client_id, job.freelancer_id]:
        return err("Only contract parties can raise a dispute.",
                   status.HTTP_403_FORBIDDEN)
    reason = (request.data.get("reason") or "").strip()
    if len(reason) < 10:
        return err("Describe the problem in at least 10 characters.")
    dispute = Dispute.objects.create(job=job, raised_by=request.user, reason=reason)
    other = job.freelancer if request.user.id == job.client_id else job.client
    if other:
        services.notify(other, "Dispute opened",
                        f'A dispute was opened on "{job.title}". '
                        "FlexFlow support will review the contract.",
                        link=f"job:{job.id}")
    return Response(DisputeSerializer(dispute).data, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def report_user(request, user_id):
    target = get_object_or_404(User, id=user_id)
    Report.objects.create(reporter=request.user, target=target,
                          reason=(request.data.get("reason") or "Reported from profile"))
    return Response({"ok": True, "message": "Report received. Our team will review."})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def block_user(request, user_id):
    target = get_object_or_404(User, id=user_id)
    block, created = Block.objects.get_or_create(blocker=request.user, blocked=target)
    if not created:
        block.delete()
    return Response({"blocked": created})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def verify_identity(request):
    """Demo identity check; production would use NID/passport verification."""
    request.user.identity_verified = True
    request.user.save(update_fields=["identity_verified"])
    return Response(UserSerializer(request.user).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def milestone_respond(request, milestone_id):
    milestone = get_object_or_404(Milestone.objects.select_related("job"),
                                  id=milestone_id)
    if milestone.job.client != request.user:
        return err("Only the client can respond.", status.HTTP_403_FORBIDDEN)
    action = request.data.get("action")
    milestone.status = (Milestone.Status.PENDING if action == "approve"
                        else Milestone.Status.DECLINED)
    milestone.save(update_fields=["status"])
    if milestone.job.freelancer:
        services.notify(milestone.job.freelancer,
                        f"Extra work {milestone.status.lower()}",
                        f'"{milestone.title}" (${milestone.amount}) was '
                        f"{milestone.status.lower()} by the client.",
                        link=f"job:{milestone.job.id}")
    return Response(MilestoneSerializer(milestone).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def withdraw(request):
    """Withdrawal request with fee shown upfront (1.5% bKash, min $1)."""
    try:
        amount = Decimal(str(request.data.get("amount")))
    except Exception:
        return err("Enter a valid amount.")
    fee = max(Decimal("1.00"), (amount * Decimal("0.015")).quantize(Decimal("0.01")))
    if amount <= 0 or amount + fee > request.user.wallet_balance:
        return err(f"You need ${amount + fee} including the ${fee} fee.")
    # Validate method + phone BEFORE touching the wallet, otherwise a
    # rejected withdrawal would still deduct the balance.
    method = request.data.get("method", "bkash")
    if method not in ["bkash", "nagad", "rocket"]:
        return err("Choose bKash, Nagad or Rocket for withdrawal.")
    phone = (request.data.get("phone") or "").strip()
    digits = "".join(ch for ch in phone if ch.isdigit())
    if not (digits.startswith("01") and len(digits) == 11):
        return err("Enter a valid 11-digit mobile number (01XXXXXXXXX).")
    request.user.wallet_balance -= amount + fee
    request.user.save(update_fields=["wallet_balance"])
    record = Withdrawal.objects.create(user=request.user, amount=amount, fee=fee,
                                       method=method)
    services.notify(request.user, "Withdrawal requested",
                    f"${amount} to {record.method} (fee ${fee}). "
                    "Usually arrives within 1 business day.")
    return Response({"id": record.id, "amount": str(amount), "fee": str(fee),
                     "method": record.method, "status": record.status},
                    status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def pitch_helper(request, job_id):
    """Draft an interest pitch from the freelancer's own skills."""
    job = get_object_or_404(Job, id=job_id)
    user = request.user
    mine = {us.skill.name for us in user.user_skills.select_related("skill")}
    needed = [s.name for s in job.skills.all()]
    matched = [n for n in needed if n in mine] or needed[:2]
    pitch = (f"Hello, I can help with {job.title}. "
             f"My strongest match is {', '.join(matched)}. "
             f"I have completed {user.completed_jobs} jobs on FlexFlow"
             + (f" with a {user.average_rating} star rating" if user.average_rating else "")
             + ". I will share progress updates and deliver on time. "
               "Happy to start with a small first milestone.")
    return Response({"pitch": pitch, "matched_skills": matched,
                     "missing_skills": [n for n in needed if n not in mine]})


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def talent_pool(request):
    if request.method == "POST":
        freelancer = get_object_or_404(User, id=request.data.get("freelancer"))
        saved, created = SavedTalent.objects.get_or_create(
            client=request.user, freelancer=freelancer)
        if not created:
            saved.delete()
        return Response({"saved": created})
    ids = request.user.talent_pool.values_list("freelancer_id", flat=True)
    return Response(UserSerializer(User.objects.filter(id__in=ids), many=True).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def duplicate_job(request, job_id):
    job = get_object_or_404(Job, id=job_id, client=request.user)
    clone = Job.objects.create(
        client=request.user, category=job.category, title=job.title,
        description=job.description, budget=job.budget,
        experience_level=job.experience_level, contract_type=job.contract_type,
        hourly_rate=job.hourly_rate, status=Job.Status.OPEN)
    clone.skills.set(job.skills.all())
    return Response(JobSerializer(clone).data, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def cancel_ghost(request, job_id):
    """Client cancels when freelancer vanished; escrow refunded."""
    job = get_object_or_404(Job, id=job_id, client=request.user)
    if job.status not in [Job.Status.ACTIVE, Job.Status.IN_REVIEW, Job.Status.REVISION]:
        return err("Only an active contract can be cancelled this way.")
    job.status = Job.Status.CANCELLED
    job.escrow_held = False
    job.save(update_fields=["status", "escrow_held"])
    Transaction.objects.create(job=job, payer=job.freelancer, receiver=request.user,
                               amount=job.budget, kind=Transaction.Kind.REFUND)
    request.user.wallet_balance += job.budget
    request.user.save(update_fields=["wallet_balance"])
    if job.freelancer:
        services.notify(job.freelancer, "Contract cancelled",
                        f'"{job.title}" was cancelled and escrow refunded.')
    return Response(JobSerializer(job).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def auto_release_check(request):
    """Release escrow when client stayed silent 7+ days after submission."""
    from datetime import timedelta
    cutoff = timezone.now() - timedelta(days=7)
    released = []
    jobs = Job.objects.filter(status=Job.Status.IN_REVIEW,
                              freelancer=request.user).select_related("client")
    for job in jobs:
        last = job.submissions.order_by("-created_at").first()
        if last and last.created_at < cutoff:
            job.status = Job.Status.COMPLETED
            job.escrow_held = False
            job.save(update_fields=["status", "escrow_held"])
            request.user.wallet_balance += job.budget
            request.user.completed_jobs += 1
            request.user.save(update_fields=["wallet_balance", "completed_jobs"])
            Transaction.objects.create(job=job, payer=job.client,
                                       receiver=request.user, amount=job.budget,
                                       kind=Transaction.Kind.ESCROW_RELEASE)
            released.append(job.id)
    return Response({"released_jobs": released})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def analytics(request):
    user = request.user
    earned = Transaction.objects.filter(receiver=user,
                                        kind=Transaction.Kind.ESCROW_RELEASE)
    spent = Transaction.objects.filter(payer=user,
                                       kind=Transaction.Kind.ESCROW_HOLD)
    rates = [float(u.hourly_rate) for u in User.objects.filter(
        role=User.Role.FREELANCER, hourly_rate__gt=0)]
    return Response({
        "total_earned": float(sum(t.amount for t in earned)),
        "total_spent": float(sum(t.amount for t in spent)),
        "contracts": earned.count(),
        "avg_freelancer_rate": round(sum(rates) / len(rates), 2) if rates else 0,
        "your_rate": float(user.hourly_rate),
        "repeat_clients": len({t.payer_id for t in earned}),
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def invoice(request, job_id):
    job = get_object_or_404(Job, id=job_id)
    if request.user.id not in [job.client_id, job.freelancer_id]:
        return err("Not your contract.", status.HTTP_403_FORBIDDEN)
    lines = [
        "FLEXFLOW INVOICE", f"Contract: {job.title}", f"Job ID: {job.id}",
        f"Client: {job.client.display_name}",
        f"Freelancer: {job.freelancer.display_name if job.freelancer else '-'}",
        f"Budget: ${job.budget}", f"Status: {job.status}",
        f"Date: {timezone.now().date()}",
        "Escrow held and released through FlexFlow wallet.",
    ]
    from django.http import HttpResponse
    response = HttpResponse("\n".join(lines), content_type="text/plain")
    response["Content-Disposition"] = f'attachment; filename="flexflow-invoice-{job.id}.txt"'
    return response


# Password reset (demo): token shown in-app because no email service yet.
_RESET_TOKENS = {}

@api_view(["POST"])
def forgot_password(request):
    import secrets
    ident = (request.data.get("identifier") or "").strip()
    user = User.objects.filter(Q(username__iexact=ident) |
                               Q(email__iexact=ident)).first()
    if not user:
        return err("No account found with that username or email.")
    token = secrets.token_hex(4)
    _RESET_TOKENS[token] = user.id
    return Response({"message": "Reset code created (demo: shown here, "
                     "live version emails it).", "reset_code": token})


@api_view(["POST"])
def reset_password(request):
    token = (request.data.get("code") or "").strip()
    new_password = request.data.get("new_password") or ""
    user_id = _RESET_TOKENS.pop(token, None)
    if not user_id:
        return err("Invalid or expired reset code.")
    if len(new_password) < 8:
        return err("New password must be at least 8 characters.")
    user = get_object_or_404(User, id=user_id)
    user.set_password(new_password)
    user.save(update_fields=["password"])
    return Response({"message": "Password reset. Sign in with the new password."})
