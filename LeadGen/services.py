"""
Apollo.io API service for lead generation
"""
import requests
import logging
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)

APOLLO_API_BASE_URL = "https://api.apollo.io/v1"


class ApolloService:
    """Service class for interacting with Apollo.io API"""
    
    def __init__(self, api_key: str):
        """
        Initialize Apollo service with API key
        
        Args:
            api_key: Apollo.io API key
        """
        if not api_key:
            raise ValueError("Apollo.io API key is required")
        
        self.api_key = api_key
        # Log partial API key for debugging (first 10 chars + last 4 chars)
        api_key_display = f"{api_key[:10]}...{api_key[-4:]}" if len(api_key) > 14 else "***"
        logger.info(f"Initializing Apollo.io service with API key: {api_key_display}")
        
        # Apollo.io uses Bearer token authentication in Authorization header
        self.headers = {
            'Content-Type': 'application/json',
            'Cache-Control': 'no-cache',
            'Authorization': f'Bearer {api_key}',
            'X-Api-Key': api_key  # Fallback header
        }
    
    def search_people(
        self,
        person_titles: Optional[List[str]] = None,
        person_locations: Optional[List[str]] = None,
        organization_num_employees_ranges: Optional[List[str]] = None,
        person_seniorities: Optional[List[str]] = None,
        organization_industries: Optional[List[str]] = None,
        per_page: int = 25,
        page: int = 1
    ) -> Dict:
        """
        Search for people using Apollo.io API
        
        Args:
            person_titles: List of job titles to search for
            person_locations: List of locations (e.g., ["California, US"])
            organization_num_employees_ranges: List of company size ranges
            person_seniorities: List of seniority levels
            organization_industries: List of industries
            per_page: Number of results per page (max 100)
            page: Page number to retrieve
        
        Returns:
            Dictionary containing API response with people data
        """
        url = f"{APOLLO_API_BASE_URL}/mixed_people/search"
        
        # Build request payload - Note: api_key will be sent in Authorization header
        payload = {
            "per_page": min(per_page, 100),  # Apollo.io max is 100
            "page": page
        }
        
        # Add optional filters
        if person_titles:
            payload["person_titles"] = person_titles
        
        if person_locations:
            payload["person_locations"] = person_locations
        
        if organization_num_employees_ranges:
            payload["organization_num_employees_ranges"] = organization_num_employees_ranges
        
        if person_seniorities:
            payload["person_seniorities"] = person_seniorities
        
        if organization_industries:
            payload["organization_industries"] = organization_industries

        # Strongly bias results to include emails
        # These flags/filters are recognized by Apollo mixed_people/search for email presence
        payload["must_have_emails"] = True
        payload["contact_email_statuses"] = ["verified", "guessed"]
        # Some workspaces require explicit reveal flags
        payload["reveal_emails"] = True
        payload["reveal_personal_emails"] = True
        
        try:
            # Apollo.io v1 REST API typically uses api_key in request body
            # Add api_key to payload
            payload_body = payload.copy()
            payload_body['api_key'] = self.api_key
            
            logger.info(f"Making Apollo.io API request to: {url}")
            logger.info(f"Using api_key in request body (Apollo.io v1 REST API format)")
            logger.info(f"Payload keys: {list(payload_body.keys())}")
            logger.info(f"API Key in payload: {payload_body.get('api_key', 'MISSING')[:10]}...")
            
            # Try with api_key in body first (Apollo.io v1 REST API standard)
            response = requests.post(
                url, 
                json=payload_body, 
                headers={'Content-Type': 'application/json'}, 
                timeout=30
            )
            
            # Log response for debugging
            logger.info(f"Apollo.io API Response Status: {response.status_code}")
            
            # If api_key in body fails, try with Bearer token in header
            if response.status_code == 401:
                logger.warning("API key in body failed (401), trying Bearer token in Authorization header")
                payload_no_key = {k: v for k, v in payload_body.items() if k != 'api_key'}
                response = requests.post(
                    url, 
                    json=payload_no_key, 
                    headers=self.headers, 
                    timeout=30
                )
                logger.info(f"Apollo.io API Response Status (with Bearer token): {response.status_code}")
            
            # If still fails, try query parameter
            if response.status_code == 401:
                logger.warning("Bearer token failed, trying api_key in query parameter")
                payload_query = {k: v for k, v in payload_body.items() if k != 'api_key'}
                response = requests.post(
                    url + f"?api_key={self.api_key}",
                    json=payload_query,
                    headers={'Content-Type': 'application/json'},
                    timeout=30
                )
                logger.info(f"Apollo.io API Response Status (with query param): {response.status_code}")
            
            response.raise_for_status()
            response_data = response.json()
            
            # Log response structure for debugging
            if isinstance(response_data, dict):
                logger.info(f"Apollo.io API Response Keys: {list(response_data.keys())}")
                if 'people' in response_data:
                    people_count = len(response_data.get('people', []))
                    logger.info(f"Found {people_count} people in response")
                    # Log sample of first person to see email field
                    if people_count > 0:
                        first_person = response_data.get('people', [])[0]
                        logger.info(f"Sample person keys: {list(first_person.keys())}")
                        logger.info(f"Sample person email field: {first_person.get('email', 'NOT FOUND')}")
            else:
                logger.warning(f"Apollo.io API Response is not a dict: {type(response_data)}")
                logger.warning(f"Response content: {str(response_data)[:500]}")
            
            return response_data
        
        except requests.exceptions.HTTPError as e:
            error_detail = ""
            try:
                error_response = response.json()
                error_detail = error_response.get('error', {}).get('message', str(e)) if isinstance(error_response, dict) else str(e)
                logger.error(f"Apollo.io API HTTP Error Response: {error_response}")
            except:
                error_detail = response.text if hasattr(response, 'text') else str(e)
                logger.error(f"Apollo.io API HTTP Error: {e}, Response: {error_detail}")
            
            if response.status_code == 401:
                raise ValueError(f"Invalid Apollo.io API key: {error_detail}")
            elif response.status_code == 429:
                raise ValueError("Apollo.io API rate limit exceeded. Please try again later.")
            else:
                raise ValueError(f"Apollo.io API error ({response.status_code}): {error_detail}")
        
        except requests.exceptions.RequestException as e:
            logger.error(f"Apollo.io API Request Error: {e}")
            raise ValueError(f"Failed to connect to Apollo.io API: {e}")
    
    def parse_search_results(self, api_response: Dict) -> List[Dict]:
        """
        Parse Apollo.io API response and extract lead information
        
        Args:
            api_response: Raw API response from Apollo.io
        
        Returns:
            List of dictionaries containing parsed lead information
        """
        leads = []
        
        # Log the response structure for debugging
        logger.info(f"Parsing Apollo.io response. Keys: {api_response.keys() if isinstance(api_response, dict) else 'Not a dict'}")
        
        if not api_response:
            logger.warning("Empty API response from Apollo.io")
            return leads
        
        # Apollo.io returns data in 'people' key
        people_data = api_response.get('people', [])
        
        if not people_data:
            logger.warning(f"No people data in response. Response structure: {list(api_response.keys())}")
            # Try alternative response formats
            if 'data' in api_response:
                people_data = api_response.get('data', [])
            elif isinstance(api_response, list):
                people_data = api_response
        
        logger.info(f"Found {len(people_data)} people in response")
        
        for person in people_data:
            # Extract email - check list-based fields first where Apollo returns multiple emails
            email = ''
            emails_list = person.get('emails') or person.get('person_emails') or person.get('email_addresses')
            if isinstance(emails_list, list) and emails_list:
                # Prefer verified first, then guessed, else first available
                preferred = None
                fallback = None
                for e in emails_list:
                    # e can be string or dict
                    if isinstance(e, dict):
                        addr = e.get('email') or e.get('address') or e.get('value') or ''
                        status = (e.get('status') or e.get('email_status') or '').lower()
                        if not fallback and addr:
                            fallback = addr
                        if addr and status in ("verified", "guessed", "valid"):
                            preferred = addr
                            if status == "verified":
                                break
                    elif isinstance(e, str) and e and not fallback:
                        fallback = e
                email = preferred or fallback or ''
            
            # Fall back to single-value fields
            if not email:
                email = (person.get('email') or 
                        person.get('email_address') or 
                        person.get('primary_email') or
                        person.get('work_email') or
                        person.get('personal_email') or
                        '')
            
            # Log if email is missing for debugging
            if not email and (person.get('first_name') or person.get('last_name')):
                logger.warning(f"Person {person.get('first_name')} {person.get('last_name')} has no email. Available keys: {list(person.keys())[:10]}")
            
            # Extract phone numbers - handle different formats
            phone = ''
            phone_numbers = person.get('phone_numbers', [])
            if phone_numbers:
                if isinstance(phone_numbers[0], dict):
                    phone = phone_numbers[0].get('raw_number', '') or phone_numbers[0].get('number', '') or phone_numbers[0].get('sanitized_number', '')
                else:
                    phone = str(phone_numbers[0])
            
            # Also check direct phone field
            if not phone:
                phone = person.get('phone') or person.get('phone_number') or ''
            
            # Extract organization info
            organization = person.get('organization', {})
            if not organization and person.get('organization_name'):
                organization = {'name': person.get('organization_name')}
            
            # Build location string
            location_parts = []
            if person.get('city'):
                location_parts.append(person.get('city'))
            if person.get('state'):
                location_parts.append(person.get('state'))
            location = ', '.join(location_parts) if location_parts else person.get('location', '')
            
            # Extract relevant information
            lead_data = {
                'first_name': person.get('first_name', ''),
                'last_name': person.get('last_name', ''),
                'email': email,
                'phone': phone,
                'job_title': person.get('title', '') or person.get('job_title', '') or person.get('headline', ''),
                'company_name': organization.get('name', '') if isinstance(organization, dict) else str(organization) if organization else '',
                'company_website': organization.get('website_url', '') if isinstance(organization, dict) else '',
                'location': location,
                'linkedin_url': person.get('linkedin_url', '') or person.get('linked_in_url', '') or person.get('linkedin', ''),
                'additional_data': {
                    'apollo_id': person.get('id'),
                    'seniority': person.get('seniority', ''),
                    'state': person.get('state', ''),
                    'city': person.get('city', ''),
                    'email_status': person.get('email_status', ''),
                    'all_person_data': person  # Store full person data for debugging
                }
            }
            
            # Only add leads that have at least first name or last name
            if lead_data['first_name'] or lead_data['last_name']:
                leads.append(lead_data)
                if email:
                    logger.info(f"Added lead with email: {lead_data['first_name']} {lead_data['last_name']} - {email}")
                else:
                    logger.info(f"Added lead without email: {lead_data['first_name']} {lead_data['last_name']}")
        
        logger.info(f"Parsed {len(leads)} leads from Apollo.io response, {sum(1 for l in leads if l.get('email'))} with emails")
        return leads


def fetch_leads_from_apollo(
    api_key: str,
    job_type_search: str,
    location_search: str,
    category_search: str,
    company_size_search: str,
    max_results: int = 25
) -> List[Dict]:
    """
    Convenience function to fetch leads from Apollo.io using search parameters
    
    Args:
        api_key: Apollo.io API key
        job_type_search: Comma-separated job titles or single job title
        location_search: Location string (e.g., "California, US")
        category_search: Industry category
        company_size_search: Company size range (e.g., "1-10", "11-50")
        max_results: Maximum number of leads to retrieve
    
    Returns:
        List of lead dictionaries
    """
    if not api_key:
        raise ValueError("Apollo.io API key is required")
    
    # Initialize Apollo service
    apollo = ApolloService(api_key)
    
    # Parse job types (can be comma-separated)
    person_titles = [title.strip() for title in job_type_search.split(',')] if job_type_search else None
    
    # Parse locations
    person_locations = [location_search] if location_search else None
    
    # Map company size to Apollo.io format
    company_size_map = {
        '1-10': '1,10',
        '11-50': '11,50',
        '51-200': '51,200',
        '201-500': '201,500',
        '501-1000': '501,1000',
        '1000+': '1001,'
    }
    org_employee_ranges = [company_size_map.get(company_size_search)] if company_size_search and company_size_search in company_size_map else None
    
    # Map category to industry (Apollo.io uses specific industry names)
    industry_map = {
        'technology': 'Computer Software',
        'healthcare': 'Hospital & Health Care',
        'finance': 'Financial Services',
        'retail': 'Retail',
        'manufacturing': 'Manufacturing',
        'education': 'Education Management',
        'real_estate': 'Real Estate',
        'consulting': 'Management Consulting',
    }
    organization_industries = [industry_map.get(category_search)] if category_search and category_search in industry_map else None
    
    # Calculate pages needed
    per_page = min(max_results, 100)
    total_pages = (max_results + per_page - 1) // per_page
    
    all_leads = []
    
    try:
        for page in range(1, total_pages + 1):
            if len(all_leads) >= max_results:
                break
            
            response = apollo.search_people(
                person_titles=person_titles,
                person_locations=person_locations,
                organization_num_employees_ranges=org_employee_ranges,
                organization_industries=organization_industries,
                per_page=per_page,
                page=page
            )
            
            leads = apollo.parse_search_results(response)
            all_leads.extend(leads)
            
            # If we got fewer results than requested, we've reached the end
            if len(leads) < per_page:
                break
        
        # Return only the requested number of leads
        return all_leads[:max_results]
    
    except Exception as e:
        logger.error(f"Error fetching leads from Apollo.io: {e}")
        raise

