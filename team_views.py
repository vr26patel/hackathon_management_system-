from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.views.decorators.http import require_POST
from .models import Team, TeamInvitation, Notification
from .forms import TeamInvitationForm, TeamMemberSearchForm, TransferLeadershipForm
from .utils import send_team_invitation_email, send_invitation_accepted_email, send_invitation_declined_email, send_invitation_cancelled_email

@login_required
def team_detail(request, team_id):
    if request.user.is_staff:
        team = get_object_or_404(Team, id=team_id)
    else:
        team = get_object_or_404(Team, id=team_id, members=request.user)

    # Get pending invitations for this team
    pending_invitations = TeamInvitation.objects.filter(team=team, status='pending')

    # Get team members with their roles
    members = team.members.all()

    context = {
        'team': team,
        'members': members,
        'pending_invitations': pending_invitations,
        'is_leader': team.leader == request.user,
    }
    return render(request, 'events/team_detail.html', context)

@login_required
def invite_team_member(request, team_id):
    team = get_object_or_404(Team, id=team_id, members=request.user)
    
    if request.method == 'POST':
        form = TeamInvitationForm(request.POST, team=team, inviter=request.user)
        if form.is_valid():
            try:
                invitee_email = form.cleaned_data['invitee_email']
                
                # Check if invitation already exists
                existing_invitation = TeamInvitation.objects.filter(
                    team=team, 
                    invitee_email=invitee_email
                ).first()
                
                if existing_invitation:
                    if existing_invitation.status == 'pending':
                        messages.warning(request, f'An invitation to {invitee_email} is already pending for this team.')
                        return redirect('team_detail', team_id=team_id)
                    elif existing_invitation.status == 'accepted':
                        messages.warning(request, f'{invitee_email} has already accepted an invitation to this team.')
                        return redirect('team_detail', team_id=team_id)
                    elif existing_invitation.status in ['declined', 'cancelled', 'expired']:
                        # Update existing invitation instead of creating new one
                        existing_invitation.status = 'pending'
                        existing_invitation.inviter = request.user
                        existing_invitation.message = form.cleaned_data.get('message', '')
                        # Set expires_at to 7 days from now
                        from django.utils import timezone
                        from datetime import timedelta
                        existing_invitation.expires_at = timezone.now() + timedelta(days=7)
                        existing_invitation.save()
                        
                        invitation = existing_invitation
                        messages.info(request, f'Re-sent invitation to {invitee_email}!')
                    else:
                        messages.error(request, f'Cannot process invitation for {invitee_email}.')
                        return redirect('team_detail', team_id=team_id)
                else:
                    # Create new invitation
                    invitation = form.save()
                    messages.success(request, f'Invitation sent to {invitation.invitee_email}!')
                
                # Send email invitation: show only one outcome message for email
                email_sent = send_team_invitation_email(invitation, request)
                if email_sent:
                    messages.success(request, f'Invitation email sent to {invitation.invitee_email}.')
                else:
                    messages.warning(request, f'Invitation created, but email could not be sent to {invitation.invitee_email}.')
                
                return redirect('team_detail', team_id=team_id)
            except ValidationError as e:
                messages.error(request, str(e))
            except Exception as e:
                # Handle any other errors including IntegrityError
                messages.error(request, f'Error creating invitation: {str(e)}')
    else:
        form = TeamInvitationForm(team=team, inviter=request.user)
    
    return render(request, 'events/invite_member.html', {
        'form': form,
        'team': team
    })

@login_required
def accept_invitation(request, invitation_id):
    invitation = get_object_or_404(TeamInvitation, id=invitation_id, invitee=request.user, status='pending')
    
    try:
        invitation.accept()
        
        # Send email notification to inviter
        send_invitation_accepted_email(invitation)
        
        messages.success(request, f'You have joined {invitation.team.name}!')
    except ValidationError as e:
        messages.error(request, str(e))
    
    return redirect('my_teams')

@login_required
def decline_invitation(request, invitation_id):
    invitation = get_object_or_404(TeamInvitation, id=invitation_id, invitee=request.user, status='pending')
    
    try:
        invitation.decline()
        
        # Send email notification to inviter
        send_invitation_declined_email(invitation)
        
        messages.success(request, 'Invitation declined.')
    except ValidationError as e:
        messages.error(request, str(e))
    
    return redirect('my_teams')

@login_required
def cancel_invitation(request, invitation_id):
    """Cancel an invitation (only the inviter can do this)"""
    invitation = get_object_or_404(TeamInvitation, id=invitation_id, inviter=request.user, status='pending')
    
    if request.method == 'POST':
        try:
            invitation.cancel()
            
            # Send email notification to invitee
            send_invitation_cancelled_email(invitation)
            
            messages.success(request, f'Invitation to {invitation.invitee_email} has been cancelled.')
        except ValidationError as e:
            messages.error(request, str(e))
    
    return redirect('team_detail', team_id=invitation.team.id)

@login_required
def remove_team_member(request, team_id, user_id):
    team = get_object_or_404(Team, id=team_id, leader=request.user)
    user_to_remove = get_object_or_404(User, id=user_id)
    
    if request.method == 'POST':
        try:
            team.remove_member(user_to_remove)
            messages.success(request, f'{user_to_remove.get_full_name()} has been removed from the team.')
        except ValidationError as e:
            messages.error(request, str(e))
    
    return redirect('team_detail', team_id=team_id)

@login_required
def transfer_leadership(request, team_id):
    team = get_object_or_404(Team, id=team_id, leader=request.user)
    
    if request.method == 'POST':
        form = TransferLeadershipForm(request.POST, team=team)
        if form.is_valid():
            new_leader = form.cleaned_data['new_leader']
            try:
                team.transfer_leadership(new_leader)
                messages.success(request, f'Leadership transferred to {new_leader.get_full_name()}.')
                return redirect('team_detail', team_id=team_id)
            except ValidationError as e:
                messages.error(request, str(e))
    else:
        form = TransferLeadershipForm(team=team)
    
    return render(request, 'events/transfer_leadership.html', {
        'form': form,
        'team': team
    })

@login_required
def leave_team_confirm(request, team_id):
    team = get_object_or_404(Team, id=team_id, members=request.user)
    
    if request.method == 'POST':
        try:
            team.remove_member(request.user)
            messages.success(request, f'You have left {team.name}.')
            return redirect('my_teams')
        except ValidationError as e:
            messages.error(request, str(e))
    
    return render(request, 'events/leave_team_confirm.html', {'team': team})

@login_required
def search_team_members(request, team_id):
    team = get_object_or_404(Team, id=team_id, members=request.user)
    
    if request.method == 'GET':
        form = TeamMemberSearchForm(request.GET, hackathon=team.hackathon)
        if form.is_valid():
            search_results = form.get_search_results()
        else:
            search_results = User.objects.none()
    else:
        form = TeamMemberSearchForm(hackathon=team.hackathon)
        search_results = User.objects.none()
    
    return render(request, 'events/search_members.html', {
        'form': form,
        'search_results': search_results,
        'team': team
    })

@login_required
@require_POST
def add_team_member(request, team_id, user_id):
    team = get_object_or_404(Team, id=team_id, leader=request.user)
    user_to_add = get_object_or_404(User, id=user_id)
    
    try:
        team.add_member(user_to_add)
        messages.success(request, f'{user_to_add.get_full_name()} has been added to the team.')
    except ValidationError as e:
        messages.error(request, str(e))
    
    return redirect('team_detail', team_id=team_id)
