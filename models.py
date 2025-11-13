from django.db import models
from django.conf import settings
from django.contrib.auth.models import User
from django.conf import settings  
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.db.models import Q

class Hackathon(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()
    banner_image = models.ImageField(upload_to='hackathon_banners/', null=True, blank=True)
    start_date = models.DateField()
    end_date = models.DateField()
    registration_deadline = models.DateField(null=True, blank=True, help_text="Deadline for registration")
    location = models.CharField(max_length=200)
    prize = models.CharField(max_length=100, blank=True)
    problem_statements = models.TextField(blank=True, help_text="Problem statements or themes for the hackathon")
    max_team_size = models.IntegerField(default=4, help_text="Maximum number of members per team")
    min_team_size = models.IntegerField(default=1, help_text="Minimum number of members per team")

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-start_date']

    def __str__(self):
        return self.title
    
    def clean(self):
        # Validate team size constraints
        if self.min_team_size > self.max_team_size:
            raise ValidationError("Minimum team size cannot be greater than maximum team size")
        if self.min_team_size < 1:
            raise ValidationError("Minimum team size must be at least 1")
        if self.max_team_size < 1:
            raise ValidationError("Maximum team size must be at least 1")
        # Validate dates are not in the past and end after start
        if self.start_date and self.start_date < timezone.localdate():
            raise ValidationError({
                'start_date': "Start date cannot be in the past",
            })
        if self.end_date and self.end_date < timezone.localdate():
            raise ValidationError({
                'end_date': "End date cannot be in the past",
            })
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({
                'end_date': "End date cannot be before start date",
            })

class Registration(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    hackathon = models.ForeignKey(Hackathon, on_delete=models.CASCADE)
    registered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'hackathon')

    def __str__(self):
        return f"{self.user.username} → {self.hackathon.title}"

class Team(models.Model):
    name = models.CharField(max_length=100)
    hackathon = models.ForeignKey("events.Hackathon", on_delete=models.CASCADE, related_name="teams")
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="teams")
    created_at = models.DateTimeField(auto_now_add=True)
    is_full = models.BooleanField(default=False)
    leader = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="led_teams", null=True, blank=True)
    
    def __str__(self):
        return self.name
    
    def clean(self):
        # Only check member count if the team has been saved (has an ID)
        if self.pk and self.members.count() > self.hackathon.max_team_size:
            raise ValidationError(f"Team cannot have more than {self.hackathon.max_team_size} members")
    
    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
        # Update is_full status
        self.is_full = self.members.count() >= self.hackathon.max_team_size
        if self.is_full != self._state.fields_cache.get('is_full', False):
            super().save(update_fields=['is_full'])
    
    @property
    def member_count(self):
        return self.members.count()
    
    @property
    def can_add_member(self):
        # Only check if team has been saved and has a hackathon
        if not self.pk or not hasattr(self, 'hackathon'):
            return True
        return self.member_count < self.hackathon.max_team_size
    
    def add_member(self, user):
        """Add a member to the team with validation"""
        if not self.can_add_member:
            raise ValidationError(f"Team is already at maximum capacity ({self.hackathon.max_team_size} members)")
        
        if user in self.members.all():
            raise ValidationError("User is already a member of this team")
        
        self.members.add(user)
        
        # Set leader if this is the first member
        if not self.leader:
            self.leader = user
            self.save(update_fields=['leader'])
    
    def remove_member(self, user):
        """Remove a member from the team"""
        if user not in self.members.all():
            raise ValidationError("User is not a member of this team")
        
        if self.leader == user and self.members.count() > 1:
            # Transfer leadership to another member
            new_leader = self.members.exclude(id=user.id).first()
            self.leader = new_leader
            self.save(update_fields=['leader'])
        
        self.members.remove(user)
        
        # If no members left, delete the team
        if self.members.count() == 0:
            self.delete()
    
    def transfer_leadership(self, new_leader):
        """Transfer team leadership to another member"""
        if new_leader not in self.members.all():
            raise ValidationError("New leader must be a member of the team")
        
        self.leader = new_leader
        self.save(update_fields=['leader'])

class TeamInvitation(models.Model):
    INVITATION_STATUS = [
        ('pending', 'Pending'),
        ('accepted', 'Accepted'),
        ('declined', 'Declined'),
        ('expired', 'Expired'),
        ('cancelled', 'Cancelled'),
    ]
    
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='invitations')
    inviter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_invitations')
    invitee_email = models.EmailField()
    invitee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='received_invitations', null=True, blank=True)
    status = models.CharField(max_length=10, choices=INVITATION_STATUS, default='pending')
    message = models.TextField(blank=True, help_text="Optional message to the invitee")
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    
    class Meta:
        unique_together = ('team', 'invitee_email')
    
    def __str__(self):
        return f"Invitation to {self.invitee_email} for {self.team.name}"
    
    def clean(self):
        # Only check expiration if expires_at is set
        if self.expires_at and self.expires_at <= timezone.now():
            raise ValidationError("Invitation expiration date must be in the future")
        
        # Only check team-related validations if team is set
        if hasattr(self, 'team') and self.team:
            # Check if user is already in the team
            if self.invitee and self.invitee in self.team.members.all():
                raise ValidationError("User is already a member of this team")
            
            # Check team capacity
            if not self.team.can_add_member:
                raise ValidationError("Team is already at maximum capacity")
    
    def is_expired(self):
        if not self.expires_at:
            return False  # If no expiration date is set, consider it not expired
        return timezone.now() > self.expires_at
    
    def accept(self):
        if self.is_expired():
            self.status = 'expired'
            self.save()
            raise ValidationError("Invitation has expired")
        
        if self.status != 'pending':
            raise ValidationError("Invitation cannot be accepted")
        
        if not self.invitee:
            raise ValidationError("Invitee must be registered to accept invitation")
        
        if not hasattr(self, 'team') or not self.team:
            raise ValidationError("Invalid invitation - team not found")
        
        # Add user to team
        self.team.add_member(self.invitee)
        
        self.status = 'accepted'
        self.save()
        
        # Create notification
        Notification.objects.create(
            user=self.inviter,
            title="Team Invitation Accepted",
            message=f"{self.invitee.get_full_name() or self.invitee.username} has accepted your invitation to join {self.team.name}",
            notification_type='team'
        )
    
    def decline(self):
        if self.status != 'pending':
            raise ValidationError("Invitation cannot be declined")
        
        self.status = 'declined'
        self.save()
        
        # Create notification
        Notification.objects.create(
            user=self.inviter,
            title="Team Invitation Declined",
            message=f"{self.invitee.get_full_name() or self.invitee.username} has declined your invitation to join {self.team.name}",
            notification_type='team'
        )
    
    def cancel(self):
        """Cancel an invitation (only inviter can do this)"""
        if self.status != 'pending':
            raise ValidationError("Only pending invitations can be cancelled")
        
        self.status = 'cancelled'
        self.save()
        
        # Create notification for invitee if they exist
        if self.invitee:
            Notification.objects.create(
                user=self.invitee,
                title="Team Invitation Cancelled",
                message=f"Your invitation to join {self.team.name} has been cancelled by {self.inviter.get_full_name() or self.inviter.username}",
                notification_type='team'
            )

class Submission(models.Model):
    registration = models.ForeignKey(Registration, on_delete=models.CASCADE)
    # Team-based submissions: link to team to prevent cross-team duplication
    team = models.ForeignKey('events.Team', on_delete=models.CASCADE, null=True, blank=True, related_name='submissions')
    github_link = models.URLField()
    video_link = models.URLField(blank=True)
    documentation = models.FileField(upload_to='docs/', blank=True, null=True)
    submitted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Submission by {self.registration.user.username} for {self.registration.hackathon.title}"

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['registration', 'team'], name='unique_submission_per_team')
        ]

class Judge(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    hackathons = models.ManyToManyField(Hackathon, related_name="judges")
    bio = models.TextField(blank=True)
    expertise = models.CharField(max_length=200, blank=True)
    
    def __str__(self):
        return f"Judge: {self.user.username}"

class Score(models.Model):
    submission = models.ForeignKey(Submission, on_delete=models.CASCADE, related_name="scores")
    judge = models.ForeignKey(Judge, on_delete=models.CASCADE)
    innovation = models.IntegerField(choices=[(i, i) for i in range(1, 11)])
    impact = models.IntegerField(choices=[(i, i) for i in range(1, 11)])
    presentation = models.IntegerField(choices=[(i, i) for i in range(1, 11)])
    technical_quality = models.IntegerField(choices=[(i, i) for i in range(1, 11)])
    feedback = models.TextField()
    scored_at = models.DateTimeField(auto_now_add=True)
    
    @property
    def total_score(self):
        return self.innovation + self.impact + self.presentation + self.technical_quality
    
    class Meta:
        unique_together = ('submission', 'judge')
    
    def __str__(self):
        return f"Score by {self.judge.user.username} for {self.submission}"

class Notification(models.Model):
    NOTIFICATION_TYPES = [
        ('submission', 'Submission'),
        ('team', 'Team'),
        ('score', 'Score'),
        ('general', 'General'),
    ]
    
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=200)
    message = models.TextField()
    notification_type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.title} - {self.user.username}"