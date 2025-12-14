from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver

class UserProfile(models.Model):
    """Extended user profile with company information"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    
    # Company Information
    company_name = models.CharField(max_length=255, blank=True, null=True)
    company_size = models.CharField(
        max_length=50, 
        choices=[
            ('1-10', '1-10 employees'),
            ('11-50', '11-50 employees'),
            ('51-200', '51-200 employees'),
            ('201-500', '201-500 employees'),
            ('501-1000', '501-1000 employees'),
            ('1000+', '1000+ employees'),
        ],
        blank=True, 
        null=True
    )
    industry = models.CharField(
        max_length=100,
        choices=[
            ('technology', 'Technology'),
            ('healthcare', 'Healthcare'),
            ('finance', 'Finance'),
            ('retail', 'Retail'),
            ('manufacturing', 'Manufacturing'),
            ('education', 'Education'),
            ('real_estate', 'Real Estate'),
            ('consulting', 'Consulting'),
            ('other', 'Other'),
        ],
        blank=True,
        null=True
    )
    company_website = models.URLField(blank=True, null=True)
    
    # Apollo.io API Key
    apollo_api_key = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text='Apollo.io API key for lead generation'
    )
    
    # Preferences
    goals = models.JSONField(default=list, blank=True)
    receive_marketing_emails = models.BooleanField(default=False)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'User Profile'
        verbose_name_plural = 'User Profiles'
    
    def __str__(self):
        return f"{self.user.username}'s Profile"


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    """Auto-create user profile when a new user is created"""
    if created:
        UserProfile.objects.create(user=instance)


@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    """Auto-save user profile when user is updated"""
    if hasattr(instance, 'profile'):
        instance.profile.save()


class ICPSubmission(models.Model):
    """User's ICP (Ideal Customer Profile) submissions"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='icp_submissions')
    
    # Contact Information
    your_name = models.CharField(max_length=255)
    email_address = models.EmailField()
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    
    # ICP Details
    company_name = models.CharField(max_length=255)
    icp_file = models.FileField(upload_to='icp_files/', help_text='Upload your ICP Excel file', blank=True, null=True)
    icp_description = models.TextField(blank=True, null=True)
    
    # Apollo.io Search Parameters (Mandatory)
    company_size_search = models.CharField(max_length=50, default='', help_text='Company size filter for Apollo.io search')
    location_search = models.CharField(max_length=255, default='', help_text='Geographic location filter for Apollo.io search')
    category_search = models.CharField(max_length=100, default='', help_text='Industry category filter for Apollo.io search')
    job_type_search = models.CharField(max_length=255, default='', help_text='Job title/type filter for Apollo.io search')
    
    additional_notes = models.TextField(blank=True, null=True)
    follow_up_requested = models.BooleanField(default=False)
    
    # Status
    STATUS_CHOICES = [
        ('pending', 'Pending Review'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('on_hold', 'On Hold'),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    # Results (to be populated after processing)
    generated_leads = models.IntegerField(default=0)
    verified_leads = models.IntegerField(default=0)
    
    # Timestamps
    submitted_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'ICP Submission'
        verbose_name_plural = 'ICP Submissions'
        ordering = ['-submitted_at']
    
    def __str__(self):
        return f"ICP Submission by {self.user.username} - {self.company_name}"


class Lead(models.Model):
    """Generated leads linked to ICP submissions or CSV imports"""
    icp_submission = models.ForeignKey(ICPSubmission, on_delete=models.CASCADE, related_name='leads', blank=True, null=True)
    csv_import = models.ForeignKey('CSVImport', on_delete=models.CASCADE, related_name='leads', blank=True, null=True)
    
    # Contact Information
    first_name = models.CharField(max_length=100, blank=True, null=True)
    last_name = models.CharField(max_length=100, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    linkedin_url = models.URLField(blank=True, null=True, help_text='LinkedIn profile URL')
    phone = models.CharField(max_length=20, blank=True, null=True)
    job_title = models.CharField(max_length=200, blank=True, null=True)
    company_name = models.CharField(max_length=255, blank=True, null=True)
    company_website = models.URLField(blank=True, null=True)
    location = models.CharField(max_length=255, blank=True, null=True)
    
    # Verification Status
    email_verified = models.BooleanField(default=False)
    email_verification_status = models.CharField(
        max_length=20,
        choices=[
            ('pending', 'Pending'),
            ('deliverable', 'Deliverable'),
            ('risky', 'Risky'),
            ('undeliverable', 'Undeliverable'),
        ],
        default='pending'
    )
    
    # Lead Status
    LEAD_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('contacted', 'Contacted'),
        ('responded', 'Responded'),
        ('converted', 'Converted'),
        ('lost', 'Lost'),
    ]
    lead_status = models.CharField(max_length=20, choices=LEAD_STATUS_CHOICES, default='pending')
    
    # Notes
    notes = models.TextField(blank=True, null=True, help_text='User notes about this lead')
    
    # Additional Data
    additional_data = models.JSONField(default=dict, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Lead'
        verbose_name_plural = 'Leads'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.first_name} {self.last_name} - {self.company_name}"


class CSVImport(models.Model):
    """CSV file imports for potential clients"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='csv_imports')
    csv_file = models.FileField(upload_to='csv_imports/', help_text='Upload CSV file with potential clients')
    filename = models.CharField(max_length=255)
    
    # Import Statistics
    total_rows = models.IntegerField(default=0)
    imported_leads = models.IntegerField(default=0)
    skipped_rows = models.IntegerField(default=0)
    
    # Store original CSV row data for better matching during export
    # This stores a JSON mapping of CSV row indices to lead IDs
    row_to_lead_mapping = models.JSONField(default=dict, blank=True, help_text='Mapping of CSV row numbers to lead IDs')
    
    # Status
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    error_message = models.TextField(blank=True, null=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'CSV Import'
        verbose_name_plural = 'CSV Imports'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"CSV Import: {self.filename} by {self.user.username}"


class LeadCampaign(models.Model):
    """Email campaigns for leads"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='campaigns')
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name='campaigns')
    
    # Campaign Details
    subject = models.CharField(max_length=255)
    email_body = models.TextField()
    template_type = models.CharField(max_length=50, blank=True)
    
    # Status
    CAMPAIGN_STATUS_CHOICES = [
        ('scheduled', 'Scheduled'),
        ('sent', 'Sent'),
        ('opened', 'Opened'),
        ('clicked', 'Clicked'),
        ('replied', 'Replied'),
        ('bounced', 'Bounced'),
    ]
    status = models.CharField(max_length=20, choices=CAMPAIGN_STATUS_CHOICES, default='scheduled')
    
    # Results
    sent_at = models.DateTimeField(blank=True, null=True)
    opened_at = models.DateTimeField(blank=True, null=True)
    clicked_at = models.DateTimeField(blank=True, null=True)
    replied_at = models.DateTimeField(blank=True, null=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Lead Campaign'
        verbose_name_plural = 'Lead Campaigns'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Campaign for {self.lead.first_name} {self.lead.last_name}"

