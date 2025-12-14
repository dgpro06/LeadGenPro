# LeadGen Pro - AI-Powered Lead Generation Platform

A Django-based lead generation website that helps businesses find and connect with their ideal customers through AI-powered ICP analysis, Apollo.io integration, and automated email outreach.

## Features

- 🎯 **ICP Analysis**: Upload your Ideal Customer Profile and get intelligent keyword extraction
- 🔍 **Apollo.io Integration**: Automatically search and filter leads based on ICP criteria
- ✅ **Email Verification**: Verify email deliverability before outreach
- 📧 **Automated Outreach**: Send personalized cold emails based on lead preferences
- 📊 **CSV Export**: Download verified leads in CSV format
- 💼 **Lead Personalization**: Get leads with preferences pre-analyzed for targeted campaigns

## Current Status

✅ **Landing Page Complete** - Modern, responsive landing page with:
- Hero section with compelling headline
- Feature showcase
- How it works section (3-step process)
- Pricing plans (Starter, Professional, Enterprise)
- Call-to-action with sign up/sign in buttons
- Fully responsive mobile navigation

✅ **Authentication System Complete** - Full authentication frontend with:
- User login page with email/password
- User registration with multi-step form (Account Info, Company Info, Preferences)
- Password reset flow (request, email, confirm, complete)
- User dashboard with stats and quick actions
- ICP submission page (separate from landing page, requires authentication)
- Secure logout functionality
- Navigation links integrated with landing page

✅ **ICP Submission Page** - Dedicated page for authenticated users to submit their Ideal Customer Profile with:
- Company information form
- Detailed ICP description field
- Additional notes and preferences
- Clean, focused interface separate from landing page

✅ **Database Implementation Complete** - Full database structure for authentication and lead management:
- UserProfile model - Extended user information with company details
- ICPSubmission model - Stores ICP submissions with status tracking
- Lead model - Generated leads with email verification status
- LeadCampaign model - Email campaign tracking and analytics
- Auto-created user profiles via Django signals
- Admin interface for managing all data

## Tech Stack

- **Backend**: Django 5.2.7
- **Frontend**: HTML5, Tailwind CSS (CDN), Vanilla JavaScript
- **Database**: SQLite3
- **Styling**: Tailwind CSS with gradient designs

## Getting Started

### Prerequisites

- Python 3.10+
- Virtual environment (already set up)

### Running the Server

1. Start the Django development server:
   ```bash
   python manage.py runserver
   ```
   
   Or on Windows PowerShell:
   ```powershell
   venv\Scripts\python.exe manage.py runserver
   ```

2. Open your browser and navigate to:
   ```
   http://127.0.0.1:8000/
   ```

3. You should see the beautiful landing page!

4. Click "Sign Up" in the navigation to create an account

5. After registration, you'll be redirected to the dashboard at:
   ```
   http://127.0.0.1:8000/dashboard/
   ```

### Creating a Superuser

A superuser has already been created. You can create additional superusers:
```powershell
venv\Scripts\python.exe manage.py createsuperuser
```

Then access the admin panel at:
```
http://127.0.0.1:8000/admin/
Username: admin
Password: (you'll need to set this)
```

### Database Access

The database structure is implemented with these models:
- **UserProfile** - Extended user information (auto-created on registration)
- **ICPSubmission** - User's ICP submissions with status tracking
- **Lead** - Generated leads from ICP submissions
- **LeadCampaign** - Email campaign tracking and analytics

All data is stored in SQLite3 database (`db.sqlite3`).

For detailed database documentation, see: `DATABASE_IMPLEMENTATION.md`

## Project Structure

```
LeadGen/
├── templates/
│   ├── auth/
│   │   ├── login.html                    # Login page
│   │   ├── register.html                 # Registration multi-step form
│   │   ├── password_reset.html           # Password reset request
│   │   ├── password_reset_done.html      # Password reset email sent
│   │   ├── password_reset_confirm.html   # Password reset confirmation
│   │   ├── password_reset_complete.html  # Password reset success
│   │   ├── password_reset_email.html     # Email template
│   │   └── password_reset_subject.txt    # Email subject
│   ├── home.html                         # Main landing page
│   ├── dashboard.html                    # User dashboard (requires auth)
│   └── submit_icp.html                   # ICP submission page (requires auth)
├── LeadGen/
│   ├── settings.py        # Django settings with template & auth config
│   ├── urls.py            # URL routing (including auth URLs)
│   ├── views.py           # View functions (including auth views)
│   ├── models.py          # Database models (UserProfile, ICP, Leads)
│   ├── admin.py           # Admin interface configuration
│   └── __init__.py
├── manage.py
├── db.sqlite3             # SQLite database
└── README.md
```

## Authentication Features

### Available Pages
- **Login** (`/login/`) - Sign in with username/email and password
- **Register** (`/register/`) - Create new account with company information
- **Password Reset** (`/password-reset/`) - Request password reset email
- **Dashboard** (`/dashboard/`) - User dashboard with stats and actions (requires login)
- **Submit ICP** (`/submit-icp/`) - Submit your Ideal Customer Profile (requires login)
- **Logout** (`/logout/`) - Sign out from account

### Registration Form Fields
1. **Account Information**
   - First Name, Last Name
   - Username
   - Email Address
   - Password (with strength validation)
   - Password Confirmation

2. **Company Information**
   - Company Name
   - Company Size (1-10, 11-50, 51-200, 201-500, 501-1000, 1000+ employees)
   - Industry (Technology, Healthcare, Finance, etc.)
   - Company Website

3. **Preferences & Terms**
   - Goals checkboxes (Generate leads, Grow revenue, etc.)
   - Terms of Service agreement
   - Marketing email opt-in

## Next Steps

The landing page and authentication system are ready. To complete the full lead generation platform, you'll need to:

1. **Backend Integration**
   - Create Django models for ICP submissions
   - Link ICP data to user accounts
   - Implement Apollo.io API integration
   - Add email verification service
   - Build email sending functionality

2. **Form Processing**
   - Handle ICP form submissions in dashboard
   - Store ICP data linked to authenticated users
   - Implement file uploads if needed

3. **Lead Generation Logic**
   - Parse ICP input from user profiles
   - Extract keywords
   - Query Apollo.io with user-specific parameters
   - Verify emails
   - Generate CSV exports

4. **Email Campaigns**
   - Template system
   - Personalization engine based on lead data
   - Sending queue
   - Tracking and analytics per user

## Database Schema

The authentication system uses these database models:

### UserProfile
- Extends Django's User model with company information
- Auto-created when user registers
- Fields: company_name, company_size, industry, company_website, goals

### ICPSubmission
- Stores Ideal Customer Profile submissions
- Tracks status (pending, processing, completed, on_hold)
- Links to user and tracks generated/verified leads

### Lead
- Generated leads from ICP submissions
- Email verification status
- Lead status tracking (pending, contacted, responded, converted, lost)

### LeadCampaign
- Email campaign tracking
- Tracks sent, opened, clicked, replied, bounced status
- Timestamps for all interactions

## Notes

- The landing page uses Tailwind CSS via CDN (no build step required)
- All JavaScript is vanilla JavaScript (no framework)
- The design is fully responsive and modern
- The server is configured to find templates in the `templates/` directory
- Database: SQLite3 (`db.sqlite3`)
- All models have auto-created timestamps (created_at, updated_at)
- User profiles are automatically created via Django signals

## Support

For questions or issues, please contact the development team.

