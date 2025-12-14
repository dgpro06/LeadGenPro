

"""
Web scraping service for extracting company information and personal bios from websites
"""
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse, urljoin
import logging
import re
import time
from typing import Dict, Optional

logger = logging.getLogger(__name__)

# User agent to avoid being blocked
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.5',
    'Accept-Encoding': 'gzip, deflate, br',
    'Connection': 'keep-alive',
    'Upgrade-Insecure-Requests': '1',
}


def scrape_company_info(website_url: str) -> Dict[str, Optional[str]]:
    """
    Scrape company information from a website
    
    Args:
        website_url: URL of the company website
        
    Returns:
        Dictionary containing:
        - description: What the company does
        - country: Country the company is from
        - target_customer: Target customer information
        - industry: Industry/sector
        - error: Error message if scraping failed
    """
    result = {
        'description': None,
        'country': None,
        'target_customer': None,
        'industry': None,
        'error': None
    }
    
    try:
        # Validate and normalize URL
        if not website_url:
            result['error'] = 'No website URL provided'
            return result
        
        # Ensure URL has scheme
        if not website_url.startswith(('http://', 'https://')):
            website_url = 'https://' + website_url
        
        # Parse URL
        parsed_url = urlparse(website_url)
        if not parsed_url.netloc:
            result['error'] = 'Invalid website URL'
            return result
        
        logger.info(f"Scraping website: {website_url}")
        
        # Make request with timeout
        try:
            response = requests.get(website_url, headers=HEADERS, timeout=15, allow_redirects=True, verify=True)
            response.raise_for_status()
            
            # Check if response is HTML
            content_type = response.headers.get('content-type', '').lower()
            if 'html' not in content_type:
                result['error'] = 'Website did not return HTML content'
                return result
                
        except requests.exceptions.Timeout:
            logger.error(f"Timeout fetching website {website_url}")
            result['error'] = 'Request timed out. The website may be slow or unavailable.'
            return result
        except requests.exceptions.SSLError:
            logger.error(f"SSL error fetching website {website_url}")
            # Try without SSL verification as fallback
            try:
                response = requests.get(website_url, headers=HEADERS, timeout=15, allow_redirects=True, verify=False)
                response.raise_for_status()
            except Exception as e:
                result['error'] = f'SSL error: Could not securely access website'
                return result
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching website {website_url}: {e}")
            result['error'] = f'Could not access website: {str(e)}'
            return result
        
        # Parse HTML
        soup = BeautifulSoup(response.content, 'lxml')
        
        # Remove script and style elements
        for script in soup(["script", "style", "nav", "footer", "header"]):
            script.decompose()
        
        # Extract description/about
        result['description'] = extract_description(soup, website_url)
        
        # Extract country
        result['country'] = extract_country(soup, parsed_url)
        
        # Extract target customer
        result['target_customer'] = extract_target_customer(soup)
        
        # Extract industry
        result['industry'] = extract_industry(soup)
        
        logger.info(f"Successfully scraped info from {website_url}")
        
    except Exception as e:
        logger.error(f"Error scraping website {website_url}: {e}", exc_info=True)
        result['error'] = f'Error scraping website: {str(e)}'
    
    return result


def extract_description(soup: BeautifulSoup, url: str) -> Optional[str]:
    """Extract company description/about"""
    description = None
    
    # Try meta description first
    meta_desc = soup.find('meta', attrs={'name': 'description'})
    if meta_desc and meta_desc.get('content'):
        description = meta_desc.get('content').strip()
        if len(description) > 50:  # Only use if substantial
            return description[:500]  # Limit length
    
    # Try Open Graph description
    og_desc = soup.find('meta', attrs={'property': 'og:description'})
    if og_desc and og_desc.get('content'):
        description = og_desc.get('content').strip()
        if len(description) > 50:
            return description[:500]
    
    # Try common about sections
    about_selectors = [
        {'id': 'about'},
        {'class': re.compile(r'about', re.I)},
        {'id': 'company'},
        {'class': re.compile(r'company', re.I)},
        {'id': 'overview'},
        {'class': re.compile(r'overview', re.I)},
    ]
    
    for selector in about_selectors:
        section = soup.find('section', selector) or soup.find('div', selector)
        if section:
            text = section.get_text(separator=' ', strip=True)
            if len(text) > 100:
                description = text[:500]
                break
    
    # Try first paragraph with substantial content
    if not description:
        paragraphs = soup.find_all('p')
        for p in paragraphs:
            text = p.get_text(strip=True)
            if len(text) > 100 and len(text) < 1000:
                description = text[:500]
                break
    
    # Try h1 or main heading
    if not description:
        h1 = soup.find('h1')
        if h1:
            h1_text = h1.get_text(strip=True)
            if len(h1_text) > 20:
                description = h1_text
    
    return description


def extract_country(soup: BeautifulSoup, parsed_url: urlparse) -> Optional[str]:
    """Extract country information"""
    country = None
    
    # Try to get country from domain (.uk, .de, .fr, etc.)
    domain = parsed_url.netloc.lower()
    country_domains = {
        '.uk': 'United Kingdom',
        '.de': 'Germany',
        '.fr': 'France',
        '.it': 'Italy',
        '.es': 'Spain',
        '.nl': 'Netherlands',
        '.be': 'Belgium',
        '.se': 'Sweden',
        '.no': 'Norway',
        '.dk': 'Denmark',
        '.fi': 'Finland',
        '.pl': 'Poland',
        '.au': 'Australia',
        '.ca': 'Canada',
        '.jp': 'Japan',
        '.cn': 'China',
        '.in': 'India',
        '.br': 'Brazil',
        '.mx': 'Mexico',
        '.ae': 'United Arab Emirates',
        '.sg': 'Singapore',
        '.hk': 'Hong Kong',
    }
    
    for ext, country_name in country_domains.items():
        if domain.endswith(ext):
            country = country_name
            break
    
    # Try to find country in content
    if not country:
        # Look for address or location information
        address_keywords = ['address', 'location', 'headquarters', 'hq', 'based in', 'country']
        text_content = soup.get_text().lower()
        
        # Common country names
        countries = [
            'united states', 'usa', 'us', 'united kingdom', 'uk', 'canada', 'australia',
            'germany', 'france', 'italy', 'spain', 'netherlands', 'belgium', 'sweden',
            'norway', 'denmark', 'finland', 'poland', 'japan', 'china', 'india', 'brazil',
            'mexico', 'singapore', 'hong kong', 'south korea', 'switzerland', 'austria'
        ]
        
        for country_name in countries:
            if country_name in text_content:
                # Capitalize properly
                if country_name in ['usa', 'us', 'uk']:
                    country = country_name.upper()
                else:
                    country = country_name.title()
                break
    
    # Default to .com domains as US (common assumption)
    if not country and domain.endswith('.com'):
        # Check if it's a known international company
        text_lower = soup.get_text().lower()
        if any(keyword in text_lower for keyword in ['international', 'global', 'worldwide']):
            country = 'International/Multiple Countries'
        else:
            country = 'United States'  # Default assumption for .com
    
    return country


def extract_target_customer(soup: BeautifulSoup) -> Optional[str]:
    """Extract target customer information"""
    target_customer = None
    
    # Look for common target customer keywords
    keywords = [
        'target audience', 'target customer', 'target market', 'target clients',
        'serving', 'clients', 'customers', 'who we serve', 'our clients',
        'ideal customer', 'customer base', 'market segment'
    ]
    
    text_content = soup.get_text()
    
    # Try to find sections with target customer info
    for keyword in keywords:
        # Look for headings containing keywords
        headings = soup.find_all(['h1', 'h2', 'h3', 'h4'])
        for heading in headings:
            heading_text = heading.get_text(strip=True).lower()
            if keyword in heading_text:
                # Get next paragraph or section
                next_element = heading.find_next(['p', 'div', 'section'])
                if next_element:
                    text = next_element.get_text(separator=' ', strip=True)
                    if len(text) > 50 and len(text) < 500:
                        target_customer = text[:400]
                        break
        if target_customer:
            break
    
    # Try to find in meta keywords
    if not target_customer:
        meta_keywords = soup.find('meta', attrs={'name': 'keywords'})
        if meta_keywords and meta_keywords.get('content'):
            keywords_content = meta_keywords.get('content')
            if len(keywords_content) > 20:
                target_customer = keywords_content[:300]
    
    # Try to extract from services/products section
    if not target_customer:
        service_keywords = ['services', 'products', 'solutions', 'offerings']
        for keyword in service_keywords:
            section = soup.find(['section', 'div'], 
                              attrs={'class': re.compile(keyword, re.I)})
            if section:
                text = section.get_text(separator=' ', strip=True)
                if len(text) > 100:
                    # Extract first few sentences
                    sentences = text.split('.')[:3]
                    target_customer = '. '.join(sentences).strip()[:400]
                    break
    
    return target_customer


def extract_industry(soup: BeautifulSoup) -> Optional[str]:
    """Extract industry/sector information"""
    industry = None
    
    # Common industries
    industries = [
        'technology', 'software', 'healthcare', 'finance', 'retail', 'manufacturing',
        'education', 'real estate', 'consulting', 'marketing', 'advertising',
        'telecommunications', 'energy', 'transportation', 'hospitality', 'food',
        'fashion', 'automotive', 'construction', 'agriculture', 'media', 'entertainment'
    ]
    
    text_content = soup.get_text().lower()
    
    # Look for industry mentions
    for ind in industries:
        if ind in text_content:
            industry = ind.title()
            break
    
    # Try meta tags
    if not industry:
        meta_industry = soup.find('meta', attrs={'property': 'business:industry'})
        if meta_industry and meta_industry.get('content'):
            industry = meta_industry.get('content')
    
    return industry


def format_scraped_info(scraped_data: Dict[str, Optional[str]]) -> str:
    """
    Format scraped information into a readable notes format
    
    Args:
        scraped_data: Dictionary containing scraped information
        
    Returns:
        Formatted string for notes
    """
    if scraped_data.get('error'):
        return f"Error scraping website: {scraped_data['error']}\n\nPlease add notes manually."
    
    notes_parts = []
    
    if scraped_data.get('description'):
        notes_parts.append(f"Company Description:\n{scraped_data['description']}\n")
    
    if scraped_data.get('country'):
        notes_parts.append(f"Country: {scraped_data['country']}\n")
    
    if scraped_data.get('industry'):
        notes_parts.append(f"Industry: {scraped_data['industry']}\n")
    
    if scraped_data.get('target_customer'):
        notes_parts.append(f"Target Customer:\n{scraped_data['target_customer']}\n")
    
    if not notes_parts:
        return "No additional information could be scraped from the website.\n\nPlease add notes manually."
    
    return "\n".join(notes_parts).strip()


def scrape_personal_bio(website_url: str, person_name: Optional[str] = None) -> Dict[str, Optional[str]]:
    """
    Scrape personal bio information from a website
    
    Args:
        website_url: URL of the personal website or profile page
        person_name: Optional name of the person to search for (e.g., "John Doe")
                    If provided, will search for this specific person on company websites
        
    Returns:
        Dictionary containing:
        - bio: Personal biography text
        - name: Person's name (if found)
        - title: Job title or role (if found)
        - location: Location information (if found)
        - error: Error message if scraping failed
    """
    result = {
        'bio': None,
        'name': None,
        'title': None,
        'location': None,
        'error': None
    }
    
    try:
        # Validate and normalize URL
        if not website_url:
            result['error'] = 'No website URL provided'
            return result
        
        # Ensure URL has scheme
        if not website_url.startswith(('http://', 'https://')):
            website_url = 'https://' + website_url
        
        # Parse URL
        parsed_url = urlparse(website_url)
        if not parsed_url.netloc:
            result['error'] = 'Invalid website URL'
            return result
        
        logger.info(f"Scraping personal bio from: {website_url}")
        
        # Check if it's a LinkedIn URL - LinkedIn requires special handling
        is_linkedin = 'linkedin.com' in website_url.lower()
        if is_linkedin:
            logger.info("Detected LinkedIn URL - LinkedIn may require authentication")
        
        # Make request with timeout
        try:
            response = requests.get(website_url, headers=HEADERS, timeout=15, allow_redirects=True, verify=True)
            response.raise_for_status()
            
            # Check if response is HTML
            content_type = response.headers.get('content-type', '').lower()
            if 'html' not in content_type:
                result['error'] = 'Website did not return HTML content'
                return result
            
            # Check if LinkedIn redirected to login page
            if is_linkedin:
                response_text = response.text.lower()
                if 'sign in' in response_text or 'login' in response_text or 'authwall' in response_text:
                    logger.warning("LinkedIn appears to require authentication")
                    result['error'] = 'LinkedIn requires authentication to view profiles. Automated scraping may be blocked.'
                    # Still try to extract what we can from the page
                else:
                    logger.info("LinkedIn page loaded successfully (may have limited content)")
                
        except requests.exceptions.Timeout:
            logger.error(f"Timeout fetching website {website_url}")
            result['error'] = 'Request timed out. The website may be slow or unavailable.'
            return result
        except requests.exceptions.SSLError:
            logger.error(f"SSL error fetching website {website_url}")
            # Try without SSL verification as fallback
            try:
                response = requests.get(website_url, headers=HEADERS, timeout=15, allow_redirects=True, verify=False)
                response.raise_for_status()
            except Exception as e:
                result['error'] = f'SSL error: Could not securely access website'
                return result
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching website {website_url}: {e}")
            result['error'] = f'Could not access website: {str(e)}'
            return result
        
        # Parse HTML
        soup = BeautifulSoup(response.content, 'lxml')
        
        # Remove script and style elements
        for script in soup(["script", "style", "nav", "footer", "header"]):
            script.decompose()
        
        # If person_name is provided, search for that specific person on the website
        if person_name and not is_linkedin:
            logger.info(f"Searching for person '{person_name}' on company website: {website_url}")
            # Try to find pages/sections containing this person's name
            person_section = find_person_on_website(soup, person_name, website_url)
            if person_section:
                soup = person_section  # Use the section containing the person's info
        
        # Extract name (use provided name if found, otherwise extract from page)
        if person_name:
            result['name'] = person_name
        else:
            result['name'] = extract_person_name(soup)
        
        # Extract title/role
        result['title'] = extract_person_title(soup, person_name)
        
        # Extract location
        result['location'] = extract_person_location(soup)
        
        # Extract bio
        result['bio'] = extract_personal_bio(soup, person_name)
        
        # Log what we found
        found_items = []
        if result['name']:
            found_items.append('name')
        if result['title']:
            found_items.append('title')
        if result['location']:
            found_items.append('location')
        if result['bio']:
            found_items.append('bio')
        
        if found_items:
            logger.info(f"Successfully scraped personal bio from {website_url}. Found: {', '.join(found_items)}")
        else:
            logger.warning(f"No personal bio data extracted from {website_url}")
            if is_linkedin and not result.get('error'):
                result['error'] = 'No personal bio information found. LinkedIn may require authentication or the profile may be private.'
        
    except Exception as e:
        logger.error(f"Error scraping personal bio from {website_url}: {e}", exc_info=True)
        result['error'] = f'Error scraping personal bio: {str(e)}'
    
    return result


def find_person_on_website(soup: BeautifulSoup, person_name: str, base_url: str) -> Optional[BeautifulSoup]:
    """
    Search for a specific person's information on a company website
    
    Args:
        soup: BeautifulSoup object of the current page
        person_name: Name of the person to search for (e.g., "John Doe")
        base_url: Base URL of the website
        
    Returns:
        BeautifulSoup object of the section containing the person's info, or None
    """
    if not person_name:
        return None
    
    # Normalize person name for searching
    name_parts = person_name.strip().split()
    if len(name_parts) < 2:
        return None
    
    first_name = name_parts[0].strip()
    last_name = name_parts[-1].strip()
    full_name = person_name.strip()
    
    logger.info(f"Searching for person: {full_name} (first: {first_name}, last: {last_name})")
    
    # Search for the person's name in the page content
    page_text = soup.get_text().lower()
    
    # Check if person's name appears on this page
    if first_name.lower() in page_text and last_name.lower() in page_text:
        logger.info(f"Found person's name on current page")
        # Find the section containing the name
        # Look for headings or containers with the person's name
        name_pattern = re.compile(re.escape(first_name) + r'.*?' + re.escape(last_name), re.I)
        
        # Try to find the parent container of the name
        name_elements = soup.find_all(string=name_pattern)
        if name_elements:
            # Get the parent container
            parent = name_elements[0].find_parent(['div', 'section', 'article', 'li'])
            if parent:
                logger.info(f"Found person's section on page")
                return parent
        
        # If no specific container found, return the whole page (it contains the name)
        return soup
    
    # Try to find team/staff/about pages that might contain the person
    # Look for links to team, staff, about, people pages
    team_links = []
    for link in soup.find_all('a', href=True):
        href = link.get('href', '').lower()
        link_text = link.get_text(strip=True).lower()
        
        # Check if link might lead to team/staff pages
        if any(keyword in href or keyword in link_text for keyword in 
               ['team', 'staff', 'about', 'people', 'members', 'leadership', 'executive', 'employees']):
            full_url = urljoin(base_url, link['href'])
            team_links.append(full_url)
    
    # Try to fetch and search team pages (limit to first 3 to avoid too many requests)
    for team_url in team_links[:3]:
        try:
            logger.info(f"Checking team page: {team_url}")
            time.sleep(1)  # Be respectful with requests
            response = requests.get(team_url, headers=HEADERS, timeout=10, allow_redirects=True)
            if response.status_code == 200:
                team_soup = BeautifulSoup(response.content, 'lxml')
                team_text = team_soup.get_text().lower()
                
                # Check if person's name is on this page
                if first_name.lower() in team_text and last_name.lower() in team_text:
                    logger.info(f"Found person's name on team page: {team_url}")
                    # Find the section with the person's info
                    name_pattern = re.compile(re.escape(first_name) + r'.*?' + re.escape(last_name), re.I)
                    name_elements = team_soup.find_all(string=name_pattern)
                    
                    if name_elements:
                        # Get the parent container (could be a list item, div, etc.)
                        for name_elem in name_elements:
                            parent = name_elem.find_parent(['li', 'div', 'section', 'article'])
                            if parent:
                                # Check if this section has substantial content
                                parent_text = parent.get_text(strip=True)
                                if len(parent_text) > 50:  # Has some content
                                    logger.info(f"Found person's section on team page")
                                    return parent
                    
                    # If name found but no specific section, return the whole page
                    return team_soup
        except Exception as e:
            logger.warning(f"Error checking team page {team_url}: {e}")
            continue
    
    logger.info(f"Person '{person_name}' not found on website")
    return None


def extract_person_name(soup: BeautifulSoup) -> Optional[str]:
    """Extract person's name from the page"""
    name = None
    
    # Try meta tags first
    meta_name = soup.find('meta', attrs={'property': 'og:title'})
    if meta_name and meta_name.get('content'):
        content = meta_name.get('content').strip()
        # Check if it looks like a name (2-4 words, capitalized)
        words = content.split()
        if 2 <= len(words) <= 4 and content[0].isupper():
            name = content
            return name
    
    # Try author meta tag
    meta_author = soup.find('meta', attrs={'name': 'author'})
    if meta_author and meta_author.get('content'):
        name = meta_author.get('content').strip()
        return name
    
    # Try common name selectors
    name_selectors = [
        {'class': re.compile(r'name|author|person|team-member|staff', re.I)},
        {'id': re.compile(r'name|author|person', re.I)},
        {'itemprop': 'name'},
        {'class': re.compile(r'profile-name|user-name|person-name|member-name|employee-name', re.I)},
    ]
    
    for selector in name_selectors:
        element = soup.find(['h1', 'h2', 'div', 'span'], selector)
        if element:
            text = element.get_text(strip=True)
            if 2 <= len(text.split()) <= 4 and text[0].isupper():
                name = text
                break
    
    # Try h1 if it looks like a name
    if not name:
        h1 = soup.find('h1')
        if h1:
            h1_text = h1.get_text(strip=True)
            words = h1_text.split()
            if 2 <= len(words) <= 4 and h1_text[0].isupper():
                name = h1_text
    
    # Try finding name in team/staff sections (common on company websites)
    if not name:
        team_sections = soup.find_all(['section', 'div'], 
                                     attrs={'class': re.compile(r'team|staff|about|people|members', re.I)})
        for section in team_sections:
            # Look for headings that might contain names
            headings = section.find_all(['h1', 'h2', 'h3', 'h4'])
            for heading in headings:
                heading_text = heading.get_text(strip=True)
                words = heading_text.split()
                # Check if it looks like a name (2-4 words, all capitalized or title case)
                if 2 <= len(words) <= 4:
                    # Check if first letter of each word is uppercase
                    if all(word[0].isupper() if word else False for word in words):
                        name = heading_text
                        break
            if name:
                break
    
    return name


def extract_person_title(soup: BeautifulSoup, person_name: Optional[str] = None) -> Optional[str]:
    """Extract person's job title or role"""
    title = None
    
    # Try common title selectors
    title_selectors = [
        {'class': re.compile(r'title|role|position|job', re.I)},
        {'id': re.compile(r'title|role|position|job', re.I)},
        {'itemprop': 'jobTitle'},
        {'class': re.compile(r'profile-title|user-title|person-title|member-title|employee-title', re.I)},
    ]
    
    for selector in title_selectors:
        element = soup.find(['div', 'span', 'p', 'h2', 'h3'], selector)
        if element:
            text = element.get_text(strip=True)
            if 20 <= len(text) <= 100:  # Reasonable title length
                title = text
                break
    
    # Look for title near name
    if not title:
        name_element = soup.find(['h1', 'h2'], string=re.compile(r'[A-Z][a-z]+ [A-Z][a-z]+'))
        if name_element:
            next_sibling = name_element.find_next_sibling(['p', 'div', 'span'])
            if next_sibling:
                text = next_sibling.get_text(strip=True)
                if 20 <= len(text) <= 100:
                    title = text
    
    # Try finding title in team/staff sections (common on company websites)
    if not title:
        team_sections = soup.find_all(['section', 'div'], 
                                     attrs={'class': re.compile(r'team|staff|about|people|members', re.I)})
        for section in team_sections:
            # Look for headings that might be names, then find title nearby
            headings = section.find_all(['h1', 'h2', 'h3', 'h4'])
            for heading in headings:
                heading_text = heading.get_text(strip=True)
                words = heading_text.split()
                # If this looks like a name, check next element for title
                if 2 <= len(words) <= 4 and all(word[0].isupper() if word else False for word in words):
                    # Look for title in nearby elements
                    next_elements = heading.find_next_siblings(['p', 'div', 'span'], limit=3)
                    for elem in next_elements:
                        text = elem.get_text(strip=True)
                        # Check if it looks like a job title (not too long, contains common title words)
                        if 10 <= len(text) <= 80:
                            title_keywords = ['director', 'manager', 'lead', 'head', 'chief', 'president', 
                                            'vice', 'officer', 'specialist', 'analyst', 'engineer', 'developer',
                                            'designer', 'consultant', 'coordinator', 'executive']
                            if any(keyword in text.lower() for keyword in title_keywords):
                                title = text
                                break
                    if title:
                        break
            if title:
                break
    
    return title


def is_person_specific_text(text: str, person_name: Optional[str] = None) -> bool:
    """
    Check if text is about a person, not about a company
    
    Args:
        text: Text to check
        person_name: Optional person's name to verify the text is about them
        
    Returns:
        True if text appears to be person-specific, False if it's company description
    """
    text_lower = text.lower()
    
    # Company description indicators (negative)
    company_keywords = [
        'our company', 'we are', 'we provide', 'our services', 'our products',
        'founded in', 'established in', 'headquartered', 'based in',
        'company offers', 'organization', 'business', 'enterprise',
        'solutions provider', 'industry leader', 'market leader',
        'since 19', 'since 20', 'founded', 'established'
    ]
    
    # Check if text is clearly company description
    company_score = sum(1 for keyword in company_keywords if keyword in text_lower)
    if company_score >= 2:  # Multiple company keywords = likely company description
        return False
    
    # Person-specific indicators (positive)
    person_keywords = [
        'he', 'she', 'his', 'her', 'has been', 'has worked', 'experience',
        'background', 'education', 'degree', 'career', 'expertise',
        'specializes', 'focuses on', 'passionate about'
    ]
    
    person_score = sum(1 for keyword in person_keywords if keyword in text_lower)
    
    # If person_name is provided, check if name appears in text
    if person_name:
        name_parts = person_name.lower().split()
        name_in_text = any(part in text_lower for part in name_parts if len(part) > 2)
        if name_in_text and person_score > 0:
            return True
        if name_in_text and company_score == 0:
            return True  # Name present and no company keywords = likely person-specific
    
    # If no person_name, rely on person keywords vs company keywords
    if person_score > company_score:
        return True
    
    # Default: if it doesn't look like company description, assume it's person-specific
    return company_score == 0


def extract_person_location(soup: BeautifulSoup) -> Optional[str]:
    """Extract person's location"""
    location = None
    
    # Try common location selectors
    location_selectors = [
        {'class': re.compile(r'location|address|city|country', re.I)},
        {'id': re.compile(r'location|address|city|country', re.I)},
        {'itemprop': 'address'},
        {'class': re.compile(r'profile-location|user-location', re.I)},
    ]
    
    for selector in location_selectors:
        element = soup.find(['div', 'span', 'p'], selector)
        if element:
            text = element.get_text(strip=True)
            if 5 <= len(text) <= 100:
                location = text
                break
    
    return location


def extract_personal_bio(soup: BeautifulSoup, person_name: Optional[str] = None) -> Optional[str]:
    """Extract personal biography/description text using BeautifulSoup
    
    Args:
        soup: BeautifulSoup object of the page or section
        person_name: Optional name of the person to help focus extraction
    """
    bio = None
    
    # Skip meta descriptions - they usually contain company info, not personal bio
    # Only use if person_name is provided and name appears in the description
    if person_name:
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        if meta_desc and meta_desc.get('content'):
            content = meta_desc.get('content').strip()
            # Only use if it mentions the person's name and doesn't look like company description
            name_parts = person_name.lower().split()
            content_lower = content.lower()
            if any(part in content_lower for part in name_parts if len(part) > 2):
                # Check if it's not just company description
                company_keywords = ['company', 'organization', 'founded', 'established', 'services', 'products', 'solutions']
                if not any(keyword in content_lower for keyword in company_keywords):
                    if len(content) > 50:
                        bio = content
                        if len(bio) > 1000:
                            return bio[:1000]
                        return bio
    
    # Try LinkedIn-specific selectors
    linkedin_selectors = [
        {'class': re.compile(r'text-body-medium|pv-text-details|inline-show-more-text', re.I)},
        {'data-test-id': re.compile(r'about', re.I)},
        {'class': re.compile(r'core-section-container|break-words', re.I)},
    ]
    
    for selector in linkedin_selectors:
        elements = soup.find_all(['div', 'section', 'span'], selector)
        for element in elements:
            text = element.get_text(separator=' ', strip=True)
            if len(text) > 100:
                bio = text
                break
        if bio:
            break
    
    # Try common bio/about sections with more specific patterns
    bio_selectors = [
        {'id': re.compile(r'bio|biography|about|summary', re.I)},
        {'class': re.compile(r'bio|biography|about-me|about-me-section|person-bio', re.I)},
        {'id': 'about'},
        {'class': re.compile(r'profile|profile-content|profile-bio', re.I)},
        {'id': 'summary'},
        {'class': re.compile(r'summary|intro|introduction', re.I)},
        {'itemprop': 'description'},
        {'data-section': re.compile(r'about|bio', re.I)},
    ]
    
    for selector in bio_selectors:
        section = soup.find('section', selector) or soup.find('div', selector) or soup.find('article', selector)
        if section:
            text = section.get_text(separator=' ', strip=True)
            if len(text) > 100:  # Only use substantial content
                bio = text
                break
    
    # Try finding content in main/article tags
    if not bio:
        main_content = soup.find('main') or soup.find('article') or soup.find('div', {'role': 'main'})
        if main_content:
            # Get all paragraphs from main content
            paragraphs = main_content.find_all('p')
            bio_texts = []
            for p in paragraphs[:8]:  # Limit to first 8 paragraphs
                text = p.get_text(strip=True)
                if len(text) > 50 and len(text) < 500:  # Reasonable paragraph length
                    bio_texts.append(text)
            if bio_texts:
                bio = ' '.join(bio_texts)
    
    # Try finding bio near name/title headings
    if not bio:
        # Look for headings that might indicate bio section
        headings = soup.find_all(['h1', 'h2', 'h3'], string=re.compile(r'about|bio|summary|introduction', re.I))
        for heading in headings:
            # Get following paragraphs or divs
            next_elements = heading.find_next_siblings(['p', 'div', 'section'], limit=5)
            bio_texts = []
            for elem in next_elements:
                text = elem.get_text(separator=' ', strip=True)
                if len(text) > 50:
                    bio_texts.append(text)
            if bio_texts:
                bio = ' '.join(bio_texts)
                break
    
    # Try finding content after name/title (common pattern) - MOST IMPORTANT for person-specific info
    if not bio:
        # If person_name is provided, search for that specific name
        if person_name:
            name_parts = person_name.strip().split()
            if len(name_parts) >= 2:
                first_name = name_parts[0]
                last_name = name_parts[-1]
                # Look for headings containing the person's name
                name_pattern = re.compile(re.escape(first_name) + r'.*?' + re.escape(last_name), re.I)
                name_headings = soup.find_all(['h1', 'h2', 'h3', 'h4'], string=name_pattern)
                
                for heading in name_headings:
                    # Get parent container
                    parent = heading.find_parent(['div', 'section', 'article', 'li'])
                    if parent:
                        # Get paragraphs and text near the name
                        paragraphs = parent.find_all('p', limit=5)
                        bio_texts = []
                        for p in paragraphs:
                            text = p.get_text(strip=True)
                            # Filter out company descriptions
                            if len(text) > 50 and is_person_specific_text(text, person_name):
                                bio_texts.append(text)
                        if bio_texts:
                            bio = ' '.join(bio_texts)
                            break
                
                # Also try finding text immediately after the name
                if not bio:
                    name_elements = soup.find_all(string=name_pattern)
                    for name_elem in name_elements:
                        # Get the parent and look for bio text nearby
                        parent = name_elem.find_parent(['div', 'section', 'article', 'li', 'p'])
                        if parent:
                            # Get all text in this container
                            container_text = parent.get_text(separator=' ', strip=True)
                            # Extract text after the person's name
                            name_index = container_text.lower().find(person_name.lower())
                            if name_index >= 0:
                                # Get text after the name
                                text_after_name = container_text[name_index + len(person_name):].strip()
                                # Remove common prefixes and get meaningful content
                                text_after_name = re.sub(r'^[,\-:\s]+', '', text_after_name)
                                if len(text_after_name) > 100 and is_person_specific_text(text_after_name, person_name):
                                    bio = text_after_name[:1500]  # Limit length
                                    break
        else:
            # Fallback: look for any name pattern
            name_or_title = soup.find(['h1', 'h2'], string=re.compile(r'^[A-Z][a-z]+ [A-Z]', re.M))
            if name_or_title:
                # Get parent container and find description
                parent = name_or_title.find_parent(['div', 'section', 'article'])
                if parent:
                    paragraphs = parent.find_all('p', limit=5)
                    bio_texts = []
                    for p in paragraphs:
                        text = p.get_text(strip=True)
                        if len(text) > 50 and is_person_specific_text(text):
                            bio_texts.append(text)
                    if bio_texts:
                        bio = ' '.join(bio_texts)
    
    # Try finding bio in team/staff sections (common on company websites)
    # Only if person_name is provided to ensure we get person-specific info
    if not bio and person_name:
        team_sections = soup.find_all(['section', 'div'], 
                                     attrs={'class': re.compile(r'team|staff|about|people|members|bio', re.I)})
        name_parts = person_name.lower().split()
        
        for section in team_sections:
            section_text = section.get_text().lower()
            # Only process sections that mention the person's name
            if any(part in section_text for part in name_parts if len(part) > 2):
                # Look for paragraphs or divs that contain bio information
                bio_elements = section.find_all(['p', 'div'], limit=10)
                bio_texts = []
                for elem in bio_elements:
                    text = elem.get_text(strip=True)
                    # Look for substantial text that might be a bio
                    if len(text) > 100 and len(text) < 1000:
                        # Filter: must be person-specific, not company description
                        if is_person_specific_text(text, person_name):
                            bio_texts.append(text)
                            if len(bio_texts) >= 3:  # Get a few paragraphs
                                break
                if bio_texts:
                    bio = ' '.join(bio_texts)
                    break
    
    # Fallback: try first substantial paragraphs in body (only if person_name provided)
    if not bio and person_name:
        paragraphs = soup.find_all('p')
        bio_texts = []
        for p in paragraphs[:10]:  # Check first 10 paragraphs
            text = p.get_text(strip=True)
            if len(text) > 100 and len(text) < 1000:  # Substantial but not too long
                # Only include if it's person-specific
                if is_person_specific_text(text, person_name):
                    bio_texts.append(text)
                    if len(bio_texts) >= 3:  # Get at least 3 paragraphs
                        break
        if bio_texts:
            bio = ' '.join(bio_texts)
    
    # Clean up bio if found
    if bio:
        # Remove excessive whitespace and newlines
        bio = re.sub(r'\s+', ' ', bio)
        bio = re.sub(r'\n+', ' ', bio)
        # Remove common unwanted patterns
        bio = re.sub(r'See more|See less|Show more|Show less', '', bio, flags=re.I)
        # Remove company description patterns that might have slipped through
        bio = re.sub(r'\b(our company|we are|we provide|our services|our products|founded in|established in)\b[^.]*\.', '', bio, flags=re.I)
        # Limit length but keep it substantial
        if len(bio) > 2000:
            # Try to cut at sentence boundary
            sentences = re.split(r'[.!?]+\s+', bio)
            bio = ''
            for sentence in sentences:
                if len(bio + sentence) < 2000:
                    bio += sentence + '. '
                else:
                    break
            bio = bio.strip()
        if len(bio) > 2000:
            bio = bio[:2000] + '...'
    
    return bio


def format_personal_bio(scraped_data: Dict[str, Optional[str]]) -> str:
    """
    Format scraped personal bio information into a readable format with proper spacing
    
    Args:
        scraped_data: Dictionary containing scraped personal bio information
        
    Returns:
        Formatted string with proper spacing
    """
    if scraped_data.get('error'):
        return f"Error scraping personal bio: {scraped_data['error']}\n\nPlease add bio manually."
    
    bio_parts = []
    
    if scraped_data.get('name'):
        bio_parts.append(f"Name: {scraped_data['name']}")
    
    if scraped_data.get('title'):
        bio_parts.append(f"Title: {scraped_data['title']}")
    
    if scraped_data.get('location'):
        bio_parts.append(f"Location: {scraped_data['location']}")
    
    # Add spacing before bio description
    if scraped_data.get('bio'):
        if bio_parts:
            bio_parts.append("")  # Empty line for spacing
        bio_parts.append(f"Description:\n{scraped_data['bio']}")
    
    if not bio_parts:
        return "No personal bio information could be scraped from the website.\n\nPlease add bio manually."
    
    return "\n".join(bio_parts)

