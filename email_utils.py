from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.conf import settings

def send_registration_confirmation(user, hackathon, request=None):
    """Send email when user registers for a hackathon"""
    try:
        subject = f'Registration Confirmed - {hackathon.title}'
        
        context = {
            'user': user,
            'hackathon': hackathon,
            'domain': request.get_host() if request else 'localhost'
        }
        
        # Try to use HTML template if exists, otherwise use plain text
        try:
            html_message = render_to_string('emails/registration_confirmation.html', context)
            message = strip_tags(html_message)
        except:
            message = f"""
Hello {user.first_name or user.username},

Congratulations! You have successfully registered for {hackathon.title}.

Event Details:
- Start Date: {hackathon.start_date.strftime('%B %d, %Y')}
- End Date: {hackathon.end_date.strftime('%B %d, %Y')}
- Location: {hackathon.location}
{f"- Prize: {hackathon.prize}" if hackathon.prize else ""}

Next Steps:
1. Create or join a team
2. Prepare your project
3. Submit before the deadline

Good luck!

Best regards,
Hackathon Platform Team
            """
            html_message = None
        
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            html_message=html_message,
            fail_silently=False,
        )
        return True
    except Exception as e:
        print(f"Error sending registration confirmation: {e}")
        return False

def send_judge_assignment_notification(judge_user, hackathon):
    """Send email when judge is assigned to hackathon"""
    try:
        subject = f'Judge Assignment - {hackathon.title}'
        
        message = f"""
Hello {judge_user.first_name or judge_user.username},

You have been assigned as a judge for {hackathon.title}.

Event Details:
- Start Date: {hackathon.start_date.strftime('%B %d, %Y')}
- End Date: {hackathon.end_date.strftime('%B %d, %Y')}
- Location: {hackathon.location}

Your Responsibilities:
- Review project submissions
- Score teams on multiple criteria
- Provide constructive feedback
- Help determine winners

You can access your judge dashboard to view submissions.

Thank you for your participation!

Best regards,
Hackathon Platform Team
        """
        
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[judge_user.email],
            fail_silently=False,
        )
        return True
    except Exception as e:
        print(f"Error sending judge assignment notification: {e}")
        return False

def send_result_announcement(submission, rank, total_score):
    """Send email when results are announced"""
    try:
        user = submission.registration.user
        hackathon = submission.registration.hackathon
        team_name = submission.team.name if submission.team else "Individual"
        
        subject = f'Results Announced - {hackathon.title}'
        
        message = f"""
Hello {user.first_name or user.username},

The results for {hackathon.title} have been announced!

Your Results:
- Team: {team_name}
- Rank: #{rank}
- Total Score: {total_score}/100
{"- Prize: " + hackathon.prize if rank <= 3 and hackathon.prize else ""}

{"🎉 Congratulations on your achievement!" if rank <= 3 else "Thank you for participating!"}

You can view the complete leaderboard on the platform.

Best regards,
Hackathon Platform Team
        """
        
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
        return True
    except Exception as e:
        print(f"Error sending result announcement: {e}")
        return False

def send_submission_confirmation(submission):
    """Send email when project is submitted"""
    try:
        user = submission.registration.user
        hackathon = submission.registration.hackathon
        team_name = submission.team.name if submission.team else "Individual"
        
        subject = f'Project Submission Confirmed - {hackathon.title}'
        
        message = f"""
Hello {user.first_name or user.username},

Your project submission for {hackathon.title} has been received successfully!

Submission Details:
- Team: {team_name}
- Submitted At: {submission.submitted_at.strftime('%B %d, %Y at %I:%M %p')}
- GitHub: {submission.github_link}
{"- Video: " + submission.video_link if submission.video_link else ""}

What's Next?
- Judges will review your submission
- Scores will be published after evaluation
- Check the leaderboard for results

Good luck!

Best regards,
Hackathon Platform Team
        """
        
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
        return True
    except Exception as e:
        print(f"Error sending submission confirmation: {e}")
        return False

def send_score_notification(submission, score, judge):
    """Send email when submission is scored"""
    try:
        user = submission.registration.user
        hackathon = submission.registration.hackathon
        team_name = submission.team.name if submission.team else "Individual"
        
        subject = f'Your Project Has Been Scored - {hackathon.title}'
        
        message = f"""
Hello {user.first_name or user.username},

Your submission for {hackathon.title} has been scored by Judge {judge.user.get_full_name() or judge.user.username}.

Score Breakdown:
- Innovation: {score.innovation}/10
- Impact: {score.impact}/10
- Presentation: {score.presentation}/10
- Technical Quality: {score.technical_quality}/10
- Total Score: {score.total_score}/40

Feedback:
{score.feedback}

You can view all scores on your dashboard.

Best regards,
Hackathon Platform Team
        """
        
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
        return True
    except Exception as e:
        print(f"Error sending score notification: {e}")
        return False