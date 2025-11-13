from django.contrib import admin
from .models import Hackathon, Registration, Submission, Team, Judge, Score, Notification


@admin.register(Hackathon)
class HackathonAdmin(admin.ModelAdmin):
    list_display = ('title', 'start_date', 'end_date', 'location', 'prize', 'participant_count')
    search_fields = ('title', 'location')
    list_filter = ('start_date', 'end_date')

    def participant_count(self, obj):
        return obj.registration_set.count()
    participant_count.short_description = 'Participants'


@admin.register(Registration)
class RegistrationAdmin(admin.ModelAdmin):
    list_display = ('user', 'hackathon', 'registered_at')
    search_fields = ('user__username', 'hackathon__title')
    list_filter = ('hackathon',)


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ('user_name', 'hackathon_title', 'submitted_at')
    search_fields = ('registration__user__username', 'registration__hackathon__title')
    list_filter = ('registration__hackathon',)

    def user_name(self, obj):
        return obj.registration.user.username  # User who submitted
    user_name.short_description = 'User'

    def hackathon_title(self, obj):
        return obj.registration.hackathon.title  # Related hackathon name
    hackathon_title.short_description = 'Hackathon'


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ('name', 'hackathon', 'member_count', 'created_at')
    search_fields = ('name', 'hackathon__title')
    list_filter = ('hackathon', 'created_at')

    def member_count(self, obj):
        return obj.members.count()
    member_count.short_description = 'Members'


@admin.register(Judge)
class JudgeAdmin(admin.ModelAdmin):
    list_display = ('user', 'expertise', 'hackathon_count')
    search_fields = ('user__username', 'expertise')
    list_filter = ('hackathons',)

    def hackathon_count(self, obj):
        return obj.hackathons.count()
    hackathon_count.short_description = 'Assigned Hackathons'


@admin.register(Score)
class ScoreAdmin(admin.ModelAdmin):
    list_display = ('submission', 'judge', 'total_score', 'scored_at')
    search_fields = ('submission__registration__user__username', 'judge__user__username')
    list_filter = ('scored_at',)

    def total_score(self, obj):
        return obj.total_score
    total_score.short_description = 'Total Score'


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'title', 'notification_type', 'is_read', 'created_at')
    search_fields = ('user__username', 'title')
    list_filter = ('notification_type', 'is_read', 'created_at')
