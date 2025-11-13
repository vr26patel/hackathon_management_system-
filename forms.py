from django import forms
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone
from datetime import timedelta, date
from django.db import models
from .models import Hackathon, Submission, Team, Judge, Score, Notification, TeamInvitation


# ----------------------------- HACKATHON FORM -----------------------------
class HackathonForm(forms.ModelForm):
    class Meta:
        model = Hackathon
        fields = [
            'title', 'description', 'banner_image', 'start_date', 'end_date',
            'registration_deadline', 'location', 'prize', 'problem_statements',
            'max_team_size', 'min_team_size'
        ]
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
            'registration_deadline': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 4}),
            'problem_statements': forms.Textarea(attrs={'rows': 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({'class': 'form-control'})

        today_str = date.today().isoformat()
        if 'start_date' in self.fields:
            self.fields['start_date'].widget.attrs.update({'min': today_str})
        if 'end_date' in self.fields:
            self.fields['end_date'].widget.attrs.update({'min': today_str})
        if 'registration_deadline' in self.fields:
            self.fields['registration_deadline'].widget.attrs.update({'min': today_str})
        
        # Add help text
        if 'banner_image' in self.fields:
            self.fields['banner_image'].widget.attrs.update({'accept': 'image/*'})


# ----------------------------- SUBMISSION FORM -----------------------------
class SubmissionForm(forms.ModelForm):
    class Meta:
        model = Submission
        fields = ['github_link', 'video_link', 'documentation']


# ----------------------------- TEAM FORM -----------------------------
class TeamForm(forms.ModelForm):
    class Meta:
        model = Team
        fields = ["name", "hackathon", "members"]
        widgets = {
            "name": forms.TextInput(attrs={'class': 'form-control'}),
            "hackathon": forms.Select(attrs={'class': 'form-control'}),
            "members": forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk:  # Creating new team
            self.fields['hackathon'].required = True
        else:  # Editing team
            self.fields['hackathon'].required = False
            self.fields['hackathon'].widget.attrs['readonly'] = True
            self.fields['hackathon'].widget.attrs['class'] = 'form-control bg-light'


# ----------------------------- SIMPLE TEAM FORM -----------------------------
class SimpleTeamForm(forms.ModelForm):
    class Meta:
        model = Team
        fields = ["name"]
        widgets = {
            "name": forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter team name'}),
        }


# ----------------------------- TEAM INVITATION FORM -----------------------------
class TeamInvitationForm(forms.ModelForm):
    invitee_email = forms.EmailField(
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter invitee email'
        })
    )
    message = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Optional message'
        }),
        required=False
    )

    class Meta:
        model = TeamInvitation
        fields = ['invitee_email', 'message']

    def __init__(self, *args, **kwargs):
        self.team = kwargs.pop('team', None)
        self.inviter = kwargs.pop('inviter', None)
        super().__init__(*args, **kwargs)

    def clean_invitee_email(self):
        email = self.cleaned_data['invitee_email']
        if TeamInvitation.objects.filter(team=self.team, invitee_email=email, status='pending').exists():
            raise ValidationError("Invitation already sent to this email.")
        try:
            user = User.objects.get(email=email)
            if user in self.team.members.all():
                raise ValidationError("User already in the team.")
        except User.DoesNotExist:
            pass
        return email

    def clean(self):
        cleaned_data = super().clean()
        if not self.instance.expires_at:
            self.instance.expires_at = timezone.now() + timedelta(days=7)
        if self.team:
            self.instance.team = self.team
        if self.inviter:
            self.instance.inviter = self.inviter
        return cleaned_data

    def save(self, commit=True):
        invitation = super().save(commit=False)
        invitation.team = self.team
        invitation.inviter = self.inviter
        invitation.expires_at = timezone.now() + timedelta(days=7)
        try:
            invitation.invitee = User.objects.get(email=invitation.invitee_email)
        except User.DoesNotExist:
            invitation.invitee = None
        if commit:
            invitation.save()
        return invitation


# ----------------------------- TEAM MEMBER SEARCH FORM -----------------------------
class TeamMemberSearchForm(forms.Form):
    search_query = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Search by name or email'
        }),
        required=False
    )

    def __init__(self, *args, **kwargs):
        self.hackathon = kwargs.pop('hackathon', None)
        super().__init__(*args, **kwargs)

    def get_search_results(self):
        query = self.cleaned_data.get('search_query', '').strip()
        if not query:
            return User.objects.none()

        registered_users = User.objects.filter(registration__hackathon=self.hackathon).distinct()
        team_members = User.objects.filter(teams__hackathon=self.hackathon).distinct()
        available_users = registered_users.exclude(id__in=team_members.values_list('id', flat=True))

        return available_users.filter(
            models.Q(username__icontains=query) |
            models.Q(first_name__icontains=query) |
            models.Q(last_name__icontains=query) |
            models.Q(email__icontains=query)
        )


# ----------------------------- TRANSFER LEADERSHIP FORM -----------------------------
class TransferLeadershipForm(forms.Form):
    new_leader = forms.ModelChoiceField(
        queryset=User.objects.none(),
        widget=forms.Select(attrs={'class': 'form-control'}),
        empty_label="Select new leader"
    )

    def __init__(self, *args, **kwargs):
        self.team = kwargs.pop('team', None)
        super().__init__(*args, **kwargs)
        if self.team:
            self.fields['new_leader'].queryset = self.team.members.exclude(id=self.team.leader.id)


# ----------------------------- SCORE FORM -----------------------------
class ScoreForm(forms.ModelForm):
    class Meta:
        model = Score
        fields = ['innovation', 'impact', 'presentation', 'technical_quality', 'feedback']
        widgets = {
            'innovation': forms.Select(attrs={'class': 'form-control'}),
            'impact': forms.Select(attrs={'class': 'form-control'}),
            'presentation': forms.Select(attrs={'class': 'form-control'}),
            'technical_quality': forms.Select(attrs={'class': 'form-control'}),
            'feedback': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
        }


# ----------------------------- JUDGE FORM -----------------------------
class JudgeForm(forms.ModelForm):
    class Meta:
        model = Judge
        fields = ['bio', 'expertise', 'hackathons']
        widgets = {
            'bio': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'expertise': forms.TextInput(attrs={'class': 'form-control'}),
            'hackathons': forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input'}),
        }


# ----------------------------- PROFILE FORM -----------------------------
class ProfileForm(forms.ModelForm):
    first_name = forms.CharField(max_length=30, widget=forms.TextInput(attrs={'class': 'form-control'}))
    last_name = forms.CharField(max_length=30, widget=forms.TextInput(attrs={'class': 'form-control'}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={'class': 'form-control'}))
    bio = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Tell us about yourself...'}),
        required=False
    )
    expertise = forms.CharField(
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. AI, Web Dev, Security'}),
        required=False
    )

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            try:
                from accounts.models import Profile as UserProfile
                user_profile = UserProfile.objects.get(user=self.instance)
                self.fields['bio'].initial = user_profile.bio
                self.fields['expertise'].initial = user_profile.expertise
            except Exception:
                pass
            try:
                judge = Judge.objects.get(user=self.instance)
                self.fields['bio'].initial = judge.bio
                self.fields['expertise'].initial = judge.expertise
            except Judge.DoesNotExist:
                pass

    def save(self, commit=True):
        user = super().save(commit=False)
        if commit:
            user.save()
            from accounts.models import Profile
            Profile.objects.update_or_create(
                user=user,
                defaults={
                    'bio': self.cleaned_data.get('bio', ''),
                    'expertise': self.cleaned_data.get('expertise', ''),
                },
            )
            try:
                judge = Judge.objects.get(user=user)
                judge.bio = self.cleaned_data.get('bio', '')
                judge.expertise = self.cleaned_data.get('expertise', '')
                judge.save()
            except Judge.DoesNotExist:
                pass
        return user
