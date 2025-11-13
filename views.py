from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.models import User
from django.db.models import Q, Avg, Count, Sum
from django.utils import timezone
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.core.mail import send_mail
from django.conf import settings
from datetime import date
from .models import Hackathon, Registration, Submission, Team, Judge, Score, Notification, TeamInvitation
from accounts.models import Profile
from .forms import HackathonForm, SubmissionForm, TeamForm, ScoreForm
from .team_views import (
    team_detail, invite_team_member, accept_invitation, decline_invitation,
    cancel_invitation, remove_team_member, transfer_leadership,
    leave_team_confirm, search_team_members, add_team_member
)
from .email_utils import (
    send_registration_confirmation,
    send_judge_assignment_notification,
    send_result_announcement,
    send_submission_confirmation,
    send_score_notification
)


# ============================================
# HOME & PUBLIC VIEWS
# ============================================

def home(request):
    """Home page view"""
    if request.user.is_authenticated:
        if request.user.is_superuser:
            return redirect('admin_dashboard')
        elif request.user.is_staff:
            return redirect('judges_home')
        # Participants can see the home page, don't redirect
    
    featured_hackathons = Hackathon.objects.all().order_by('-start_date')[:3]
    return render(request, 'home.html', {'featured_hackathons': featured_hackathons})


# ============================================
# HACKATHON CRUD
# ============================================

@staff_member_required
def event_create(request):
    """Create a new hackathon"""
    if request.method == 'POST':
        form = HackathonForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                hackathon = form.save()
                messages.success(request, f'Hackathon "{hackathon.title}" created successfully!')
                return redirect('admin_dashboard')
            except Exception as e:
                messages.error(request, f'Error creating hackathon: {str(e)}')
    else:
        form = HackathonForm()
    
    return render(request, 'events/event_form.html', {'form': form, 'action': 'Create'})

@login_required
def event_detail(request, pk):
    """View hackathon details"""
    hackathon = get_object_or_404(Hackathon, pk=pk)
    is_registered = False
    user_team = None
    submission = None
    
    if request.user.is_authenticated and not request.user.is_staff:
        is_registered = Registration.objects.filter(user=request.user, hackathon=hackathon).exists()
        user_team = Team.objects.filter(hackathon=hackathon, members=request.user).first()
        if is_registered:
            reg = Registration.objects.get(user=request.user, hackathon=hackathon)
            submission = Submission.objects.filter(registration=reg).first()
    
    # Get registration count
    registration_count = Registration.objects.filter(hackathon=hackathon).count()
    
    # Get teams for this hackathon
    teams = Team.objects.filter(hackathon=hackathon)
    
    context = {
        'hackathon': hackathon,
        'is_registered': is_registered,
        'user_team': user_team,
        'submission': submission,
        'registration_count': registration_count,
        'teams': teams,
    }
    return render(request, 'events/event_detail.html', context)

@staff_member_required
def event_update(request, pk):
    """Update hackathon"""
    hackathon = get_object_or_404(Hackathon, pk=pk)
    
    if request.method == 'POST':
        form = HackathonForm(request.POST, request.FILES, instance=hackathon)
        if form.is_valid():
            try:
                hackathon = form.save()
                messages.success(request, f'Hackathon "{hackathon.title}" updated successfully!')
                return redirect('admin_dashboard')
            except Exception as e:
                messages.error(request, f'Error updating hackathon: {str(e)}')
    else:
        form = HackathonForm(instance=hackathon)
    
    return render(request, 'events/event_form.html', {'form': form, 'action': 'Update', 'hackathon': hackathon})

@staff_member_required
def event_delete(request, pk):
    """Delete hackathon"""
    hackathon = get_object_or_404(Hackathon, pk=pk)
    
    if request.method == 'POST':
        title = hackathon.title
        try:
            hackathon.delete()
            messages.success(request, f'Hackathon "{title}" deleted successfully!')
        except Exception as e:
            messages.error(request, f'Error deleting hackathon: {str(e)}')
        return redirect('admin_dashboard')
    
    return render(request, 'events/event_confirm_delete.html', {'hackathon': hackathon})


# ============================================
# REGISTRATION & SUBMISSIONS
# ============================================

@login_required
def register_for_event(request, pk):
    """Register for a hackathon"""
    event = get_object_or_404(Hackathon, pk=pk)
    
    if request.user.is_staff:
        messages.error(request, 'Staff/judges/admins cannot register as participants.')
        return redirect('event_detail', pk=pk)
    
    reg, created = Registration.objects.get_or_create(user=request.user, hackathon=event)
    
    if created:
        send_registration_confirmation(request.user, event, request)
        messages.success(request, f'Successfully registered for {event.title}! Check your email for confirmation.')
    else:
        messages.info(request, f'You are already registered for {event.title}.')
    
    return redirect('event_detail', pk=pk)

@login_required
def unregister_from_event(request, pk):
    """Unregister from a hackathon"""
    event = get_object_or_404(Hackathon, pk=pk)
    Registration.objects.filter(user=request.user, hackathon=event).delete()
    messages.success(request, f'Successfully unregistered from {event.title}.')
    return redirect('event_detail', pk=pk)

@login_required
def submit_project(request, pk):
    """Submit project for hackathon"""
    event = get_object_or_404(Hackathon, pk=pk)
    reg, _ = Registration.objects.get_or_create(user=request.user, hackathon=event)
    user_team = Team.objects.filter(hackathon=event, members=request.user).first()
    submission, created = Submission.objects.get_or_create(registration=reg, team=user_team)

    if request.method == "POST":
        form = SubmissionForm(request.POST, request.FILES, instance=submission)
        if form.is_valid():
            submission = form.save()
            send_submission_confirmation(submission)
            messages.success(request, 'Project submitted successfully! Confirmation email sent.')
            return redirect("my_submissions")
    else:
        form = SubmissionForm(instance=submission)

    return render(request, "events/submission_form.html", {
        "form": form, 
        "hackathon": event, 
        "team": user_team
    })

@login_required
def view_submission(request, pk):
    """View submission for a hackathon"""
    event = get_object_or_404(Hackathon, pk=pk)
    reg = get_object_or_404(Registration, user=request.user, hackathon=event)
    submission = get_object_or_404(Submission, registration=reg)
    scores = Score.objects.filter(submission=submission)
    
    context = {
        'submission': submission,
        'hackathon': event,
        'scores': scores,
    }
    return render(request, 'events/view_submission.html', context)

@login_required
def view_scores(request, submission_id):
    """View scores for a submission"""
    submission = get_object_or_404(Submission, id=submission_id)
    
    # Check if user has access
    if not request.user.is_staff and submission.registration.user != request.user:
        messages.error(request, 'You do not have permission to view this submission.')
        return redirect('my_submissions')
    
    scores = Score.objects.filter(submission=submission)
    
    context = {
        'submission': submission,
        'scores': scores,
    }
    return render(request, 'events/view_scores.html', context)


# ============================================
# USER DASHBOARDS
# ============================================

@login_required
def my_hackathons(request):
    """View user's registered hackathons"""
    registrations = Registration.objects.filter(user=request.user).select_related('hackathon')
    hackathons = [reg.hackathon for reg in registrations]
    
    # Add status to each hackathon
    now = timezone.now().date()
    for hackathon in hackathons:
        if hackathon.start_date > now:
            hackathon.current_status = 'upcoming'
        elif hackathon.end_date < now:
            hackathon.current_status = 'completed'
        else:
            hackathon.current_status = 'ongoing'
    
    return render(request, 'events/my_hackathons.html', {'hackathons': hackathons})

@login_required
def my_submissions(request):
    """View user's submissions"""
    submissions = Submission.objects.filter(registration__user=request.user).select_related('registration__hackathon', 'team')
    return render(request, 'events/my_submissions.html', {'submissions': submissions})

@login_required
def my_teams(request):
    """View user's teams"""
    teams = Team.objects.filter(members=request.user).select_related('hackathon', 'leader')
    return render(request, 'events/my_teams.html', {'teams': teams})


# ============================================
# TEAM MANAGEMENT
# ============================================

@login_required
def teams(request):
    """List all teams - exclude teams from completed hackathons"""
    now = timezone.now().date()
    # Only show teams from active/upcoming hackathons
    teams_list = Team.objects.filter(
        hackathon__end_date__gte=now
    ).select_related('hackathon', 'leader').prefetch_related('members')
    return render(request, 'events/teams.html', {'teams': teams_list})

@login_required
def team_create(request):
    """Create a new team"""
    if request.method == 'POST':
        form = TeamForm(request.POST)
        if form.is_valid():
            team = form.save(commit=False)
            team.leader = request.user
            team.save()
            team.members.add(request.user)
            messages.success(request, f'Team "{team.name}" created successfully!')
            return redirect('team_detail', team_id=team.id)
    else:
        form = TeamForm()
    
    return render(request, 'events/team_form.html', {'form': form})

@login_required
def team_edit(request, team_id):
    """Edit team"""
    team = get_object_or_404(Team, id=team_id, leader=request.user)
    
    if request.method == 'POST':
        form = TeamForm(request.POST, instance=team)
        if form.is_valid():
            form.save()
            messages.success(request, f'Team "{team.name}" updated successfully!')
            return redirect('team_detail', team_id=team.id)
    else:
        form = TeamForm(instance=team)
    
    return render(request, 'events/team_form.html', {'form': form, 'team': team})

@login_required
def team_delete(request, team_id):
    """Delete team"""
    team = get_object_or_404(Team, id=team_id, leader=request.user)
    
    if request.method == 'POST':
        name = team.name
        team.delete()
        messages.success(request, f'Team "{name}" deleted successfully!')
        return redirect('my_teams')
    
    return render(request, 'events/team_confirm_delete.html', {'team': team})

@login_required
def join_team(request, team_id):
    """Join a team"""
    team = get_object_or_404(Team, id=team_id)
    
    if request.user in team.members.all():
        messages.info(request, 'You are already a member of this team.')
        return redirect('team_detail', team_id=team_id)
    
    if not team.can_add_member:
        messages.error(request, 'Team is already at maximum capacity.')
        return redirect('team_detail', team_id=team_id)
    
    try:
        team.add_member(request.user)
        messages.success(request, f'Successfully joined {team.name}!')
    except Exception as e:
        messages.error(request, str(e))
    
    return redirect('team_detail', team_id=team_id)

@login_required
def create_team_and_register(request, pk):
    """Create team and register for hackathon"""
    hackathon = get_object_or_404(Hackathon, pk=pk)
    
    if request.method == 'POST':
        team_name = request.POST.get('team_name')
        if team_name:
            team = Team.objects.create(name=team_name, hackathon=hackathon, leader=request.user)
            team.members.add(request.user)
            
            # Register for hackathon if not already registered
            Registration.objects.get_or_create(user=request.user, hackathon=hackathon)
            
            messages.success(request, f'Team "{team.name}" created and registered for {hackathon.title}!')
            return redirect('team_detail', team_id=team.id)
    
    return render(request, 'events/create_team_register.html', {'hackathon': hackathon})


# ============================================
# LEADERBOARD
# ============================================

@login_required
def leaderboard_filtered(request):
    """Dynamic leaderboard with filters"""
    hackathon_filter = request.GET.get('hackathon', '')
    search = request.GET.get('search', '')
    sort_by = request.GET.get('sort', 'rank')
    
    if hackathon_filter:
        hackathon = get_object_or_404(Hackathon, id=hackathon_filter)
        submissions = Submission.objects.filter(registration__hackathon=hackathon)
    else:
        submissions = Submission.objects.all()
        hackathon = None
    
    leaderboard = []
    for submission in submissions:
        scores = Score.objects.filter(submission=submission)
        
        if scores.exists():
            # Calculate total_score manually since it's a property
            total_scores = []
            for score in scores:
                total_scores.append(score.total_score)
            
            avg_score = sum(total_scores) / len(total_scores) if total_scores else 0
            total_score = sum(total_scores)
            num_judges = scores.count()
            
            team_name = submission.team.name if submission.team else submission.registration.user.username
            
            if search and search.lower() not in team_name.lower():
                continue
            
            leaderboard.append({
                'submission': submission,
                'team_name': team_name,
                'team': submission.team,
                'avg_score': round(avg_score, 2),
                'total_score': total_score,
                'num_judges': num_judges,
            })
    
    if sort_by == 'rank':
        leaderboard.sort(key=lambda x: x['avg_score'], reverse=True)
    elif sort_by == '-rank':
        leaderboard.sort(key=lambda x: x['avg_score'])
    elif sort_by == 'name':
        leaderboard.sort(key=lambda x: x['team_name'])
    
    for idx, item in enumerate(leaderboard, 1):
        item['rank'] = idx
    
    context = {
        'leaderboard': leaderboard,
        'hackathon': hackathon,
        'hackathons': Hackathon.objects.all(),
        'hackathon_filter': hackathon_filter,
        'search': search,
        'sort_by': sort_by,
    }
    
    return render(request, 'events/leaderboard.html', context)


# ============================================
# ADMIN DASHBOARD
# ============================================

@staff_member_required
def admin_dashboard(request):
    """Admin dashboard with filters"""
    status_filter = request.GET.get('status', '')
    category_filter = request.GET.get('category', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    sort_by = request.GET.get('sort', '-start_date')
    
    # Get all hackathons (not filtered by default)
    hackathons = Hackathon.objects.all()
    
    now = timezone.now().date()
    if status_filter == 'upcoming':
        hackathons = hackathons.filter(start_date__gt=now)
    elif status_filter == 'ongoing':
        hackathons = hackathons.filter(start_date__lte=now, end_date__gte=now)
    elif status_filter == 'completed':
        hackathons = hackathons.filter(end_date__lt=now)
    
    if category_filter:
        hackathons = hackathons.filter(location__icontains=category_filter)
    
    if date_from:
        hackathons = hackathons.filter(start_date__gte=date_from)
    if date_to:
        hackathons = hackathons.filter(end_date__lte=date_to)
    
    if sort_by == 'registrations':
        hackathons = hackathons.annotate(reg_count=Count('registration')).order_by('-reg_count')
    elif sort_by == '-registrations':
        hackathons = hackathons.annotate(reg_count=Count('registration')).order_by('reg_count')
    else:
        hackathons = hackathons.order_by(sort_by)
    
    # Get total statistics (all hackathons, not filtered)
    total_hackathons = Hackathon.objects.count()
    total_participants = Profile.objects.filter(role='participant').count()
    total_judges = Profile.objects.filter(role='judge').count()
    total_teams = Team.objects.count()
    total_submissions = Submission.objects.count()
    
    # Add status and registration count to each hackathon
    for hackathon in hackathons:
        if hackathon.start_date > now:
            hackathon.current_status = 'upcoming'
        elif hackathon.end_date < now:
            hackathon.current_status = 'completed'
        else:
            hackathon.current_status = 'ongoing'
        # Add registration count
        hackathon.reg_count = hackathon.registration_set.count()
    
    context = {
        'hackathons': hackathons,
        'total_hackathons': total_hackathons,
        'total_participants': total_participants,
        'total_judges': total_judges,
        'total_teams': total_teams,
        'total_submissions': total_submissions,
        'status_filter': status_filter,
        'category_filter': category_filter,
        'date_from': date_from,
        'date_to': date_to,
        'sort_by': sort_by,
    }
    
    return render(request, 'admin/dashboard.html', context)

@staff_member_required
def admin_users_filtered(request):
    """Admin users management with filters"""
    role_filter = request.GET.get('role', '')
    status_filter = request.GET.get('status', '')
    search = request.GET.get('search', '')
    
    users = Profile.objects.select_related('user').all()
    
    if role_filter:
        users = users.filter(role=role_filter)
    
    if status_filter == 'active':
        users = users.filter(user__is_active=True)
    elif status_filter == 'inactive':
        users = users.filter(user__is_active=False)
    elif status_filter == 'verified':
        users = users.filter(email_verified=True)
    elif status_filter == 'unverified':
        users = users.filter(email_verified=False)
    
    if search:
        users = users.filter(
            Q(user__username__icontains=search) |
            Q(user__first_name__icontains=search) |
            Q(user__last_name__icontains=search) |
            Q(user__email__icontains=search) |
            Q(expertise__icontains=search)
        )
    
    context = {
        'users': users,
        'role_filter': role_filter,
        'status_filter': status_filter,
        'search': search,
        'total_admins': Profile.objects.filter(role='admin').count(),
        'total_judges': Profile.objects.filter(role='judge').count(),
        'total_participants': Profile.objects.filter(role='participant').count(),
    }
    
    return render(request, 'admin/users.html', context)

@staff_member_required
def admin_edit_user(request, user_id):
    """Edit user"""
    user = get_object_or_404(User, id=user_id)
    profile = user.profile
    
    if request.method == 'POST':
        user.first_name = request.POST.get('first_name', user.first_name)
        user.last_name = request.POST.get('last_name', user.last_name)
        user.email = request.POST.get('email', user.email)
        user.is_active = request.POST.get('is_active') == 'on'
        user.save()
        
        profile.role = request.POST.get('role', profile.role)
        profile.bio = request.POST.get('bio', profile.bio)
        profile.expertise = request.POST.get('expertise', profile.expertise)
        profile.save()
        
        messages.success(request, f'User {user.username} updated successfully!')
        return redirect('admin_users')
    
    return render(request, 'admin/edit_user.html', {'user': user, 'profile': profile})

@staff_member_required
def admin_delete_user(request, user_id):
    """Delete user"""
    user = get_object_or_404(User, id=user_id)
    
    if request.method == 'POST':
        username = user.username
        user.delete()
        messages.success(request, f'User {username} deleted successfully!')
        return redirect('admin_users')
    
    return render(request, 'admin/delete_user_confirm.html', {'user': user})

@staff_member_required
def admin_view_teams(request):
    """Admin view teams with filters"""
    hackathon_filter = request.GET.get('hackathon', '')
    search = request.GET.get('search', '')
    sort_by = request.GET.get('sort', 'name')
    show_completed = request.GET.get('show_completed', 'false') == 'true'
    
    teams = Team.objects.select_related('hackathon', 'leader').prefetch_related('members')
    
    # By default, exclude teams from completed hackathons
    if not show_completed:
        now = timezone.now().date()
        teams = teams.filter(hackathon__end_date__gte=now)
    
    if hackathon_filter:
        teams = teams.filter(hackathon_id=hackathon_filter)
    
    if search:
        teams = teams.filter(
            Q(name__icontains=search) |
            Q(leader__username__icontains=search) |
            Q(members__username__icontains=search)
        ).distinct()
    
    teams_with_scores = []
    for team in teams:
        # Calculate average score manually
        scores = Score.objects.filter(submission__team=team)
        if scores.exists():
            total_scores = [s.innovation + s.impact + s.presentation + s.technical_quality for s in scores]
            avg_score = sum(total_scores) / len(total_scores) if total_scores else 0
        else:
            avg_score = 0
        team.avg_score = avg_score
        teams_with_scores.append(team)
    
    if sort_by == 'score':
        teams_with_scores.sort(key=lambda x: x.avg_score, reverse=True)
    elif sort_by == '-score':
        teams_with_scores.sort(key=lambda x: x.avg_score)
    elif sort_by == 'name':
        teams_with_scores.sort(key=lambda x: x.name)
    
    context = {
        'teams': teams_with_scores,
        'hackathons': Hackathon.objects.all(),
        'hackathon_filter': hackathon_filter,
        'search': search,
        'sort_by': sort_by,
        'show_completed': show_completed,
    }
    
    return render(request, 'admin/teams.html', context)

@staff_member_required
def enhanced_analytics(request):
    """Enhanced analytics dashboard"""
    total_users = User.objects.count()
    total_hackathons = Hackathon.objects.count()
    total_teams = Team.objects.count()
    total_submissions = Submission.objects.count()
    total_registrations = Registration.objects.count()
    
    # Hackathon statistics
    hackathons = Hackathon.objects.all()
    now = timezone.now().date()
    upcoming = hackathons.filter(start_date__gt=now).count()
    ongoing = hackathons.filter(start_date__lte=now, end_date__gte=now).count()
    completed = hackathons.filter(end_date__lt=now).count()
    
    # Top teams by score
    top_teams = []
    for team in Team.objects.all():
        scores = Score.objects.filter(submission__team=team)
        if scores.exists():
            # Calculate average score manually
            total_scores = [s.innovation + s.impact + s.presentation + s.technical_quality for s in scores]
            avg_score = sum(total_scores) / len(total_scores) if total_scores else 0
            if avg_score > 0:
                top_teams.append({'team': team, 'score': avg_score})
    top_teams.sort(key=lambda x: x['score'], reverse=True)
    top_teams = top_teams[:10]
    
    # Recent activity
    recent_hackathons = hackathons.order_by('-created_at')[:5]
    recent_registrations = Registration.objects.select_related('user', 'hackathon').order_by('-registered_at')[:10]
    
    # Participation trends
    registrations_by_month = {}
    for reg in Registration.objects.all():
        month_key = reg.registered_at.strftime('%Y-%m')
        registrations_by_month[month_key] = registrations_by_month.get(month_key, 0) + 1
    
    context = {
        'total_users': total_users,
        'total_hackathons': total_hackathons,
        'total_teams': total_teams,
        'total_submissions': total_submissions,
        'total_registrations': total_registrations,
        'upcoming': upcoming,
        'ongoing': ongoing,
        'completed': completed,
        'top_teams': top_teams,
        'recent_hackathons': recent_hackathons,
        'recent_registrations': recent_registrations,
        'registrations_by_month': registrations_by_month,
    }
    
    return render(request, 'admin/enhanced_analytics.html', context)

@staff_member_required
def manage_judges(request):
    """Manage judges"""
    judges = Judge.objects.all().select_related('user')
    return render(request, 'admin/manage_judges.html', {'judges': judges})

@staff_member_required
def assign_judge_to_hackathon(request, hackathon_id):
    """Assign judge to hackathon"""
    hackathon = get_object_or_404(Hackathon, id=hackathon_id)
    
    if request.method == 'POST':
        judge_id = request.POST.get('judge_id')
        if judge_id:
            judge = get_object_or_404(Judge, id=judge_id)
            judge.hackathons.add(hackathon)
            send_judge_assignment_notification(judge.user, hackathon)
            messages.success(request, f'Judge {judge.user.username} assigned successfully!')
            return redirect('assign_judge', hackathon_id=hackathon_id)
    
    available_judges = Judge.objects.exclude(hackathons=hackathon)
    assigned_judges = Judge.objects.filter(hackathons=hackathon)
    
    return render(request, 'admin/assign_judge.html', {
        'hackathon': hackathon,
        'available_judges': available_judges,
        'assigned_judges': assigned_judges
    })

@staff_member_required
def announce_results(request, hackathon_id):
    """Announce results"""
    hackathon = get_object_or_404(Hackathon, id=hackathon_id)
    submissions = Submission.objects.filter(registration__hackathon=hackathon)
    
    leaderboard = []
    for submission in submissions:
        scores = Score.objects.filter(submission=submission)
        if scores.exists():
            # Calculate total_score manually since it's a property
            total_scores = []
            for score in scores:
                total_scores.append(score.total_score)
            avg_score = sum(total_scores) / len(total_scores) if total_scores else 0
            leaderboard.append({
                'submission': submission,
                'score': avg_score
            })
    
    leaderboard.sort(key=lambda x: x['score'], reverse=True)
    
    for idx, item in enumerate(leaderboard, 1):
        send_result_announcement(item['submission'], idx, item['score'])
    
    messages.success(request, f'Results announced! Emails sent to all {len(leaderboard)} participants.')
    return redirect('admin_dashboard')


# ============================================
# JUDGE DASHBOARD
# ============================================

@staff_member_required
def judges_home(request):
    """Judge home page"""
    judge = Judge.objects.filter(user=request.user).first()
    
    if not judge:
        messages.error(request, 'Judge profile not found.')
        return redirect('home')
    
    assigned_hackathons = judge.hackathons.all()
    total_submissions = Submission.objects.filter(registration__hackathon__in=assigned_hackathons).count()
    scored_submissions = Score.objects.filter(judge=judge).count()
    
    context = {
        'judge': judge,
        'assigned_hackathons': assigned_hackathons,
        'total_submissions': total_submissions,
        'scored_submissions': scored_submissions,
    }
    
    return render(request, 'judges/home.html', context)

@staff_member_required
def judge_dashboard_filtered(request):
    """Judge dashboard with filters"""
    judge = Judge.objects.filter(user=request.user).first()
    
    if not judge:
        messages.error(request, 'Judge profile not found.')
        return redirect('home')
    
    name_filter = request.GET.get('name', '')
    date_filter = request.GET.get('date', '')
    sort_by = request.GET.get('sort', '-start_date')
    
    hackathons = judge.hackathons.all()
    
    if name_filter:
        hackathons = hackathons.filter(title__icontains=name_filter)
    
    if date_filter:
        hackathons = hackathons.filter(start_date__date=date_filter)
    
    hackathons = hackathons.order_by(sort_by)
    
    context = {
        'judge': judge,
        'hackathons': hackathons,
        'name_filter': name_filter,
        'date_filter': date_filter,
        'sort_by': sort_by,
    }
    
    return render(request, 'judges/hackathons.html', context)

@staff_member_required
def judge_view_teams_filtered(request, hackathon_id):
    """Judge view teams/submissions with filters"""
    hackathon = get_object_or_404(Hackathon, id=hackathon_id)
    judge = Judge.objects.filter(user=request.user).first()
    
    if not judge or hackathon not in judge.hackathons.all():
        messages.error(request, 'Access denied.')
        return redirect('judges_home')
    
    status_filter = request.GET.get('status', '')
    search = request.GET.get('search', '')
    sort_by = request.GET.get('sort', 'name')
    
    submissions = Submission.objects.filter(
        registration__hackathon=hackathon
    ).select_related('registration__user', 'team')
    
    if search:
        submissions = submissions.filter(
            Q(team__name__icontains=search) |
            Q(registration__user__username__icontains=search)
        )
    
    submissions_with_status = []
    for submission in submissions:
        score = Score.objects.filter(submission=submission, judge=judge).first()
        submission.score = score
        submission.is_scored = score is not None
        
        if status_filter == 'scored' and submission.is_scored:
            submissions_with_status.append(submission)
        elif status_filter == 'pending' and not submission.is_scored:
            submissions_with_status.append(submission)
        elif not status_filter:
            submissions_with_status.append(submission)
    
    if sort_by == 'score':
        submissions_with_status.sort(
            key=lambda x: x.score.total_score if x.score else 0,
            reverse=True
        )
    elif sort_by == '-score':
        submissions_with_status.sort(
            key=lambda x: x.score.total_score if x.score else 0
        )
    elif sort_by == 'name':
        submissions_with_status.sort(
            key=lambda x: x.team.name if x.team else x.registration.user.username
        )
    
    context = {
        'hackathon': hackathon,
        'submissions': submissions_with_status,
        'judge': judge,
        'status_filter': status_filter,
        'search': search,
        'sort_by': sort_by,
    }
    
    return render(request, 'judges/submissions.html', context)

@staff_member_required
def score_submission(request, submission_id):
    """Score a submission"""
    submission = get_object_or_404(Submission, id=submission_id)
    judge = Judge.objects.filter(user=request.user).first()
    hackathon = submission.registration.hackathon
    
    if not judge or not judge.hackathons.filter(id=hackathon.id).exists():
        messages.error(request, 'You are not assigned to this hackathon.')
        return redirect('judges_home')
    
    existing_score = Score.objects.filter(submission=submission, judge=judge).first()
    
    if request.method == 'POST':
        form = ScoreForm(request.POST, instance=existing_score)
        if form.is_valid():
            score = form.save(commit=False)
            score.submission = submission
            score.judge = judge
            score.save()
            
            send_score_notification(submission, score, judge)
            
            Notification.objects.create(
                user=submission.registration.user,
                title="Your project has been scored!",
                message=f"Judge {judge.user.username} has scored your project for {hackathon.title}",
                notification_type='score'
            )
            
            messages.success(request, 'Score submitted successfully!')
            return redirect('judge_submissions', hackathon_id=hackathon.id)
    else:
        form = ScoreForm(instance=existing_score)
    
    user_team = Team.objects.filter(
        hackathon=submission.registration.hackathon,
        members=submission.registration.user
    ).first()
    
    return render(request, 'judges/score_submission.html', {
        'form': form,
        'submission': submission,
        'team': user_team,
        'existing_score': existing_score
    })

@staff_member_required
def judge_leaderboard(request, hackathon_id):
    """Judge view leaderboard"""
    hackathon = get_object_or_404(Hackathon, id=hackathon_id)
    judge = Judge.objects.filter(user=request.user).first()
    
    if not judge or hackathon not in judge.hackathons.all():
        messages.error(request, 'Access denied.')
        return redirect('judges_home')
    
    submissions = Submission.objects.filter(registration__hackathon=hackathon)
    
    leaderboard = []
    for submission in submissions:
        scores = Score.objects.filter(submission=submission)
        if scores.exists():
            # Calculate total_score manually since it's a property
            total_scores = []
            for score in scores:
                total_scores.append(score.total_score)
            
            avg_score = sum(total_scores) / len(total_scores) if total_scores else 0
            total_score = sum(total_scores)
            num_judges = scores.count()
            team_name = submission.team.name if submission.team else submission.registration.user.username
            
            leaderboard.append({
                'submission': submission,
                'team_name': team_name,
                'avg_score': round(avg_score, 2),
                'total_score': round(total_score, 2),
                'num_judges': num_judges,
            })
    
    leaderboard.sort(key=lambda x: x['avg_score'], reverse=True)
    for idx, item in enumerate(leaderboard, 1):
        item['rank'] = idx
    
    context = {
        'hackathon': hackathon,
        'leaderboard': leaderboard,
    }
    
    return render(request, 'judges/leaderboard.html', context)

@staff_member_required
def judges_all_submissions(request):
    """View all submissions for judge"""
    judge = Judge.objects.filter(user=request.user).first()
    
    if not judge:
        messages.error(request, 'Judge profile not found.')
        return redirect('home')
    
    submissions = Submission.objects.filter(
        registration__hackathon__in=judge.hackathons.all()
    ).select_related('registration__hackathon', 'registration__user', 'team')
    
    return render(request, 'judges/all_submissions.html', {'submissions': submissions})

@staff_member_required
def judge_profile(request):
    """Judge profile"""
    judge = Judge.objects.filter(user=request.user).first()
    
    if not judge:
        messages.error(request, 'Judge profile not found.')
        return redirect('home')
    
    return render(request, 'judges/profile.html', {'judge': judge})


# ============================================
# PARTICIPANT DASHBOARD
# ============================================

@login_required
def participant_dashboard_filtered(request):
    """Participant dashboard with filters"""
    status_filter = request.GET.get('status', '')
    search = request.GET.get('search', '')
    
    now = timezone.now().date()
    hackathons = Hackathon.objects.all()
    
    if status_filter == 'upcoming':
        hackathons = hackathons.filter(start_date__gt=now)
    elif status_filter == 'ongoing':
        hackathons = hackathons.filter(start_date__lte=now, end_date__gte=now)
    elif status_filter == 'completed':
        hackathons = hackathons.filter(end_date__lt=now)
    
    if search:
        hackathons = hackathons.filter(
            Q(title__icontains=search) |
            Q(description__icontains=search) |
            Q(location__icontains=search)
        )
    
    registered_ids = Registration.objects.filter(
        user=request.user
    ).values_list('hackathon_id', flat=True)
    
    for hackathon in hackathons:
        hackathon.is_registered = hackathon.id in registered_ids
        
        if hackathon.start_date > now:
            hackathon.current_status = 'upcoming'
        elif hackathon.end_date < now:
            hackathon.current_status = 'completed'
        else:
            hackathon.current_status = 'ongoing'
    
    context = {
        'hackathons': hackathons,
        'status_filter': status_filter,
        'search': search,
    }
    
    return render(request, 'events/event_list.html', context)


# ============================================
# STATIC PAGES
# ============================================

def about_page(request):
    """About page"""
    return render(request, 'about.html')

def contact_page(request):
    """Contact page"""
    if request.method == 'POST':
        name = request.POST.get('name')
        email = request.POST.get('email')
        subject = request.POST.get('subject')
        message = request.POST.get('message')
        
        # Send email (you can implement email sending here)
        messages.success(request, 'Thank you for contacting us! We will get back to you soon.')
        return redirect('contact')
    
    return render(request, 'contact.html')

def faq_page(request):
    """FAQ page"""
    return render(request, 'faq.html')


# ============================================
# ADDITIONAL ADMIN FEATURES
# ============================================

@staff_member_required
def clone_hackathon(request, pk):
    """Clone/Duplicate a hackathon"""
    original = get_object_or_404(Hackathon, pk=pk)
    
    if request.method == 'POST':
        try:
            # Create a copy
            new_hackathon = Hackathon.objects.create(
                title=f"{original.title} (Copy)",
                description=original.description,
                start_date=original.start_date,
                end_date=original.end_date,
                registration_deadline=original.registration_deadline,
                location=original.location,
                prize=original.prize,
                problem_statements=original.problem_statements,
                max_team_size=original.max_team_size,
                min_team_size=original.min_team_size,
            )
            
            # Copy banner image if exists
            if original.banner_image:
                new_hackathon.banner_image = original.banner_image
                new_hackathon.save()
            
            messages.success(request, f'Hackathon "{original.title}" cloned successfully!')
            return redirect('event_update', pk=new_hackathon.pk)
        except Exception as e:
            messages.error(request, f'Error cloning hackathon: {str(e)}')
            return redirect('admin_dashboard')
    
    return render(request, 'admin/clone_hackathon_confirm.html', {'hackathon': original})

@staff_member_required
def bulk_delete_hackathons(request):
    """Bulk delete hackathons"""
    if request.method == 'POST':
        hackathon_ids = request.POST.getlist('hackathon_ids')
        deleted_count = 0
        
        for hackathon_id in hackathon_ids:
            try:
                hackathon = Hackathon.objects.get(id=hackathon_id)
                hackathon.delete()
                deleted_count += 1
            except Exception:
                pass
        
        messages.success(request, f'{deleted_count} hackathon(s) deleted successfully!')
        return redirect('admin_dashboard')
    
    return redirect('admin_dashboard')

@staff_member_required
def export_data(request, data_type):
    """Export data as CSV"""
    import csv
    
    response = HttpResponse(content_type='text/csv')
    
    if data_type == 'hackathons':
        response['Content-Disposition'] = 'attachment; filename="hackathons.csv"'
        writer = csv.writer(response)
        writer.writerow(['Title', 'Start Date', 'End Date', 'Location', 'Registrations', 'Status'])
        
        for hackathon in Hackathon.objects.all():
            now = timezone.now().date()
            if hackathon.start_date > now:
                status = 'Upcoming'
            elif hackathon.end_date < now:
                status = 'Completed'
            else:
                status = 'Ongoing'
            
            writer.writerow([
                hackathon.title,
                hackathon.start_date,
                hackathon.end_date,
                hackathon.location,
                hackathon.registration_set.count(),
                status
            ])
    
    elif data_type == 'users':
        response['Content-Disposition'] = 'attachment; filename="users.csv"'
        writer = csv.writer(response)
        writer.writerow(['Username', 'Email', 'First Name', 'Last Name', 'Role', 'Verified', 'Active'])
        
        for profile in Profile.objects.select_related('user').all():
            writer.writerow([
                profile.user.username,
                profile.user.email,
                profile.user.first_name,
                profile.user.last_name,
                profile.role,
                profile.email_verified,
                profile.user.is_active
            ])
    
    elif data_type == 'teams':
        response['Content-Disposition'] = 'attachment; filename="teams.csv"'
        writer = csv.writer(response)
        writer.writerow(['Team Name', 'Hackathon', 'Leader', 'Members', 'Score'])
        
        for team in Team.objects.select_related('hackathon', 'leader').all():
            scores = Score.objects.filter(submission__team=team)
            if scores.exists():
                total_scores = [s.innovation + s.impact + s.presentation + s.technical_quality for s in scores]
                avg_score = sum(total_scores) / len(total_scores) if total_scores else 0
            else:
                avg_score = 0
            
            writer.writerow([
                team.name,
                team.hackathon.title,
                team.leader.username if team.leader else 'N/A',
                team.member_count,
                round(avg_score, 2)
            ])
    
    return response

@staff_member_required
def manage_submissions(request):
    """Admin view all submissions"""
    hackathon_filter = request.GET.get('hackathon', '')
    search = request.GET.get('search', '')
    
    submissions = Submission.objects.select_related('registration__hackathon', 'registration__user', 'team').all()
    
    if hackathon_filter:
        submissions = submissions.filter(registration__hackathon_id=hackathon_filter)
    
    if search:
        submissions = submissions.filter(
            Q(registration__user__username__icontains=search) |
            Q(team__name__icontains=search) |
            Q(github_link__icontains=search)
        )
    
    # Add scores to submissions
    for submission in submissions:
        scores = Score.objects.filter(submission=submission)
        if scores.exists():
            total_scores = [s.innovation + s.impact + s.presentation + s.technical_quality for s in scores]
            submission.avg_score = sum(total_scores) / len(total_scores) if total_scores else 0
        else:
            submission.avg_score = None
    
    context = {
        'submissions': submissions,
        'hackathons': Hackathon.objects.all(),
        'hackathon_filter': hackathon_filter,
        'search': search,
    }
    
    return render(request, 'admin/submissions.html', context)

@staff_member_required
def bulk_email_users(request):
    """Send bulk email to users"""
    if request.method == 'POST':
        recipient_type = request.POST.get('recipient_type', 'all')
        subject = request.POST.get('subject', '')
        message = request.POST.get('message', '')
        
        if not subject or not message:
            messages.error(request, 'Subject and message are required.')
            return redirect('bulk_email_users')
        
        recipients = []
        if recipient_type == 'all':
            recipients = User.objects.filter(is_active=True)
        elif recipient_type == 'participants':
            recipients = User.objects.filter(profile__role='participant', is_active=True)
        elif recipient_type == 'judges':
            recipients = User.objects.filter(profile__role='judge', is_active=True)
        elif recipient_type == 'admins':
            recipients = User.objects.filter(is_superuser=True, is_active=True)
        
        sent_count = 0
        for user in recipients:
            try:
                send_mail(
                    subject,
                    message,
                    settings.DEFAULT_FROM_EMAIL,
                    [user.email],
                    fail_silently=False,
                )
                sent_count += 1
            except Exception:
                pass
        
        messages.success(request, f'Email sent to {sent_count} user(s)!')
        return redirect('admin_dashboard')
    
    return render(request, 'admin/bulk_email.html')

@staff_member_required
def hackathon_templates(request):
    """Manage hackathon templates"""
    # This could store common hackathon configurations
    return render(request, 'admin/hackathon_templates.html')

@staff_member_required
def system_settings(request):
    """System settings management"""
    if request.method == 'POST':
        # Save settings (you can implement settings model later)
        messages.success(request, 'Settings saved successfully!')
        return redirect('system_settings')
    
    return render(request, 'admin/system_settings.html')
