from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from events import views as events_views

urlpatterns = [
    # Custom admin dashboard URLs (must come before Django admin)
    path("admin/dashboard/", events_views.admin_dashboard, name="admin_dashboard"),
    path("admin/users/", events_views.admin_users_filtered, name="admin_users"),
    path("admin/users/<int:user_id>/edit/", events_views.admin_edit_user, name="admin_edit_user"),
    path("admin/users/<int:user_id>/delete/", events_views.admin_delete_user, name="admin_delete_user"),
    path("admin/teams/", events_views.admin_view_teams, name="admin_view_teams"),
    path("admin/analytics/", events_views.enhanced_analytics, name="enhanced_analytics"),
    path("admin/judges/", events_views.manage_judges, name="manage_judges"),
    path("admin/hackathon/<int:hackathon_id>/assign-judge/", events_views.assign_judge_to_hackathon, name="assign_judge"),
    path("admin/hackathon/<int:hackathon_id>/announce-results/", events_views.announce_results, name="announce_results"),
    
    # Additional Admin Features
    path("admin/hackathon/<int:pk>/clone/", events_views.clone_hackathon, name="clone_hackathon"),
    path("admin/bulk-delete/", events_views.bulk_delete_hackathons, name="bulk_delete_hackathons"),
    path("admin/export/<str:data_type>/", events_views.export_data, name="export_data"),
    path("admin/submissions/", events_views.manage_submissions, name="manage_submissions"),
    path("admin/bulk-email/", events_views.bulk_email_users, name="bulk_email_users"),
    path("admin/templates/", events_views.hackathon_templates, name="hackathon_templates"),
    path("admin/settings/", events_views.system_settings, name="system_settings"),
    
    # Django admin (must come after custom admin URLs to avoid conflicts)
    path("admin/", admin.site.urls),
    
    path("", include("events.urls")),  # Main app URLs
    path("accounts/", include("accounts.urls")),  # Authentication URLs
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
