from django.contrib import admin

from .models import (Category, Invitation, Job, JobInterest, Message, Notification,
                     PortfolioItem, Review, SavedJob, Skill, Submission, Transaction,
                     User, UserSkill)

for model in [User, Skill, UserSkill, Category, Job, Invitation, JobInterest, Submission,
              Review, Transaction, Message, Notification, PortfolioItem, SavedJob]:
    admin.site.register(model)
