from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.conf import settings
from django.urls import reverse
from django.contrib.sites.shortcuts import get_current_site

def send_team_invitation_email(invitation, request=None):
    """
    Send a team invitation email to the invitee
    """
    try:
        # Get the current site for building URLs
        try:
            if request:
                current_site = get_current_site(request)
                domain = current_site.domain
            else:
                # Try to get the default site
                from django.contrib.sites.models import Site
                site = Site.objects.get(id=1)
                domain = site.domain
        except Exception:
            domain = 'localhost:8000'  # Fallback for development
        
        # Build URLs
        accept_url = f"http://{domain}{reverse('accept_invitation', kwargs={'invitation_id': invitation.id})}"
        decline_url = f"http://{domain}{reverse('decline_invitation', kwargs={'invitation_id': invitation.id})}"
        signup_url = f"http://{domain}{reverse('signup')}"
        
        # Prepare context for email template
        context = {
            'invitation': invitation,
            'team': invitation.team,
            'inviter': invitation.inviter,
            'message': invitation.message,
            'accept_url': accept_url,
            'decline_url': decline_url,
            'signup_url': signup_url,
        }
        
        # Render email template
        html_message = render_to_string('emails/team_invitation.html', context)
        plain_message = strip_tags(html_message)
        
        # Email subject
        subject = f"Team Invitation: Join {invitation.team.name} for {invitation.team.hackathon.title}"
        
        # Send email
        send_mail(
            subject=subject,
            message=plain_message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[invitation.invitee_email],
            html_message=html_message,
            fail_silently=False,
        )
        
        return True
        
    except Exception as e:
        print(f"Error sending invitation email: {e}")
        return False

def send_invitation_accepted_email(invitation):
    """
    Send notification email to inviter when invitation is accepted
    """
    try:
        subject = f"Invitation Accepted: {invitation.invitee.get_full_name()} joined {invitation.team.name}"
        
        message = f"""
        Hello {invitation.inviter.get_full_name()},
        
        Great news! {invitation.invitee.get_full_name()} has accepted your invitation to join team "{invitation.team.name}" for the hackathon "{invitation.team.hackathon.title}".
        
        Your team now has {invitation.team.member_count} members.
        
        Best regards,
        Hackathon Management System
        """
        
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[invitation.inviter.email],
            fail_silently=False,
        )
        
        return True
        
    except Exception as e:
        print(f"Error sending acceptance email: {e}")
        return False

def send_invitation_declined_email(invitation):
    """
    Send notification email to inviter when invitation is declined
    """
    try:
        subject = f"Invitation Declined: {invitation.invitee.get_full_name()} declined to join {invitation.team.name}"
        
        message = f"""
        Hello {invitation.inviter.get_full_name()},
        
        {invitation.invitee.get_full_name()} has declined your invitation to join team "{invitation.team.name}" for the hackathon "{invitation.team.hackathon.title}".
        
        You can invite other participants to join your team.
        
        Best regards,
        Hackathon Management System
        """
        
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[invitation.inviter.email],
            fail_silently=False,
        )
        
        return True
        
    except Exception as e:
        print(f"Error sending decline email: {e}")
        return False

def send_invitation_cancelled_email(invitation):
    """
    Send notification email to invitee when invitation is cancelled
    """
    try:
        if not invitation.invitee:
            return True  # No user to notify
        
        subject = f"Invitation Cancelled: {invitation.team.name} invitation cancelled"
        
        message = f"""
        Hello {invitation.invitee.get_full_name()},
        
        Your invitation to join team "{invitation.team.name}" for the hackathon "{invitation.team.hackathon.title}" has been cancelled by {invitation.inviter.get_full_name()}.
        
        You can still join other teams or create your own team for this hackathon.
        
        Best regards,
        Hackathon Management System
        """
        
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[invitation.invitee.email],
            fail_silently=False,
        )
        
        return True
        
    except Exception as e:
        print(f"Error sending cancellation email: {e}")
        return False
