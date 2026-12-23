from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        CLIENT = "CLIENT", "Client"
        FREELANCER = "FREELANCER", "Freelancer"
        ADMIN = "ADMIN", "Admin"

    role = models.CharField(max_length=12, choices=Role.choices, default=Role.FREELANCER)
    headline = models.CharField(max_length=160, blank=True)
    bio = models.TextField(blank=True)
    location = models.CharField(max_length=120, blank=True, default="Dhaka, Bangladesh")
    hourly_rate = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    is_online = models.BooleanField(default=False)
    last_seen = models.DateTimeField(null=True, blank=True)
    points = models.FloatField(default=10)
    last_point_recovery = models.DateTimeField(auto_now_add=True)
    completed_jobs = models.PositiveIntegerField(default=0)
    wallet_balance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    is_available = models.BooleanField(default=True)
    payment_verified = models.BooleanField(default=False)
    identity_verified = models.BooleanField(default=False)
    video_intro_url = models.URLField(blank=True)
    consultation_rate = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    queue_limit = models.PositiveSmallIntegerField(default=5)
    min_budget = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    vacation_mode = models.BooleanField(default=False)
    faq = models.TextField(blank=True)

    @property
    def online_now(self):
        """Really online: seen in the last 2 minutes."""
        if not self.last_seen:
            return False
        from django.utils import timezone
        return (timezone.now() - self.last_seen).total_seconds() < 120

    @property
    def display_name(self):
        return self.get_full_name() or self.username

    @property
    def average_rating(self):
        agg = self.reviews_received.aggregate(v=models.Avg("rating"))["v"]
        return round(agg, 2) if agg else 0

    @property
    def active_jobs_count(self):
        return self.assigned_jobs.filter(status__in=["ACTIVE", "IN_REVIEW", "REVISION"]).count()

    @property
    def success_score(self):
        """0-100 reputation: rating, completion volume, verified skills."""
        rating_part = (self.average_rating / 5 * 60) if self.average_rating else 48
        volume_part = min(25, self.completed_jobs * 2.5)
        verified = self.user_skills.filter(verified=True).count()
        skill_part = min(15, verified * 5)
        return round(min(100, rating_part + volume_part + skill_part))

    @property
    def level(self):
        if self.completed_jobs >= 20 and self.success_score >= 90:
            return "Top Rated"
        if self.completed_jobs >= 8 and self.success_score >= 80:
            return "Level 2"
        if self.completed_jobs >= 3 and self.success_score >= 65:
            return "Level 1"
        return "Rising Talent" if self.is_rising_talent else "New"

    @property
    def is_rising_talent(self):
        return self.role == self.Role.FREELANCER and self.completed_jobs < 3


class Skill(models.Model):
    name = models.CharField(max_length=80, unique=True)

    def __str__(self):
        return self.name


class UserSkill(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="user_skills")
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name="users")
    level = models.PositiveSmallIntegerField(default=3)
    years = models.FloatField(default=0)
    verified = models.BooleanField(default=False)

    class Meta:
        unique_together = ("user", "skill")


class Category(models.Model):
    name = models.CharField(max_length=80, unique=True)
    icon = models.CharField(max_length=40, blank=True)


class Job(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        OPEN = "OPEN", "Open"
        INVITED = "INVITED", "Invited"
        ACTIVE = "ACTIVE", "Active"
        IN_REVIEW = "IN_REVIEW", "In review"
        REVISION = "REVISION", "Revision requested"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    client = models.ForeignKey(User, on_delete=models.CASCADE, related_name="posted_jobs")
    freelancer = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="assigned_jobs")
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True)
    title = models.CharField(max_length=200)
    original_description = models.TextField(blank=True)
    description = models.TextField()
    budget = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    deadline = models.DateField(null=True, blank=True)
    experience_level = models.CharField(max_length=30, default="Intermediate")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    skills = models.ManyToManyField(Skill, related_name="jobs", blank=True)
    ai_suggestions = models.JSONField(default=list, blank=True)
    revisions_remaining = models.PositiveSmallIntegerField(default=3)
    escrow_held = models.BooleanField(default=False)
    delete_reason = models.TextField(blank=True)
    contract_type = models.CharField(max_length=10, default="FIXED")
    hourly_rate = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class Invitation(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        REJECTED = "REJECTED", "Rejected"
        REVOKED = "REVOKED", "Revoked (filled)"
        EXPIRED = "EXPIRED", "Expired"

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="invitations")
    freelancer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="invitations")
    match_score = models.FloatField(default=0)
    match_reasons = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("job", "freelancer")
        ordering = ["-match_score"]


class Submission(models.Model):
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="submissions")
    freelancer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="submissions")
    message = models.TextField()
    link = models.URLField(blank=True)
    file = models.FileField(upload_to="submissions/", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Review(models.Model):
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="reviews")
    reviewer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reviews_given")
    target = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reviews_received")
    rating = models.PositiveSmallIntegerField()
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("job", "reviewer")


class Transaction(models.Model):
    class Kind(models.TextChoices):
        ESCROW_HOLD = "ESCROW_HOLD", "Escrow held"
        ESCROW_RELEASE = "ESCROW_RELEASE", "Escrow released"
        REFUND = "REFUND", "Refund"

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="transactions")
    payer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="payments_made")
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name="payments_received")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    created_at = models.DateTimeField(auto_now_add=True)


class Message(models.Model):
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="messages", null=True, blank=True)
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sent_messages")
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="received_messages")
    content = models.TextField(blank=True)
    attachment = models.FileField(upload_to="messages/", null=True, blank=True)
    reply_to = models.ForeignKey("self", on_delete=models.SET_NULL,
                                 null=True, blank=True, related_name="replies")
    is_edited = models.BooleanField(default=False)
    is_deleted = models.BooleanField(default=False)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    link = models.CharField(max_length=200, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class PortfolioItem(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="portfolio")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    link = models.URLField(blank=True)
    tags = models.JSONField(default=list, blank=True)
    is_public = models.BooleanField(default=True)
    order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "-created_at"]


class SavedJob(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="saved_jobs")
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="saved_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ["user", "job"]
        ordering = ["-created_at"]


class JobInterest(models.Model):
    """A freelancer reaching out about an open job (not only client invites)."""
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        DECLINED = "DECLINED", "Declined"

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="interests")
    freelancer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="job_interests")
    message = models.TextField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ["job", "freelancer"]
        ordering = ["-created_at"]


class Milestone(models.Model):
    class Status(models.TextChoices):
        PROPOSED = "PROPOSED", "Proposed"
        PENDING = "PENDING", "Pending"
        RELEASED = "RELEASED", "Released"
        DECLINED = "DECLINED", "Declined"

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="milestones")
    title = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    released_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]


class SavedSearch(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="saved_searches")
    query = models.CharField(max_length=200, blank=True)
    category = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class ServicePackage(models.Model):
    """Fiverr-style packaged service with Basic/Standard/Premium tiers."""
    freelancer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="services")
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    tiers = models.JSONField(default=list)  # [{name, price, days, revisions, features}]
    is_active = models.BooleanField(default=True)
    orders_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-orders_count", "-created_at"]


class TimeEntry(models.Model):
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="time_entries")
    freelancer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="time_entries")
    minutes = models.PositiveIntegerField()
    note = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Consultation(models.Model):
    class Status(models.TextChoices):
        BOOKED = "BOOKED", "Booked"
        DONE = "DONE", "Done"
        CANCELLED = "CANCELLED", "Cancelled"

    freelancer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="consultations")
    client = models.ForeignKey(User, on_delete=models.CASCADE, related_name="booked_consultations")
    minutes = models.PositiveSmallIntegerField(default=30)
    price = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    slot = models.DateTimeField()
    meeting_link = models.URLField(blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.BOOKED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["slot"]


class PaymentIntent(models.Model):
    """Sandbox gateway checkout (SSLCommerz-style) funding wallet/escrow."""
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PAID = "PAID", "Paid"
        FAILED = "FAILED", "Failed"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="payments")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    method = models.CharField(max_length=30, default="bkash")
    tran_id = models.CharField(max_length=60, unique=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)


class Interview(models.Model):
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="interviews")
    client = models.ForeignKey(User, on_delete=models.CASCADE, related_name="interviews_sent")
    freelancer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="interviews_received")
    slot = models.DateTimeField()
    meeting_link = models.URLField(blank=True)
    status = models.CharField(max_length=12, default="SCHEDULED")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["slot"]


class Dispute(models.Model):
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="disputes")
    raised_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="disputes_raised")
    reason = models.TextField()
    status = models.CharField(max_length=12, default="OPEN")
    created_at = models.DateTimeField(auto_now_add=True)


class Report(models.Model):
    reporter = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reports_made")
    target = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reports_received")
    reason = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)


class Block(models.Model):
    blocker = models.ForeignKey(User, on_delete=models.CASCADE, related_name="blocks_made")
    blocked = models.ForeignKey(User, on_delete=models.CASCADE, related_name="blocks_received")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ["blocker", "blocked"]


class SavedTalent(models.Model):
    """A client's talent pool for future hiring."""
    client = models.ForeignKey(User, on_delete=models.CASCADE, related_name="talent_pool")
    freelancer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="saved_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ["client", "freelancer"]


class Withdrawal(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="withdrawals")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    method = models.CharField(max_length=20, default="bkash")
    status = models.CharField(max_length=12, default="PENDING")
    created_at = models.DateTimeField(auto_now_add=True)
