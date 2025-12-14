"""
URL configuration for LeadGen project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static
from . import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.home, name='home'),
    
    # Authentication URLs
    path('login/', views.CustomLoginView.as_view(), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='/'), name='logout'),
    path('register/', views.signup, name='register'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('submit-icp/', views.submit_icp, name='submit_icp'),
    path('leads/<int:icp_submission_id>/', views.view_leads, name='view_leads'),
    path('leads/<int:lead_id>/send-email/', views.send_email_to_lead, name='send_email_to_lead'),
    path('leads/send-bulk-emails/', views.send_bulk_emails, name='send_bulk_emails'),
    
    # CSV Import URLs
    path('upload-csv/', views.upload_csv, name='upload_csv'),
    path('csv-imports/<int:csv_import_id>/', views.view_csv_leads, name='view_csv_leads'),
    path('csv-imports/<int:csv_import_id>/export/', views.export_csv_with_notes, name='export_csv_with_notes'),
    path('leads/<int:lead_id>/get-note/', views.get_lead_note, name='get_lead_note'),
    path('leads/<int:lead_id>/update-note/', views.update_lead_note, name='update_lead_note'),
    
    # Password Reset URLs
    path('password-reset/', views.CustomPasswordResetView.as_view(), name='password_reset'),
    path('password-reset/done/', views.CustomPasswordResetDoneView.as_view(), name='password_reset_done'),
    path('password-reset-confirm/<uidb64>/<token>/', views.CustomPasswordResetConfirmView.as_view(), name='password_reset_confirm'),
    path('password-reset-complete/', auth_views.PasswordResetCompleteView.as_view(template_name='auth/password_reset_complete.html'), name='password_reset_complete'),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
