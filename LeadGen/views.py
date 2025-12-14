from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.views import LoginView, PasswordResetView, PasswordResetDoneView, PasswordResetConfirmView, PasswordResetCompleteView
from django.utils import timezone
from django.conf import settings
from django.core.mail import EmailMessage
from django.template.loader import render_to_string
from django.http import JsonResponse, HttpResponse
from django.db.models import Q
from .models import ICPSubmission, Lead, LeadCampaign, CSVImport
from .services import fetch_leads_from_apollo
from .scraper import scrape_company_info, format_scraped_info, scrape_personal_bio, format_personal_bio
import logging
import json
import csv
import io
import re
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

def home(request):
    """Home page view"""
    return render(request, 'home.html')

class CustomLoginView(LoginView):
    """Custom login view"""
    template_name = 'auth/login.html'
    redirect_authenticated_user = True
    
    def form_invalid(self, form):
        messages.error(self.request, 'Invalid username or password. Please try again.')
        return super().form_invalid(form)

class CustomPasswordResetView(PasswordResetView):
    """Custom password reset view"""
    template_name = 'auth/password_reset.html'
    email_template_name = 'auth/password_reset_email.html'
    subject_template_name = 'auth/password_reset_subject.txt'
    
    def form_valid(self, form):
        messages.success(self.request, 'Check your email for instructions to reset your password.')
        return super().form_valid(form)

class CustomPasswordResetDoneView(PasswordResetDoneView):
    """Custom password reset done view"""
    template_name = 'auth/password_reset_done.html'

class CustomPasswordResetConfirmView(PasswordResetConfirmView):
    """Custom password reset confirm view"""
    template_name = 'auth/password_reset_confirm.html'
    
    def form_valid(self, form):
        messages.success(self.request, 'Your password has been successfully reset.')
        return super().form_valid(form)

@login_required
def dashboard(request):
    """User dashboard with real stats and recent activity"""
    # Get all user's leads through their ICP submissions and CSV imports
    user_leads = Lead.objects.filter(
        Q(icp_submission__user=request.user) | Q(csv_import__user=request.user)
    )
    
    # Calculate stats
    total_leads = user_leads.count()
    verified_leads = user_leads.filter(email_verified=True).count()
    sent_emails = LeadCampaign.objects.filter(user=request.user, status='sent').count()
    
    # Calculate response rate (replied / sent)
    replied_count = LeadCampaign.objects.filter(user=request.user, status='replied').count()
    response_rate = (replied_count / sent_emails * 100) if sent_emails > 0 else 0
    
    # Get recent ICP submissions (last 5)
    recent_submissions = ICPSubmission.objects.filter(user=request.user).order_by('-submitted_at')[:5]
    
    # Get recent CSV imports (last 5)
    recent_csv_imports = CSVImport.objects.filter(user=request.user).order_by('-created_at')[:5]
    
    context = {
        'total_leads': total_leads,
        'verified_leads': verified_leads,
        'sent_emails': sent_emails,
        'response_rate': round(response_rate, 1),
        'recent_submissions': recent_submissions,
        'recent_csv_imports': recent_csv_imports,
    }
    
    return render(request, 'dashboard.html', context)

@login_required
def submit_icp(request):
    """ICP submission page for authenticated users"""
    if request.method == 'POST':
        # Validate required fields
        your_name = request.POST.get('your_name', '').strip()
        email_address = request.POST.get('email_address', '').strip()
        company_name = request.POST.get('company_name', '').strip()
        company_size_search = request.POST.get('company_size_search', '').strip()
        location_search = request.POST.get('location_search', '').strip()
        category_search = request.POST.get('category_search', '').strip()
        job_type_search = request.POST.get('job_type_search', '').strip()
        
        # Get API key from settings
        apollo_api_key = getattr(settings, 'APOLLO_IO_API_KEY', '')
        
        # Log API key status for debugging
        if apollo_api_key:
            logger.info(f"Using Apollo.io API key: {apollo_api_key[:10]}...{apollo_api_key[-4:] if len(apollo_api_key) > 14 else '***'}")
        else:
            logger.error("Apollo.io API key is not set in settings!")
        
        # Validation
        errors = []
        if not your_name:
            errors.append('Your name is required')
        if not email_address:
            errors.append('Email address is required')
        if not company_name:
            errors.append('Company name is required')
        if not company_size_search:
            errors.append('Company size search parameter is required')
        if not location_search:
            errors.append('Location search parameter is required')
        if not category_search:
            errors.append('Industry category search parameter is required')
        if not job_type_search:
            errors.append('Job type search parameter is required')
        if not apollo_api_key:
            errors.append('Apollo.io API key is not configured. Please contact administrator to set up the API key.')
        
        if errors:
            for error in errors:
                messages.error(request, error)
            return render(request, 'submit_icp.html')
        
        try:
            
            # Create ICP submission
            icp_submission = ICPSubmission.objects.create(
                user=request.user,
                your_name=your_name,
                email_address=email_address,
                phone_number=request.POST.get('phone_number', ''),
                company_name=company_name,
                icp_file=request.FILES.get('icp_file'),
                icp_description=request.POST.get('icp_description', ''),
                # Apollo.io Search Parameters (Mandatory)
                company_size_search=company_size_search,
                location_search=location_search,
                category_search=category_search,
                job_type_search=job_type_search,
                additional_notes=request.POST.get('additional_notes', ''),
                follow_up_requested='follow_up' in request.POST,
                status='processing'
            )
            
            # Fetch leads from Apollo.io
            try:
                logger.info(f"Fetching leads from Apollo.io for user {request.user.username} with filters: "
                           f"job_type={job_type_search}, location={location_search}, "
                           f"category={category_search}, company_size={company_size_search}")
                
                leads_data = fetch_leads_from_apollo(
                    api_key=apollo_api_key,
                    job_type_search=job_type_search,
                    location_search=location_search,
                    category_search=category_search,
                    company_size_search=company_size_search,
                    max_results=50  # Adjust as needed
                )
                
                logger.info(f"Received {len(leads_data)} leads from Apollo.io")
                
                # Create Lead objects from Apollo.io results
                leads_created = 0
                verified_count = 0
                leads_with_email = 0
                
                if not leads_data:
                    logger.warning("No leads returned from Apollo.io")
                    messages.warning(
                        request, 
                        'No leads found matching your criteria. Try adjusting your search parameters.'
                    )
                    icp_submission.status = 'completed'
                    icp_submission.processed_at = timezone.now()
                    icp_submission.save()
                    return redirect('view_leads', icp_submission_id=icp_submission.id)
                
                for lead_data in leads_data:
                    # Create lead if we have at least first name or last name
                    # Store all leads, even if they don't have email yet
                    if lead_data.get('first_name') or lead_data.get('last_name'):
                        lead = Lead.objects.create(
                            icp_submission=icp_submission,
                            first_name=lead_data.get('first_name', ''),
                            last_name=lead_data.get('last_name', ''),
                            email=lead_data.get('email') or None,  # Store empty as None
                            linkedin_url=lead_data.get('linkedin_url') or None,
                            phone=lead_data.get('phone') or None,
                            job_title=lead_data.get('job_title', ''),
                            company_name=lead_data.get('company_name', ''),
                            company_website=lead_data.get('company_website') or None,
                            location=lead_data.get('location') or None,
                            additional_data=lead_data.get('additional_data', {})
                        )
                        leads_created += 1
                        
                        # Mark as verified if email exists (Apollo.io provides verified emails)
                        if lead_data.get('email'):
                            lead.email_verified = True
                            lead.email_verification_status = 'deliverable'
                            lead.save()
                            verified_count += 1
                            leads_with_email += 1
                        
                        logger.info(f"Created lead: {lead.first_name} {lead.last_name} - Email: {lead.email}")
                
                # Update ICP submission with results
                icp_submission.generated_leads = leads_created
                icp_submission.verified_leads = verified_count
                icp_submission.status = 'completed'
                icp_submission.processed_at = timezone.now()
                icp_submission.save()
                
                if leads_created > 0:
                    messages.success(
                        request, 
                        f'Successfully generated {leads_created} leads from Apollo.io! '
                        f'({leads_with_email} with verified emails)'
                    )
                else:
                    messages.warning(
                        request, 
                        'No leads were created. Please check your search criteria.'
                    )
                
                # Redirect to the newly created leads view
                return redirect('view_leads', icp_submission_id=icp_submission.id)
                
            except ValueError as e:
                # API error - log full details
                error_msg = str(e)
                logger.error(f"Apollo.io API error for user {request.user.username}: {error_msg}")
                logger.error(f"Full error details: {e}", exc_info=True)
                
                icp_submission.status = 'on_hold'
                icp_submission.save()
                messages.error(request, f'Apollo.io API Error: {error_msg}')
                return redirect('dashboard')
                
            except Exception as e:
                # Unexpected error - log full traceback
                logger.error(f"Unexpected error fetching leads for user {request.user.username}: {e}", exc_info=True)
                
                icp_submission.status = 'on_hold'
                icp_submission.save()
                messages.error(request, f'An error occurred while fetching leads: {str(e)}. Please check the logs for details.')
                return redirect('dashboard')
        
        except Exception as e:
            messages.error(request, f'An error occurred while processing your submission: {str(e)}')
            logger.error(f"Error processing ICP submission for user {request.user.username}: {e}")
            return render(request, 'submit_icp.html')
    
    return render(request, 'submit_icp.html')

def signup(request):
    """User registration view"""
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            # Create user with additional fields
            user = form.save(commit=False)
            
            # Set additional user fields
            user.first_name = request.POST.get('first_name', '')
            user.last_name = request.POST.get('last_name', '')
            user.email = request.POST.get('email', '')
            user.save()
            
            # Save additional profile information
            profile = user.profile
            profile.company_name = request.POST.get('company_name', '')
            profile.company_size = request.POST.get('company_size', '')
            profile.industry = request.POST.get('industry', '')
            profile.company_website = request.POST.get('website', '')
            profile.receive_marketing_emails = 'marketing' in request.POST
            
            # Save goals
            goals = request.POST.getlist('goals')
            profile.goals = goals
            profile.save()
            
            login(request, user)
            messages.success(request, 'Account created successfully!')
            return redirect('dashboard')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = UserCreationForm()
    
    return render(request, 'auth/register.html', {'form': form})

@login_required
def view_leads(request, icp_submission_id):
    """View leads generated from an ICP submission"""
    # Get the ICP submission and verify it belongs to the user
    icp_submission = get_object_or_404(ICPSubmission, id=icp_submission_id, user=request.user)
    
    # Get all leads for this submission
    leads = Lead.objects.filter(icp_submission=icp_submission).order_by('-created_at')
    
    context = {
        'icp_submission': icp_submission,
        'submitted_by': icp_submission.user,  # User who submitted the ICP
        'leads': leads,
        'leads_count': leads.count(),
        'verified_count': leads.filter(email_verified=True).count(),
        'leads_with_email': leads.exclude(email__isnull=True).exclude(email='').count(),
        'leads_with_linkedin': leads.exclude(linkedin_url__isnull=True).exclude(linkedin_url='').count()
    }
    
    return render(request, 'view_leads.html', context)

@login_required
def send_email_to_lead(request, lead_id):
    """Email composition page and send email to a single lead"""
    # Verify user owns the lead
    lead = get_object_or_404(Lead, id=lead_id)
    
    # Check if user owns the lead through ICP submission
    if lead.icp_submission.user != request.user:
        messages.error(request, 'You do not have permission to send emails to this lead.')
        return redirect('dashboard')
    
    # Check if lead has an email
    if not lead.email:
        messages.error(request, 'This lead does not have an email address.')
        return redirect('view_leads', icp_submission_id=lead.icp_submission.id)
    
    if request.method == 'POST':
        subject = request.POST.get('subject', '').strip()
        email_body = request.POST.get('email_body', '').strip()
        
        # Validation
        if not subject:
            messages.error(request, 'Email subject is required.')
            return render(request, 'send_email.html', {'lead': lead})
        
        if not email_body:
            messages.error(request, 'Email body is required.')
            return render(request, 'send_email.html', {'lead': lead})
        
        try:
            # Get sender information
            sender_name = lead.icp_submission.your_name or request.user.get_full_name() or request.user.username
            sender_email = lead.icp_submission.email_address or request.user.email
            
            # Render email template
            context = {
                'recipient_name': f'{lead.first_name} {lead.last_name}',
                'recipient_company': lead.company_name,
                'sender_name': sender_name,
                'email_body': email_body,
                'lead': lead,
            }
            
            # Send email
            email_message = EmailMessage(
                subject=subject,
                body=render_to_string('emails/cold_outreach.html', context),
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[lead.email],
                reply_to=[sender_email] if sender_email else None,
            )
            email_message.content_subtype = 'html'
            email_message.send()
            
            # Create campaign record
            campaign = LeadCampaign.objects.create(
                user=request.user,
                lead=lead,
                subject=subject,
                email_body=email_body,
                template_type='cold_outreach',
                status='sent',
                sent_at=timezone.now()
            )
            
            # Update lead status
            lead.lead_status = 'contacted'
            lead.save()
            
            messages.success(request, f'Email successfully sent to {lead.first_name} {lead.last_name}!')
            return redirect('view_leads', icp_submission_id=lead.icp_submission.id)
            
        except Exception as e:
            logger.error(f"Error sending email to lead {lead_id}: {e}")
            messages.error(request, f'An error occurred while sending the email: {str(e)}')
    
    # Default subject and body
    default_subject = f'Quick introduction - {lead.icp_submission.company_name}'
    default_body = f"""Hi {lead.first_name},

I hope this email finds you well. I came across your profile and noticed your role at {lead.company_name}.

I'd love to connect and see if there might be a mutual opportunity for collaboration.

Best regards,
{lead.icp_submission.your_name or request.user.get_full_name() or request.user.username}"""
    
    context = {
        'lead': lead,
        'default_subject': default_subject,
        'default_body': default_body,
    }
    
    return render(request, 'send_email.html', context)

@login_required
def send_bulk_emails(request):
    """Send emails to multiple leads at once"""
    if request.method == 'POST':
        try:
            # Get lead IDs from POST data
            lead_ids_json = request.POST.get('lead_ids', '[]')
            lead_ids = json.loads(lead_ids_json)
            
            if not lead_ids:
                messages.error(request, 'No leads selected.')
                return redirect(request.META.get('HTTP_REFERER', 'dashboard'))
            
            subject = request.POST.get('subject', '').strip()
            email_body = request.POST.get('email_body', '').strip()
            
            # Validation
            if not subject:
                messages.error(request, 'Email subject is required.')
                return redirect(request.META.get('HTTP_REFERER', 'dashboard'))
            
            if not email_body:
                messages.error(request, 'Email body is required.')
                return redirect(request.META.get('HTTP_REFERER', 'dashboard'))
            
            # Get leads and verify ownership
            leads = Lead.objects.filter(id__in=lead_ids, icp_submission__user=request.user)
            
            # Filter leads with email addresses
            leads_with_email = leads.exclude(email__isnull=True).exclude(email='')
            
            if not leads_with_email.exists():
                messages.error(request, 'None of the selected leads have email addresses.')
                return redirect(request.META.get('HTTP_REFERER', 'dashboard'))
            
            # Get sender information from first lead's ICP submission
            first_lead = leads_with_email.first()
            sender_name = first_lead.icp_submission.your_name or request.user.get_full_name() or request.user.username
            sender_email = first_lead.icp_submission.email_address or request.user.email
            
            sent_count = 0
            failed_count = 0
            
            # Send emails to each lead
            for lead in leads_with_email:
                try:
                    context = {
                        'recipient_name': f'{lead.first_name} {lead.last_name}',
                        'recipient_company': lead.company_name,
                        'sender_name': sender_name,
                        'email_body': email_body,
                        'lead': lead,
                    }
                    
                    email_message = EmailMessage(
                        subject=subject,
                        body=render_to_string('emails/cold_outreach.html', context),
                        from_email=settings.DEFAULT_FROM_EMAIL,
                        to=[lead.email],
                        reply_to=[sender_email] if sender_email else None,
                    )
                    email_message.content_subtype = 'html'
                    email_message.send()
                    
                    # Create campaign record
                    LeadCampaign.objects.create(
                        user=request.user,
                        lead=lead,
                        subject=subject,
                        email_body=email_body,
                        template_type='cold_outreach',
                        status='sent',
                        sent_at=timezone.now()
                    )
                    
                    # Update lead status
                    lead.lead_status = 'contacted'
                    lead.save()
                    
                    sent_count += 1
                    
                except Exception as e:
                    logger.error(f"Error sending email to lead {lead.id}: {e}")
                    failed_count += 1
            
            if sent_count > 0:
                messages.success(request, f'Successfully sent {sent_count} email(s)!')
            if failed_count > 0:
                messages.warning(request, f'{failed_count} email(s) failed to send.')
            
            # Redirect back to the leads page if we have the ICP submission ID
            icp_submission_id = request.POST.get('icp_submission_id')
            if icp_submission_id:
                return redirect('view_leads', icp_submission_id=icp_submission_id)
            else:
                return redirect('dashboard')
                
        except json.JSONDecodeError:
            messages.error(request, 'Invalid lead selection data.')
            return redirect('dashboard')
        except Exception as e:
            logger.error(f"Error in send_bulk_emails: {e}")
            messages.error(request, f'An error occurred while sending emails: {str(e)}')
            return redirect('dashboard')
    
    # If GET request, redirect to dashboard
    return redirect('dashboard')


@login_required
def upload_csv(request):
    """Upload and process CSV file with potential clients"""
    if request.method == 'POST':
        if 'csv_file' not in request.FILES:
            messages.error(request, 'Please select a CSV file to upload.')
            return render(request, 'upload_csv.html')
        
        csv_file = request.FILES['csv_file']
        
        # Validate file extension
        if not csv_file.name.endswith('.csv'):
            messages.error(request, 'Please upload a CSV file (.csv extension).')
            return render(request, 'upload_csv.html')
        
        csv_import = None
        try:
            # Read file content FIRST before saving (file object gets consumed)
            # Try multiple encodings to handle different file formats
            file_content_bytes = csv_file.read()
            file_content = None
            
            if not file_content_bytes:
                raise ValueError('CSV file is empty.')
            
            # Try different encodings
            encodings = ['utf-8', 'utf-8-sig', 'latin-1', 'iso-8859-1', 'cp1252']
            for encoding in encodings:
                try:
                    file_content = file_content_bytes.decode(encoding)
                    logger.info(f"Successfully decoded CSV file with encoding: {encoding}")
                    break
                except UnicodeDecodeError:
                    continue
            
            if file_content is None:
                raise ValueError('Could not decode CSV file. Please ensure the file is in UTF-8, Latin-1, or Windows-1252 encoding.')
            
            # Create a new file-like object for saving (Django needs this)
            from django.core.files.base import ContentFile
            csv_file_for_save = ContentFile(file_content_bytes)
            csv_file_for_save.name = csv_file.name
            
            # Create CSVImport record
            csv_import = CSVImport.objects.create(
                user=request.user,
                csv_file=csv_file_for_save,
                filename=csv_file.name,
                status='processing'
            )
            
            logger.info(f"Processing CSV file: {csv_file.name}, File size: {len(file_content)} chars")
            
            # Clean up file content - remove BOM and normalize line endings
            file_content = file_content.lstrip('\ufeff')  # Remove BOM if present
            file_content = file_content.replace('\r\n', '\n').replace('\r', '\n')  # Normalize line endings
            
            # Parse CSV content
            csv_reader = csv.DictReader(io.StringIO(file_content))
            
            # Test if we can read at least the headers
            if csv_reader.fieldnames is None:
                raise ValueError('Could not read CSV headers. The file may be corrupted or not in CSV format.')
            
            # Common column name variations
            email_columns = ['email', 'e-mail', 'email_address', 'email address', 'e_mail', 'e mail', 'emailaddress']
            website_columns = ['website', 'company_website', 'company website', 'url', 'website_url', 'website url', 'company_url', 'company url', 'web', 'site']
            name_columns = ['name', 'full_name', 'full name', 'contact_name', 'contact name', 'client_name', 'client name', 'contact', 'person']
            company_columns = ['company', 'company_name', 'company name', 'organization', 'org', 'business', 'organisation']
            
            # Get headers
            headers = csv_reader.fieldnames
            logger.info(f"CSV headers found: {headers}")
            
            if not headers:
                raise ValueError('CSV file appears to be empty or has no headers.')
            
            # Normalize headers (lowercase, strip spaces, remove special chars)
            normalized_headers = {}
            for h in headers:
                if h:
                    normalized_key = h.lower().strip().replace('_', ' ').replace('-', ' ')
                    normalized_headers[normalized_key] = h
            
            logger.info(f"Normalized headers: {list(normalized_headers.keys())}")
            
            email_col = None
            website_col = None
            name_col = None
            company_col = None
            
            # Find email column - check exact matches first, then partial matches
            for col in email_columns:
                if col in normalized_headers:
                    email_col = normalized_headers[col]
                    logger.info(f"Found email column (exact match): {email_col}")
                    break
            
            # If no exact match, look for partial matches
            if not email_col:
                for norm_key in normalized_headers.keys():
                    if 'email' in norm_key:
                        email_col = normalized_headers[norm_key]
                        logger.info(f"Found email column (partial match): {email_col}")
                        break
            
            # Find website column
            for col in website_columns:
                if col in normalized_headers:
                    website_col = normalized_headers[col]
                    logger.info(f"Found website column (exact match): {website_col}")
                    break
            
            if not website_col:
                for norm_key in normalized_headers.keys():
                    if any(term in norm_key for term in ['website', 'url', 'web', 'site']):
                        website_col = normalized_headers[norm_key]
                        logger.info(f"Found website column (partial match): {website_col}")
                        break
            
            # Find name column
            for col in name_columns:
                if col in normalized_headers:
                    name_col = normalized_headers[col]
                    logger.info(f"Found name column (exact match): {name_col}")
                    break
            
            if not name_col:
                for norm_key in normalized_headers.keys():
                    if any(term in norm_key for term in ['name', 'contact', 'person']):
                        name_col = normalized_headers[norm_key]
                        logger.info(f"Found name column (partial match): {name_col}")
                        break
            
            # Find company column
            for col in company_columns:
                if col in normalized_headers:
                    company_col = normalized_headers[col]
                    logger.info(f"Found company column (exact match): {company_col}")
                    break
            
            if not company_col:
                for norm_key in normalized_headers.keys():
                    if any(term in norm_key for term in ['company', 'organization', 'organisation', 'org', 'business']):
                        company_col = normalized_headers[norm_key]
                        logger.info(f"Found company column (partial match): {company_col}")
                        break
            
            if not email_col:
                available_cols = ', '.join(headers) if headers else 'none'
                normalized_cols = ', '.join(normalized_headers.keys()) if normalized_headers else 'none'
                raise ValueError(
                    f'Could not find an email column in the CSV.\n'
                    f'Original columns: {available_cols}\n'
                    f'Normalized columns: {normalized_cols}\n'
                    f'Please ensure your CSV has a column named "email", "e-mail", "email_address", or similar.'
                )
            
            # Process rows
            imported_count = 0
            skipped_count = 0
            total_rows = 0
            row_mapping = {}  # Map CSV row data to lead for better export matching
            
            # Create new reader for processing (reset to beginning)
            csv_reader = csv.DictReader(io.StringIO(file_content))
            
            logger.info(f"Starting to process rows. Email column: {email_col}, Website column: {website_col}, Name column: {name_col}, Company column: {company_col}")
            
            for row_num, row in enumerate(csv_reader, start=2):  # Start at 2 because row 1 is header
                total_rows += 1
                
                try:
                    # Extract email
                    email = (row.get(email_col, '') or '').strip()
                    
                    # Skip completely empty rows
                    if not email and not any(v.strip() if v else False for v in row.values()):
                        continue
                    
                    # Validate email format
                    email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
                    if not email or not re.match(email_pattern, email):
                        logger.debug(f"Row {row_num}: Invalid email format: {email}")
                        skipped_count += 1
                        # Still create a mapping entry for this row (even without valid email)
                        # Store row data for export matching
                        row_data_key = f"row_{row_num}"
                        row_mapping[row_data_key] = {
                            'email': email,
                            'name': (row.get(name_col, '') or '').strip() if name_col else '',
                            'company': (row.get(company_col, '') or '').strip() if company_col else '',
                            'website': (row.get(website_col, '') or '').strip() if website_col else '',
                        }
                        continue
                    
                    # Extract website
                    website = (row.get(website_col, '') or '').strip() if website_col else ''
                    
                    # Normalize website URL
                    if website:
                        # Remove common prefixes that might cause issues
                        website = website.replace('www.', '')
                        if not website.startswith(('http://', 'https://')):
                            website = 'https://' + website
                        # Validate URL
                        try:
                            parsed = urlparse(website)
                            if not parsed.netloc:
                                website = ''
                        except Exception as e:
                            logger.debug(f"Row {row_num}: Invalid URL: {website}, Error: {e}")
                            website = ''
                    
                    # Extract name (split into first and last if needed)
                    name = (row.get(name_col, '') or '').strip() if name_col else ''
                    first_name = ''
                    last_name = ''
                    if name:
                        name_parts = name.split(maxsplit=1)
                        first_name = name_parts[0] if len(name_parts) > 0 else ''
                        last_name = name_parts[1] if len(name_parts) > 1 else ''
                    
                    # Extract company
                    company = (row.get(company_col, '') or '').strip() if company_col else ''
                    
                    # Create lead
                    lead = Lead.objects.create(
                        csv_import=csv_import,
                        email=email,
                        company_website=website if website else None,
                        first_name=first_name if first_name else None,
                        last_name=last_name if last_name else None,
                        company_name=company if company else None,
                        email_verified=False,
                        email_verification_status='pending'
                    )
                    
                    imported_count += 1
                    
                    # Store mapping for this row
                    row_data_key = f"row_{row_num}"
                    row_mapping[row_data_key] = {
                        'lead_id': lead.id,
                        'email': email,
                        'name': name,
                        'company': company,
                        'website': website,
                    }
                    
                    logger.debug(f"Row {row_num}: Imported lead {lead.id} - {email}")
                    
                except Exception as e:
                    logger.error(f"Error processing row {row_num}: {e}", exc_info=True)
                    skipped_count += 1
                    continue
            
            # Save row mapping to CSVImport for export matching
            csv_import.row_to_lead_mapping = row_mapping
            csv_import.save()
            
            logger.info(f"CSV processing completed. Total rows: {total_rows}, Imported: {imported_count}, Skipped: {skipped_count}")
            
            # Update CSV import record
            csv_import.total_rows = total_rows
            csv_import.imported_leads = imported_count
            csv_import.skipped_rows = skipped_count
            csv_import.status = 'completed'
            csv_import.processed_at = timezone.now()
            csv_import.save()
            
            if imported_count > 0:
                messages.success(
                    request, 
                    f'Successfully imported {imported_count} leads from CSV! '
                    f'({skipped_count} rows skipped)'
                )
            else:
                messages.warning(
                    request,
                    f'No leads were imported. {skipped_count} rows were skipped. Please check your CSV format and ensure it contains valid email addresses.'
                )
            
            return redirect('view_csv_leads', csv_import_id=csv_import.id)
            
        except ValueError as e:
            error_msg = str(e)
            logger.error(f"ValueError processing CSV for user {request.user.username}: {error_msg}")
            if 'csv_import' in locals():
                csv_import.status = 'failed'
                csv_import.error_message = error_msg
                csv_import.save()
            messages.error(request, f'Error processing CSV: {error_msg}')
            return render(request, 'upload_csv.html')
        except Exception as e:
            error_msg = str(e)
            logger.error(f"Error processing CSV for user {request.user.username}: {error_msg}", exc_info=True)
            if 'csv_import' in locals():
                csv_import.status = 'failed'
                csv_import.error_message = error_msg
                csv_import.save()
            messages.error(request, f'An error occurred while processing the CSV file: {error_msg}. Please check the file format and try again.')
            return render(request, 'upload_csv.html')
    
    return render(request, 'upload_csv.html')


@login_required
def view_csv_leads(request, csv_import_id):
    """View leads extracted from CSV import"""
    csv_import = get_object_or_404(CSVImport, id=csv_import_id, user=request.user)
    
    # Get all leads for this CSV import
    leads = Lead.objects.filter(csv_import=csv_import).order_by('-created_at')
    
    context = {
        'csv_import': csv_import,
        'leads': leads,
        'leads_count': leads.count(),
        'leads_with_email': leads.exclude(email__isnull=True).exclude(email='').count(),
        'leads_with_website': leads.exclude(company_website__isnull=True).exclude(company_website='').count(),
    }
    
    return render(request, 'view_csv_leads.html', context)


@login_required
def get_lead_note(request, lead_id):
    """Get notes for a lead (AJAX endpoint)"""
    if request.method != 'GET':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    lead = get_object_or_404(Lead, id=lead_id)
    
    # Verify ownership - check if user owns the lead through CSV import or ICP submission
    if lead.csv_import and lead.csv_import.user != request.user:
        return JsonResponse({'error': 'Permission denied'}, status=403)
    if lead.icp_submission and lead.icp_submission.user != request.user:
        return JsonResponse({'error': 'Permission denied'}, status=403)
    
    # Check if scraping is requested
    scrape = request.GET.get('scrape', 'false').lower() == 'true'
    scraped_info = None
    scraped_info_parts = []
    
    if scrape:
        try:
            # Scrape company description and personal bio SEPARATELY with proper spacing
            company_info = None
            personal_bio = None
            
            # 1. Scrape company information from company website
            if lead.company_website:
                try:
                    logger.info(f"Scraping company website for lead {lead_id}: {lead.company_website}")
                    company_data = scrape_company_info(lead.company_website)
                    if company_data and not company_data.get('error'):
                        company_info = format_scraped_info(company_data)
                        scraped_info_parts.append("=== COMPANY INFORMATION ===")
                        scraped_info_parts.append(company_info)
                        logger.info(f"Successfully scraped company info for lead {lead_id}")
                    else:
                        error_msg = company_data.get('error', 'Unknown error') if company_data else 'No data returned'
                        logger.warning(f"Company scraping returned error for lead {lead_id}: {error_msg}")
                        scraped_info_parts.append("=== COMPANY INFORMATION ===")
                        scraped_info_parts.append(f"Error: {error_msg}")
                except Exception as e:
                    logger.error(f"Exception scraping company website for lead {lead_id}: {e}", exc_info=True)
                    scraped_info_parts.append("=== COMPANY INFORMATION ===")
                    scraped_info_parts.append(f"Error scraping company website: {str(e)}")
            
            # 2. Scrape personal bio SEPARATELY from LinkedIn URL or company website
            # Personal bio should be scraped independently with proper spacing
            personal_bio_scraped = False
            url_for_personal_bio = None
            
            # First try LinkedIn URL if available
            if lead.linkedin_url:
                url_for_personal_bio = lead.linkedin_url
                logger.info(f"Attempting to scrape personal bio for lead {lead_id} from LinkedIn: {lead.linkedin_url}")
            # If no LinkedIn URL, try company website as fallback
            elif lead.company_website:
                url_for_personal_bio = lead.company_website
                # Get person's name from lead data
                person_name = None
                if lead.first_name or lead.last_name:
                    person_name = f"{lead.first_name or ''} {lead.last_name or ''}".strip()
                logger.info(f"No LinkedIn URL available. Attempting to scrape personal bio for lead {lead_id} from company website: {lead.company_website}")
                if person_name:
                    logger.info(f"Searching for person '{person_name}' on company website")
            
            if url_for_personal_bio:
                try:
                    # Get person's name for targeted search on company website
                    person_name = None
                    if not lead.linkedin_url and lead.company_website:  # Only use name for company website scraping
                        if lead.first_name or lead.last_name:
                            person_name = f"{lead.first_name or ''} {lead.last_name or ''}".strip()
                    
                    personal_data = scrape_personal_bio(url_for_personal_bio, person_name=person_name)
                    
                    # Check if we got any useful data (even if there's an error, we might have some data)
                    if personal_data:
                        error = personal_data.get('error')
                        has_bio = personal_data.get('bio')
                        has_name = personal_data.get('name')
                        has_title = personal_data.get('title')
                        
                        # If we have any useful data, format it
                        if has_bio or has_name or has_title:
                            personal_bio = format_personal_bio(personal_data)
                            # Add proper spacing before personal bio section
                            if scraped_info_parts:
                                scraped_info_parts.append("")  # Empty line for spacing
                            scraped_info_parts.append("=== PERSONAL BIO ===")
                            scraped_info_parts.append(personal_bio)
                            personal_bio_scraped = True
                            source = "LinkedIn" if lead.linkedin_url else "company website"
                            logger.info(f"Successfully scraped personal bio for lead {lead_id} from {source}")
                        elif error:
                            logger.warning(f"Personal bio scraping failed for lead {lead_id}: {error}")
                            if scraped_info_parts:
                                scraped_info_parts.append("")  # Empty line for spacing
                            scraped_info_parts.append("=== PERSONAL BIO ===")
                            error_note = ""
                            if lead.linkedin_url:
                                error_note = "\n\nNote: LinkedIn often requires authentication and may block automated scraping."
                            scraped_info_parts.append(f"Error: {error}{error_note}")
                        else:
                            logger.warning(f"No personal bio data found for lead {lead_id}")
                            if scraped_info_parts:
                                scraped_info_parts.append("")  # Empty line for spacing
                            scraped_info_parts.append("=== PERSONAL BIO ===")
                            source = "LinkedIn profile" if lead.linkedin_url else "company website"
                            scraped_info_parts.append(f"No personal bio information found on {source}.")
                    else:
                        logger.warning(f"No data returned from personal bio scraping for lead {lead_id}")
                        if scraped_info_parts:
                            scraped_info_parts.append("")  # Empty line for spacing
                        scraped_info_parts.append("=== PERSONAL BIO ===")
                        source = "LinkedIn" if lead.linkedin_url else "company website"
                        scraped_info_parts.append(f"Unable to scrape personal bio from {source}.")
                        
                except Exception as e:
                    logger.error(f"Exception scraping personal bio for lead {lead_id}: {e}", exc_info=True)
                    if scraped_info_parts:
                        scraped_info_parts.append("")  # Empty line for spacing
                    scraped_info_parts.append("=== PERSONAL BIO ===")
                    error_note = ""
                    if lead.linkedin_url:
                        error_note = "\n\nNote: LinkedIn often requires authentication and may block automated scraping."
                    scraped_info_parts.append(f"Error scraping personal bio: {str(e)}{error_note}")
            else:
                logger.info(f"No LinkedIn URL or company website available for lead {lead_id} to scrape personal bio")
                if scraped_info_parts:
                    scraped_info_parts.append("")  # Empty line for spacing
                scraped_info_parts.append("=== PERSONAL BIO ===")
                scraped_info_parts.append("No LinkedIn URL or company website available for this lead.")
            
            # Combine all scraped information with proper spacing
            if scraped_info_parts:
                scraped_info = "\n".join(scraped_info_parts)
                
                # If there are existing notes, append scraped info with spacing
                if lead.notes:
                    scraped_info = f"{lead.notes}\n\n--- SCRAPED INFORMATION ---\n\n{scraped_info}"
            else:
                scraped_info = "No URLs available for scraping (company website or LinkedIn)."
                if lead.notes:
                    scraped_info = f"{lead.notes}\n\n{scraped_info}"
                    
        except Exception as e:
            logger.error(f"Error scraping for lead {lead_id}: {e}", exc_info=True)
            scraped_info = f"Error scraping: {str(e)}\n\nPlease add notes manually."
            if lead.notes:
                scraped_info = f"{lead.notes}\n\n{scraped_info}"
    
    return JsonResponse({
        'success': True,
        'notes': scraped_info if scraped_info else (lead.notes or ''),
        'scraped': scrape and scraped_info is not None
    })


@login_required
def update_lead_note(request, lead_id):
    """Update notes for a lead (AJAX endpoint)"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    lead = get_object_or_404(Lead, id=lead_id)
    
    # Verify ownership - check if user owns the lead through CSV import or ICP submission
    if lead.csv_import and lead.csv_import.user != request.user:
        return JsonResponse({'error': 'Permission denied'}, status=403)
    if lead.icp_submission and lead.icp_submission.user != request.user:
        return JsonResponse({'error': 'Permission denied'}, status=403)
    
    try:
        data = json.loads(request.body)
        notes = data.get('notes', '').strip()
        
        lead.notes = notes
        lead.save()
        
        return JsonResponse({'success': True, 'message': 'Notes updated successfully'})
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
        logger.error(f"Error updating notes for lead {lead_id}: {e}")
        return JsonResponse({'error': 'An error occurred while updating notes'}, status=500)


@login_required
def export_csv_with_notes(request, csv_import_id):
    """Export CSV file with notes added as a new column"""
    csv_import = get_object_or_404(CSVImport, id=csv_import_id, user=request.user)
    
    try:
        # Get all leads for this CSV import
        leads = Lead.objects.filter(csv_import=csv_import)
        
        logger.info(f"Exporting CSV: Found {leads.count()} leads for CSV import {csv_import_id}")
        
        # Create multiple mapping dictionaries for flexible matching
        email_to_notes = {}
        name_to_notes = {}  # For matching by name + company
        lead_id_to_notes = {}  # Direct lead ID mapping (most reliable)
        
        for lead in leads:
            # Map by email (normalized) - handle multiple variations
            if lead.email:
                normalized_email = lead.email.lower().strip()
                email_to_notes[normalized_email] = lead.notes or ''
                # Also store without dots and plus signs for better matching
                email_simple = normalized_email.replace('.', '').replace('+', '')
                if email_simple != normalized_email:
                    email_to_notes[email_simple] = lead.notes or ''
                logger.debug(f"Mapping email {normalized_email} to lead {lead.id}")
            
            # Map by company name (important for cases like "nagad") - PRIORITY
            if lead.company_name:
                company_normalized = lead.company_name.strip().lower()
                # Store company-to-notes mapping (always update to get latest notes)
                name_to_notes[company_normalized] = lead.notes or ''
                # Also store as "||company" format for name+company matching
                company_key = f"||{company_normalized}"
                name_to_notes[company_key] = lead.notes or ''
                # Store clean version (remove extra spaces)
                company_clean = ' '.join(company_normalized.split())
                if company_clean != company_normalized:
                    name_to_notes[company_clean] = lead.notes or ''
                logger.info(f"Mapped company '{company_normalized}' to notes (has notes: {bool(lead.notes)})")
            
            # Map by name + company (for cases where email doesn't match)
            if lead.first_name or lead.last_name:
                full_name = f"{lead.first_name or ''} {lead.last_name or ''}".strip().lower()
                company = (lead.company_name or '').strip().lower()
                if full_name and company:
                    name_key = f"{full_name}||{company}"
                    if name_key not in name_to_notes:
                        name_to_notes[name_key] = lead.notes or ''
                elif full_name:
                    # Store name-only mapping
                    if full_name not in name_to_notes:
                        name_to_notes[full_name] = lead.notes or ''
            
            # Direct lead ID mapping (most reliable - use this as fallback)
            lead_id_to_notes[lead.id] = lead.notes or ''
            
            # Also create a mapping by website (if available)
            if lead.company_website:
                website_normalized = lead.company_website.lower().strip().replace('http://', '').replace('https://', '').replace('www.', '')
                if website_normalized not in name_to_notes:
                    name_to_notes[f"website:{website_normalized}"] = lead.notes or ''
        
        logger.info(f"Created mappings: {len(email_to_notes)} email mappings, {len(name_to_notes)} name mappings")
        
        # Read the original CSV file
        if not csv_import.csv_file:
            messages.error(request, 'Original CSV file not found.')
            return redirect('view_csv_leads', csv_import_id=csv_import_id)
        
        # Read the original CSV with encoding detection
        csv_import.csv_file.open('rb')
        file_content_bytes = csv_import.csv_file.read()
        csv_import.csv_file.close()
        
        # Try different encodings
        file_content = None
        encodings = ['utf-8', 'utf-8-sig', 'latin-1', 'iso-8859-1', 'cp1252']
        for encoding in encodings:
            try:
                file_content = file_content_bytes.decode(encoding)
                logger.info(f"Successfully decoded CSV file with encoding: {encoding}")
                break
            except UnicodeDecodeError:
                continue
        
        if file_content is None:
            messages.error(request, 'Could not decode CSV file. Please ensure the file is in a supported encoding.')
            return redirect('view_csv_leads', csv_import_id=csv_import_id)
        
        # Clean up file content
        file_content = file_content.lstrip('\ufeff')
        file_content = file_content.replace('\r\n', '\n').replace('\r', '\n')
        
        # Parse the original CSV
        csv_reader = csv.DictReader(io.StringIO(file_content))
        original_headers = csv_reader.fieldnames
        
        if not original_headers:
            messages.error(request, 'Could not read CSV headers.')
            return redirect('view_csv_leads', csv_import_id=csv_import_id)
        
        logger.info(f"CSV headers: {original_headers}")
        
        # Create new headers with "note" column
        new_headers = list(original_headers)
        if 'note' not in new_headers:
            new_headers.append('note')
        
        # Create response with CSV content (UTF-8 with BOM for Excel compatibility)
        response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
        safe_filename = csv_import.filename.replace('.csv', '_with_notes.csv')
        response['Content-Disposition'] = f'attachment; filename="{safe_filename}"'
        
        # Write CSV with proper encoding handling
        writer = csv.DictWriter(response, fieldnames=new_headers, quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        
        # Find columns in original CSV
        email_col = None
        name_col = None
        company_col = None
        
        email_columns = ['email', 'e-mail', 'email_address', 'email address', 'e_mail', 'e mail', 'emailaddress']
        name_columns = ['name', 'full_name', 'full name', 'contact_name', 'contact name', 'client_name', 'client name', 'contact', 'person']
        company_columns = ['company', 'company_name', 'company name', 'organization', 'org', 'business', 'organisation']
        
        normalized_headers = {}
        for h in original_headers:
            if h:
                normalized_key = h.lower().strip().replace('_', ' ').replace('-', ' ')
                normalized_headers[normalized_key] = h
        
        # Find email column
        for col in email_columns:
            if col in normalized_headers:
                email_col = normalized_headers[col]
                break
        if not email_col:
            for norm_key in normalized_headers.keys():
                if 'email' in norm_key:
                    email_col = normalized_headers[norm_key]
                    break
        
        # Find name column
        for col in name_columns:
            if col in normalized_headers:
                name_col = normalized_headers[col]
                break
        if not name_col:
            for norm_key in normalized_headers.keys():
                if any(term in norm_key for term in ['name', 'contact', 'person']):
                    name_col = normalized_headers[norm_key]
                    break
        
        # Find company column
        for col in company_columns:
            if col in normalized_headers:
                company_col = normalized_headers[col]
                break
        if not company_col:
            for norm_key in normalized_headers.keys():
                if any(term in norm_key for term in ['company', 'organization', 'organisation', 'org', 'business']):
                    company_col = normalized_headers[norm_key]
                    break
        
        logger.info(f"Found columns: email={email_col}, name={name_col}, company={company_col}")
        
        # Reset file pointer and read rows
        csv_reader = csv.DictReader(io.StringIO(file_content))
        
        rows_written = 0
        notes_added = 0
        unmatched_rows = []
        
        # Get row mapping from CSVImport if available (for exact row-to-lead matching)
        row_mapping = csv_import.row_to_lead_mapping or {}
        
        # Create a reverse mapping: CSV row data -> lead ID -> notes
        csv_row_to_lead_id = {}
        for row_key, mapping_data in row_mapping.items():
            if 'lead_id' in mapping_data:
                lead_id = mapping_data['lead_id']
                if lead_id in lead_id_to_notes:
                    # Create a unique key from the row data
                    row_email = (mapping_data.get('email', '') or '').strip().lower()
                    row_company = (mapping_data.get('company', '') or '').strip().lower()
                    row_name = (mapping_data.get('name', '') or '').strip().lower()
                    if row_email:
                        csv_row_to_lead_id[f"email:{row_email}"] = lead_id
                    if row_company:
                        csv_row_to_lead_id[f"company:{row_company}"] = lead_id
                    if row_name:
                        csv_row_to_lead_id[f"name:{row_name}"] = lead_id
                    if row_company and row_name:
                        csv_row_to_lead_id[f"name_company:{row_name}||{row_company}"] = lead_id
        
        # Also create a mapping from CSV row data to leads for better matching
        # Try to match each CSV row with leads using multiple strategies
        for row_num, row in enumerate(csv_reader, start=2):  # Start at 2 (row 1 is header)
            notes = ''
            matched = False
            
            # Extract CSV row data
            csv_email = (row.get(email_col, '') or '').strip().lower() if email_col else ''
            csv_company = (row.get(company_col, '') or '').strip().lower() if company_col else ''
            csv_name = (row.get(name_col, '') or '').strip().lower() if name_col else ''
            
            # Strategy 0: Use row mapping if available (most reliable - direct row-to-lead mapping)
            if row_mapping:
                row_key = f"row_{row_num}"
                if row_key in row_mapping:
                    mapping_data = row_mapping[row_key]
                    if 'lead_id' in mapping_data:
                        lead_id = mapping_data['lead_id']
                        if lead_id in lead_id_to_notes:
                            notes = lead_id_to_notes[lead_id]
                            matched = True
                            logger.info(f"Row {row_num}: Matched using row mapping to lead {lead_id}")
            
            # Strategy 1: Match by email (most reliable)
            if not matched and email_col and csv_email:
                if csv_email in email_to_notes:
                    notes = email_to_notes[csv_email]
                    matched = True
                    logger.info(f"Row {row_num}: Matched by email '{csv_email}'")
                else:
                    # Try email without dots/plus
                    email_simple = csv_email.replace('.', '').replace('+', '')
                    if email_simple in email_to_notes:
                        notes = email_to_notes[email_simple]
                        matched = True
                        logger.info(f"Row {row_num}: Matched by simplified email '{email_simple}'")
            
            # Strategy 2: Match by company name (important for cases like "nagad")
            if not matched and company_col and csv_company:
                # Normalize company name (remove extra spaces, trim)
                csv_company_normalized = ' '.join(csv_company.split()).strip()
                
                # Direct company name match (exact)
                if csv_company_normalized in name_to_notes:
                    notes = name_to_notes[csv_company_normalized]
                    matched = True
                    logger.info(f"Row {row_num}: Matched by company name (exact) '{csv_company_normalized}'")
                elif csv_company in name_to_notes:
                    notes = name_to_notes[csv_company]
                    matched = True
                    logger.info(f"Row {row_num}: Matched by company name (original) '{csv_company}'")
                else:
                    # Try company key format
                    company_key = f"||{csv_company_normalized}"
                    if company_key in name_to_notes:
                        notes = name_to_notes[company_key]
                        matched = True
                        logger.info(f"Row {row_num}: Matched by company key '{company_key}'")
                    else:
                        # Try partial/fuzzy company match - check ALL name_to_notes entries
                        # First, try exact substring matches
                        for company_key_match, note_value in name_to_notes.items():
                            # Skip if this is an email or name match (contains @ or starts with website:)
                            if '@' in company_key_match or company_key_match.startswith('website:'):
                                continue
                            
                            # Check if it's a direct company match
                            if company_key_match == csv_company_normalized:
                                notes = note_value
                                matched = True
                                logger.info(f"Row {row_num}: Matched by company (direct) '{csv_company_normalized}' -> '{company_key_match}'")
                                break
                            
                            # Check if company is in the key (for ||company format)
                            if company_key_match.endswith(f"||{csv_company_normalized}") or company_key_match == csv_company_normalized:
                                notes = note_value
                                matched = True
                                logger.info(f"Row {row_num}: Matched by company key format '{csv_company_normalized}' -> '{company_key_match}'")
                                break
                            
                            # Check substring matches (fuzzy)
                            if csv_company_normalized in company_key_match or company_key_match in csv_company_normalized:
                                # Make sure it's a reasonable match (not too short, not just common words)
                                if len(csv_company_normalized) >= 3 and len(company_key_match) >= 3:
                                    # Avoid matching on common words
                                    common_words = {'the', 'and', 'or', 'inc', 'ltd', 'llc', 'corp', 'company'}
                                    csv_words = set(csv_company_normalized.split())
                                    key_words = set(company_key_match.replace('||', ' ').split())
                                    if csv_words - common_words and key_words - common_words:
                                        if csv_words.intersection(key_words - common_words):
                                            notes = note_value
                                            matched = True
                                            logger.info(f"Row {row_num}: Matched by company fuzzy '{csv_company_normalized}' -> '{company_key_match}'")
                                            break
                        
                        # If still not matched, try matching against all leads directly
                        if not matched:
                            for lead in leads:
                                if lead.company_name:
                                    lead_company = lead.company_name.strip().lower()
                                    if csv_company_normalized == lead_company or csv_company_normalized in lead_company or lead_company in csv_company_normalized:
                                        if lead.notes:
                                            notes = lead.notes
                                            matched = True
                                            logger.info(f"Row {row_num}: Matched by direct lead company comparison '{csv_company_normalized}' -> lead {lead.id}")
                                            break
            
            # Strategy 3: Match by name + company (if email didn't match)
            if not matched and name_col:
                if not csv_name:
                    csv_name = (row.get(name_col, '') or '').strip().lower()
                
                if csv_name or csv_company:
                    # Try full name + company match
                    if csv_name and csv_company:
                        name_key = f"{csv_name}||{csv_company}"
                        if name_key in name_to_notes:
                            notes = name_to_notes[name_key]
                            matched = True
                            logger.info(f"Row {row_num}: Matched by name+company {name_key}")
                    
                    # Try name-only match
                    if not matched and csv_name:
                        if csv_name in name_to_notes:
                            notes = name_to_notes[csv_name]
                            matched = True
                            logger.info(f"Row {row_num}: Matched by name only {csv_name}")
                        else:
                            # Look for partial matches in name_to_notes
                            for name_key, note_value in name_to_notes.items():
                                if '||' in name_key:
                                    name_part = name_key.split('||')[0]
                                    if csv_name == name_part or csv_name in name_part or name_part in csv_name:
                                        notes = note_value
                                        matched = True
                                        logger.info(f"Row {row_num}: Matched by name partial {csv_name} -> {name_key}")
                                        break
                    
                    # Try company-only match (using ||company format) - already tried in Strategy 2, but try again
                    if not matched and csv_company:
                        company_key = f"||{csv_company}"
                        if company_key in name_to_notes:
                            notes = name_to_notes[company_key]
                            matched = True
                            logger.info(f"Row {row_num}: Matched by company key {company_key}")
            
            # Strategy 4: Try to match with leads directly by comparing all fields (fuzzy matching)
            if not matched:
                csv_email = (row.get(email_col, '') or '').strip().lower() if email_col else ''
                csv_name = (row.get(name_col, '') or '').strip().lower() if name_col else ''
                csv_company = (row.get(company_col, '') or '').strip().lower() if company_col else ''
                
                # Try to find a lead that matches this row (more lenient matching)
                best_match_score = 0
                best_match_notes = ''
                
                for lead in leads:
                    match_score = 0
                    
                    # Check email match (exact match gets high score)
                    if csv_email and lead.email:
                        lead_email = lead.email.lower().strip()
                        if csv_email == lead_email:
                            match_score += 10  # Strong match
                        elif csv_email.replace('.', '').replace('+', '') == lead_email.replace('.', '').replace('+', ''):
                            match_score += 8  # Good match (same email, different formatting)
                    
                    # Check company match (very important for cases like "nagad")
                    if csv_company and lead.company_name:
                        lead_company = (lead.company_name or '').strip().lower()
                        if csv_company == lead_company:
                            match_score += 10  # Strong match
                        elif csv_company in lead_company or lead_company in csv_company:
                            match_score += 7  # Partial match
                        # Check if words match
                        csv_company_words = set(csv_company.split())
                        lead_company_words = set(lead_company.split())
                        if csv_company_words.intersection(lead_company_words):
                            match_score += 5  # Word overlap
                    
                    # Check name match
                    if csv_name and (lead.first_name or lead.last_name):
                        lead_name = f"{lead.first_name or ''} {lead.last_name or ''}".strip().lower()
                        if csv_name == lead_name:
                            match_score += 8  # Strong match
                        elif csv_name in lead_name or lead_name in csv_name:
                            match_score += 6  # Partial match
                        # Check word overlap
                        csv_name_words = set(csv_name.split())
                        lead_name_words = set(lead_name.split())
                        if csv_name_words.intersection(lead_name_words):
                            match_score += 4  # Word overlap
                    
                    # If we have a good match score, use it
                    if match_score > best_match_score and match_score >= 7:  # Threshold for matching
                        best_match_score = match_score
                        best_match_notes = lead.notes or ''
                        matched = True
                        logger.info(f"Row {row_num}: Matched lead {lead.id} by fuzzy matching (score: {match_score})")
                
                if matched:
                    notes = best_match_notes
            
            if notes:
                notes_added += 1
            else:
                unmatched_rows.append(row_num)
                logger.debug(f"Row {row_num}: No notes matched. Email: '{csv_email}', Company: '{csv_company}', Name: '{csv_name}'")
            
            # Create new row with notes (ALWAYS include the row, even if no notes)
            new_row = dict(row)
            new_row['note'] = notes  # Keep original notes with newlines - CSV writer handles it
            
            # Write row (ALWAYS write every row from original CSV)
            try:
                writer.writerow(new_row)
                rows_written += 1
            except Exception as e:
                logger.error(f"Error writing row {row_num} to CSV: {e}")
                logger.error(f"Row data: {row}")
                # If there's an error, try with cleaned notes
                try:
                    # Escape newlines and special characters
                    notes_cleaned = notes.replace('\n', ' ').replace('\r', ' ') if notes else ''
                    new_row['note'] = notes_cleaned
                    writer.writerow(new_row)
                    rows_written += 1
                except Exception as e2:
                    logger.error(f"Error writing row {row_num} even with cleaned notes: {e2}")
                    # Still try to write without notes
                    try:
                        new_row['note'] = ''
                        writer.writerow(new_row)
                        rows_written += 1
                    except Exception as e3:
                        logger.error(f"Could not write row {row_num} at all: {e3}")
                        # Log the problematic row but continue
                        continue
        
        logger.info(f"Exported CSV with notes: {rows_written} rows written, {notes_added} with notes, {len(unmatched_rows)} unmatched rows for CSV import {csv_import_id}")
        if unmatched_rows:
            logger.warning(f"Unmatched rows (first 20): {unmatched_rows[:20]}")
            # Log details of unmatched rows for debugging
            csv_reader_debug = csv.DictReader(io.StringIO(file_content))
            for row_num in unmatched_rows[:5]:  # Log first 5 unmatched rows in detail
                # Reset and skip to the row
                csv_reader_debug = csv.DictReader(io.StringIO(file_content))
                for i, row_debug in enumerate(csv_reader_debug, start=2):
                    if i == row_num:
                        logger.warning(f"Unmatched row {row_num} data: email='{row_debug.get(email_col, '') if email_col else ''}', company='{row_debug.get(company_col, '') if company_col else ''}', name='{row_debug.get(name_col, '') if name_col else ''}'")
                        break
        
        # Also log all leads for debugging
        logger.info(f"All leads in database for this import:")
        for lead in leads:
            logger.info(f"  Lead {lead.id}: email='{lead.email}', company='{lead.company_name}', name='{lead.first_name} {lead.last_name}', has_notes={bool(lead.notes)}")
        
        return response
        
    except Exception as e:
        logger.error(f"Error exporting CSV with notes for import {csv_import_id}: {e}", exc_info=True)
        messages.error(request, f'Error exporting CSV: {str(e)}')
        return redirect('view_csv_leads', csv_import_id=csv_import_id)

