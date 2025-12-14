from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User
from .models import UserProfile, ICPSubmission, Lead, LeadCampaign


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    """Admin interface for UserProfile"""
    list_display = ('user', 'company_name', 'industry', 'company_size', 'has_apollo_key', 'created_at')
    list_filter = ('industry', 'company_size', 'created_at')
    search_fields = ('user__username', 'user__email', 'company_name')
    raw_id_fields = ('user',)
    
    fieldsets = (
        ('User', {
            'fields': ('user',)
        }),
        ('Company Information', {
            'fields': ('company_name', 'company_size', 'industry', 'company_website')
        }),
        ('Apollo.io Integration', {
            'fields': ('apollo_api_key',),
            'description': 'Apollo.io API key for lead generation'
        }),
        ('Preferences', {
            'fields': ('goals', 'receive_marketing_emails')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    readonly_fields = ('created_at', 'updated_at')
    
    def has_apollo_key(self, obj):
        return bool(obj.apollo_api_key)
    has_apollo_key.boolean = True
    has_apollo_key.short_description = 'Has API Key'


@admin.register(ICPSubmission)
class ICPSubmissionAdmin(admin.ModelAdmin):
    """Admin interface for ICPSubmission"""
    list_display = ('user', 'company_name', 'status', 'submitted_at', 'generated_leads', 'verified_leads')
    list_filter = ('status', 'submitted_at', 'processed_at')
    search_fields = ('user__username', 'company_name', 'email_address', 'your_name')
    readonly_fields = ('submitted_at', 'processed_at', 'updated_at')
    
    fieldsets = (
        ('User Information', {
            'fields': ('user',)
        }),
        ('Contact Information', {
            'fields': ('your_name', 'email_address', 'phone_number')
        }),
        ('Company Details', {
            'fields': ('company_name',)
        }),
        ('ICP Description', {
            'fields': ('icp_file', 'icp_description', 'additional_notes', 'follow_up_requested')
        }),
        ('Apollo.io Search Parameters', {
            'fields': ('company_size_search', 'location_search', 'category_search', 'job_type_search')
        }),
        ('Status', {
            'fields': ('status', 'generated_leads', 'verified_leads')
        }),
        ('Timestamps', {
            'fields': ('submitted_at', 'processed_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    """Admin interface for Lead"""
    list_display = ('full_name', 'company_name', 'job_title', 'has_email', 'has_linkedin', 'email_verified', 'lead_status', 'created_at')
    list_filter = ('email_verified', 'email_verification_status', 'lead_status', 'created_at')
    search_fields = ('first_name', 'last_name', 'email', 'linkedin_url', 'company_name', 'job_title')
    raw_id_fields = ('icp_submission',)
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('ICP Submission', {
            'fields': ('icp_submission',)
        }),
        ('Contact Information', {
            'fields': ('first_name', 'last_name', 'email', 'linkedin_url', 'phone', 'location')
        }),
        ('Professional Information', {
            'fields': ('job_title', 'company_name', 'company_website')
        }),
        ('Verification Status', {
            'fields': ('email_verified', 'email_verification_status', 'lead_status')
        }),
        ('Additional Data', {
            'fields': ('additional_data',),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def has_email(self, obj):
        return bool(obj.email)
    has_email.boolean = True
    has_email.short_description = 'Has Email'
    
    def has_linkedin(self, obj):
        return bool(obj.linkedin_url)
    has_linkedin.boolean = True
    has_linkedin.short_description = 'Has LinkedIn'
    
    def full_name(self, obj):
        return f"{obj.first_name} {obj.last_name}"
    full_name.short_description = 'Full Name'


@admin.register(LeadCampaign)
class LeadCampaignAdmin(admin.ModelAdmin):
    """Admin interface for LeadCampaign"""
    list_display = ('lead', 'subject', 'template_type', 'status', 'sent_at', 'created_at')
    list_filter = ('status', 'template_type', 'sent_at', 'created_at')
    search_fields = ('lead__first_name', 'lead__last_name', 'lead__email', 'subject')
    raw_id_fields = ('user', 'lead')
    readonly_fields = ('created_at', 'updated_at', 'sent_at', 'opened_at', 'clicked_at', 'replied_at')


# Register inline admin for UserProfile
class UserProfileInline(admin.StackedInline):
    """Inline admin for UserProfile in User admin"""
    model = UserProfile
    can_delete = False
    verbose_name_plural = 'Profile'
    fk_name = 'user'


# Extend UserAdmin to include profile
class UserAdmin(BaseUserAdmin):
    """Extended User admin with profile"""
    inlines = (UserProfileInline,)


# Re-register UserAdmin
admin.site.unregister(User)
admin.site.register(User, UserAdmin)

