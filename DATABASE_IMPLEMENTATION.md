# Database Implementation for Authentication System

## 📊 Database Schema Overview

This document describes the database structure for the LeadGen Pro authentication system.

## 🗄️ Database Models

### 1. **UserProfile** (Extended User Information)
**File:** `LeadGen/models.py` (Lines 6-47)

Stores additional user information beyond Django's default User model.

```python
class UserProfile(models.Model):
    user = models.OneToOneField(User, ...)
    company_name = models.CharField(max_length=255)
    company_size = models.CharField(max_length=50)
    industry = models.CharField(max_length=100)
    company_website = models.URLField()
    goals = models.JSONField(default=list)
    receive_marketing_emails = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
```

**Fields:**
- `user` - One-to-one relationship with Django User
- `company_name` - Company name
- `company_size` - Employee range (1-10, 11-50, etc.)
- `industry` - Industry sector
- `company_website` - Company website URL
- `goals` - JSON array of user goals
- `receive_marketing_emails` - Marketing consent

**Features:**
- Auto-created when a new user registers (via signal)
- Links to User via OneToOne relationship
- Access via `user.profile` attribute

---

### 2. **ICPSubmission** (Ideal Customer Profile Submissions)
**File:** `LeadGen/models.py` (Lines 52-90)

Stores user submissions of their Ideal Customer Profile.

```python
class ICPSubmission(models.Model):
    user = models.ForeignKey(User, ...)
    your_name = models.CharField(max_length=255)
    email_address = models.EmailField()
    phone_number = models.CharField(max_length=20)
    company_name = models.CharField(max_length=255)
    icp_description = models.TextField()
    additional_notes = models.TextField()
    follow_up_requested = models.BooleanField(default=False)
    status = models.CharField(max_length=20)  # pending, processing, completed, on_hold
    generated_leads = models.IntegerField(default=0)
    verified_leads = models.IntegerField(default=0)
    submitted_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True)
```

**Status Options:**
- `pending` - Pending Review
- `processing` - Processing
- `completed` - Completed
- `on_hold` - On Hold

---

### 3. **Lead** (Generated Leads)
**File:** `LeadGen/models.py` (Lines 93-133)

Stores individual leads generated from ICP submissions.

```python
class Lead(models.Model):
    icp_submission = models.ForeignKey(ICPSubmission, ...)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    job_title = models.CharField(max_length=200)
    company_name = models.CharField(max_length=255)
    company_website = models.URLField()
    location = models.CharField(max_length=255)
    email_verified = models.BooleanField(default=False)
    email_verification_status = models.CharField(max_length=20)
    lead_status = models.CharField(max_length=20)  # pending, contacted, etc.
    additional_data = models.JSONField(default=dict)
```

**Email Verification Status:**
- `deliverable` - Email is deliverable
- `risky` - Email might be risky
- `undeliverable` - Email is undeliverable

**Lead Status:**
- `pending` - Pending
- `contacted` - Contacted
- `responded` - Responded
- `converted` - Converted
- `lost` - Lost

---

### 4. **LeadCampaign** (Email Campaigns)
**File:** `LeadGen/models.py` (Lines 136-177)

Stores email campaigns sent to leads.

```python
class LeadCampaign(models.Model):
    user = models.ForeignKey(User, ...)
    lead = models.ForeignKey(Lead, ...)
    subject = models.CharField(max_length=255)
    email_body = models.TextField()
    template_type = models.CharField(max_length=50)
    status = models.CharField(max_length=20)
    sent_at = models.DateTimeField(null=True)
    opened_at = models.DateTimeField(null=True)
    clicked_at = models.DateTimeField(null=True)
    replied_at = models.DateTimeField(null=True)
```

**Campaign Status:**
- `scheduled` - Scheduled
- `sent` - Sent
- `opened` - Opened
- `clicked` - Clicked
- `replied` - Replied
- `bounced` - Bounced

---

## 🔄 Database Relationships

```
User (Django Built-in)
  ↓ OneToOne
UserProfile
  ↓ OneToMany
ICPSubmission
  ↓ OneToMany
Lead
  ↓ OneToMany
LeadCampaign
```

---

## 🎯 Key Features

### Auto-Create User Profile
When a new user registers, a `UserProfile` is automatically created via Django signals:

```python
@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.create(user=instance)
```

### Data Flow

1. **Registration:**
   - User creates account → `User` created
   - Signal triggers → `UserProfile` auto-created
   - User fills company info → `UserProfile` updated

2. **ICP Submission:**
   - User submits ICP → `ICPSubmission` created
   - Status: `pending`

3. **Lead Generation:**
   - ICP processed → `Lead` objects created
   - Email verified → Status updated
   - `ICPSubmission` status → `completed`

4. **Campaigns:**
   - Email sent → `LeadCampaign` created
   - Status tracking → Updated as user interacts

---

## 🛠️ Admin Interface

All models are registered in `LeadGen/admin.py`:

- **UserAdmin** - Extended with inline UserProfile
- **UserProfileAdmin** - Manage user profiles
- **ICPSubmissionAdmin** - Track ICP submissions
- **LeadAdmin** - Manage generated leads
- **LeadCampaignAdmin** - Track email campaigns

**Access:** `/admin/`

---

## 📝 Database Tables Created

After running migrations, these tables are created:

1. `auth_user` - Django's built-in User model
2. `LeadGen_userprofile` - Extended user information
3. `LeadGen_icpsubmission` - ICP submissions
4. `LeadGen_lead` - Generated leads
5. `LeadGen_leadcampaign` - Email campaigns

Plus Django's authentication tables:
- `auth_group`
- `auth_permission`
- `auth_user_groups`
- `auth_user_user_permissions`
- `django_session`
- `django_admin_log`
- `django_content_type`

---

## 🔍 Usage Examples

### Access User Profile
```python
user = request.user
company_name = user.profile.company_name
industry = user.profile.industry
```

### Get User's ICP Submissions
```python
submissions = ICPSubmission.objects.filter(user=request.user)
```

### Get Leads for an ICP
```python
icp = ICPSubmission.objects.get(id=1)
leads = icp.leads.all()
```

### Track Campaign Status
```python
campaign = LeadCampaign.objects.get(id=1)
campaign.status = 'sent'
campaign.sent_at = timezone.now()
campaign.save()
```

---

## 🚀 Migrations

**Create migrations:**
```bash
python manage.py makemigrations LeadGen
```

**Apply migrations:**
```bash
python manage.py migrate
```

**View migration status:**
```bash
python manage.py showmigrations
```

---

## 📊 Database Schema Visualization

```
┌─────────────────┐
│   User (Auth)   │
└────────┬────────┘
         │ OneToOne
         ▼
┌─────────────────┐
│  UserProfile    │
└────────┬────────┘
         │ OneToMany
         ▼
┌──────────────────┐
│ ICPSubmission   │
└────────┬─────────┘
         │ OneToMany
         ▼
┌─────────────────┐      ┌──────────────┐
│      Lead       │      │ LeadCampaign│
└─────────────────┘      └──────────────┘
```

---

## ✅ Next Steps

1. **Populate Test Data:**
   ```python
   user = User.objects.create_user('testuser', 'test@example.com', 'password')
   profile = user.profile
   profile.company_name = "Test Company"
   profile.save()
   ```

2. **Access Admin Panel:**
   - Go to `/admin/`
   - Login with superuser credentials
   - Manage all models

3. **Query Examples:**
   ```python
   # Get all users with company info
   UserProfile.objects.filter(company_name__isnull=False)
   
   # Get pending ICP submissions
   ICPSubmission.objects.filter(status='pending')
   
   # Get verified leads
   Lead.objects.filter(email_verified=True)
   ```

