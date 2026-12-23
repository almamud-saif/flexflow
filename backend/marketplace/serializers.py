from rest_framework import serializers

from .models import (Category, Consultation, Dispute, Interview, Invitation, Job, JobInterest, Message,
                     Milestone, Notification, PaymentIntent,
                     PortfolioItem, Review, SavedSearch, ServicePackage, Skill, Submission,
                     TimeEntry, Transaction, User)


class SkillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = ["id", "name"]


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "icon"]


class UserSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="display_name", read_only=True)
    rating = serializers.FloatField(source="average_rating", read_only=True)
    active_jobs = serializers.IntegerField(source="active_jobs_count", read_only=True)
    rising_talent = serializers.BooleanField(source="is_rising_talent", read_only=True)
    success_score = serializers.IntegerField(read_only=True)
    is_online = serializers.BooleanField(source="online_now", read_only=True)
    last_seen = serializers.DateTimeField(read_only=True)
    level = serializers.CharField(read_only=True)
    skills = serializers.SerializerMethodField()
    portfolio = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "name", "email", "role", "headline", "bio",
                  "location", "hourly_rate", "is_online", "last_seen", "points", "completed_jobs",
                  "wallet_balance", "rating", "active_jobs", "rising_talent", "success_score",
                  "level", "is_available", "payment_verified", "identity_verified",
                  "video_intro_url", "consultation_rate", "queue_limit", "min_budget",
                  "vacation_mode", "faq",
                  "skills", "portfolio"]

    def get_skills(self, user):
        return [{"name": us.skill.name, "level": us.level, "years": us.years, "verified": us.verified}
                for us in user.user_skills.select_related("skill").all()]

    def get_portfolio(self, user):
        return PortfolioItemSerializer(user.portfolio.filter(is_public=True), many=True).data


class PortfolioItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = PortfolioItem
        fields = ["id", "title", "description", "link", "tags", "is_public", "order"]


class JobSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source="client.display_name", read_only=True)
    freelancer_name = serializers.SerializerMethodField()
    category_name = serializers.SerializerMethodField()
    skill_names = serializers.SerializerMethodField()
    submissions_count = serializers.SerializerMethodField()

    class Meta:
        model = Job
        fields = ["id", "client", "client_name", "freelancer", "freelancer_name",
                  "category", "category_name", "title", "original_description",
                  "description", "budget", "deadline", "experience_level", "status",
                  "skill_names", "ai_suggestions", "revisions_remaining",
                  "escrow_held", "contract_type", "hourly_rate", "submissions_count", "created_at"]

    def get_freelancer_name(self, job):
        return job.freelancer.display_name if job.freelancer else None

    def get_category_name(self, job):
        return job.category.name if job.category else "General"

    def get_skill_names(self, job):
        return [s.name for s in job.skills.all()]

    def get_submissions_count(self, job):
        return job.submissions.count()


class InvitationSerializer(serializers.ModelSerializer):
    job = JobSerializer(read_only=True)
    freelancer_name = serializers.CharField(source="freelancer.display_name", read_only=True)

    class Meta:
        model = Invitation
        fields = ["id", "job", "freelancer", "freelancer_name", "match_score",
                  "match_reasons", "status", "created_at"]


class SubmissionSerializer(serializers.ModelSerializer):
    freelancer_name = serializers.CharField(source="freelancer.display_name", read_only=True)

    class Meta:
        model = Submission
        fields = ["id", "job", "freelancer", "freelancer_name", "message",
                  "link", "file", "created_at"]


class ReviewSerializer(serializers.ModelSerializer):
    reviewer_name = serializers.CharField(source="reviewer.display_name", read_only=True)

    class Meta:
        model = Review
        fields = ["id", "job", "reviewer", "reviewer_name", "target",
                  "rating", "comment", "created_at"]


class MessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source="sender.display_name", read_only=True)
    recipient_name = serializers.CharField(source="recipient.display_name", read_only=True)
    sender_online = serializers.BooleanField(source="sender.online_now", read_only=True)
    sender_last_seen = serializers.DateTimeField(source="sender.last_seen", read_only=True)

    class Meta:
        model = Message
        fields = ["id", "job", "sender", "sender_name", "recipient",
                  "content", "attachment", "reply_to", "is_edited", "recipient_name",
                  "is_deleted", "is_read", "sender_online",
                  "sender_last_seen", "created_at"]


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "title", "body", "link", "is_read", "created_at"]


class TransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transaction
        fields = ["id", "job", "payer", "receiver", "amount", "kind", "created_at"]


class JobInterestSerializer(serializers.ModelSerializer):
    freelancer_name = serializers.CharField(source="freelancer.display_name", read_only=True)
    freelancer_headline = serializers.CharField(source="freelancer.headline", read_only=True)
    job_title = serializers.CharField(source="job.title", read_only=True)

    class Meta:
        model = JobInterest
        fields = ["id", "job", "job_title", "freelancer", "freelancer_name",
                  "freelancer_headline", "message", "status", "created_at"]


class MilestoneSerializer(serializers.ModelSerializer):
    class Meta:
        model = Milestone
        fields = ["id", "job", "title", "amount", "status", "created_at", "released_at"]


class SavedSearchSerializer(serializers.ModelSerializer):
    class Meta:
        model = SavedSearch
        fields = ["id", "query", "category", "created_at"]


class ServicePackageSerializer(serializers.ModelSerializer):
    freelancer_name = serializers.CharField(source="freelancer.display_name", read_only=True)
    freelancer_rating = serializers.FloatField(source="freelancer.average_rating", read_only=True)
    freelancer_level = serializers.CharField(source="freelancer.level", read_only=True)
    category_name = serializers.SerializerMethodField()

    class Meta:
        model = ServicePackage
        fields = ["id", "freelancer", "freelancer_name", "freelancer_rating",
                  "freelancer_level", "category", "category_name", "title",
                  "description", "tiers", "is_active", "orders_count", "created_at"]

    def get_category_name(self, obj):
        return obj.category.name if obj.category else "General"


class TimeEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = TimeEntry
        fields = ["id", "job", "freelancer", "minutes", "note", "created_at"]


class ConsultationSerializer(serializers.ModelSerializer):
    freelancer_name = serializers.CharField(source="freelancer.display_name", read_only=True)
    client_name = serializers.CharField(source="client.display_name", read_only=True)

    class Meta:
        model = Consultation
        fields = ["id", "freelancer", "freelancer_name", "client", "client_name",
                  "minutes", "price", "slot", "meeting_link", "status", "created_at"]


class PaymentIntentSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentIntent
        fields = ["id", "amount", "method", "tran_id", "status", "created_at"]


class InterviewSerializer(serializers.ModelSerializer):
    freelancer_name = serializers.CharField(source="freelancer.display_name", read_only=True)
    client_name = serializers.CharField(source="client.display_name", read_only=True)

    class Meta:
        model = Interview
        fields = ["id", "job", "client", "client_name", "freelancer",
                  "freelancer_name", "slot", "meeting_link", "status", "created_at"]


class DisputeSerializer(serializers.ModelSerializer):
    raised_by_name = serializers.CharField(source="raised_by.display_name", read_only=True)

    class Meta:
        model = Dispute
        fields = ["id", "job", "raised_by", "raised_by_name", "reason", "status", "created_at"]
