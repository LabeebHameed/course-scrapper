from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from rapidfuzz import fuzz, process
import time
import pandas as pd
from urllib.parse import urljoin
import re

# -------------------------------
# User Input
# -------------------------------
college_to_search = "AMALA COLLEGE OF NURSING, THRISSUR"
DEBUG_MODE = True  # Set to True to see detailed error messages

# -------------------------------
# Setup WebDriver
# -------------------------------
options = webdriver.ChromeOptions()
options.add_argument("--start-maximized")
options.add_argument("--disable-blink-features=AutomationControlled")
options.add_experimental_option("excludeSwitches", ["enable-automation"])
options.add_experimental_option('useAutomationExtension', False)
driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

wait = WebDriverWait(driver, 15)
all_courses = []  # Final data storage

def handle_popups(driver):
    """Handle any popups or overlay elements that might appear"""
    popup_selectors = [
        ".modal .close",
        ".popup .close", 
        ".overlay .close",
        "button[aria-label='Close']",
        "button.close",
        ".newsletter-popup .close",
        ".promo-popup .close",
        "[data-dismiss='modal']",
        ".modal-close",
        "button:contains('×')",
        "button:contains('Close')",
        ".fa-times",
        ".fa-close"
    ]
    
    for selector in popup_selectors:
        try:
            if "contains" in selector:
                # Use XPath for text-based selection
                xpath_selector = "//button[contains(text(), '×')] | //button[contains(text(), 'Close')]"
                popup_close = driver.find_element(By.XPATH, xpath_selector)
            else:
                popup_close = driver.find_element(By.CSS_SELECTOR, selector)
            
            if popup_close.is_displayed():
                print("   🚫 Found popup, closing it...")
                driver.execute_script("arguments[0].click();", popup_close)
                time.sleep(1)
                return True
        except:
            continue
    return False

def wait_for_element_and_handle_popups(driver, wait, selector, timeout=15):
    """Wait for element while handling any popups that appear"""
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            # Check for popups first
            handle_popups(driver)
            
            # Try to find the element
            element = driver.find_element(By.CSS_SELECTOR, selector)
            if element.is_displayed():
                return element
        except:
            pass
        
        time.sleep(0.5)
    
    raise Exception(f"Element {selector} not found after {timeout} seconds")

def clean_text(text):
    """Clean extracted text by removing HTML artifacts and extra whitespace"""
    if not text:
        return ""
    
    # Remove common HTML artifacts and navigation elements
    text = re.sub(r'\([\d,\.KM]+\s+Views?\)', '', text)  # Remove view counts like "(18.2K Views)"
    text = re.sub(r'\([\d,]+\s+Reviews?\)', '', text)  # Remove review counts
    text = re.sub(r'\d+\.\d+\s*\([\d,]+\s+Reviews?\)', '', text)  # Remove ratings with reviews
    text = re.sub(r'Compare\s*', '', text)  # Remove "Compare" text
    text = re.sub(r'Check Details\s*', '', text)  # Remove "Check Details" text
    text = re.sub(r'\d+\s+Viewed\s*', '', text)  # Remove "X Viewed" text
    text = re.sub(r'\d+\s+Courses?\s*', '', text)  # Remove "X Courses" text
    text = re.sub(r'1st Yr Fees\s*', '', text)  # Remove "1st Yr Fees" text
    text = re.sub(r'\s+', ' ', text)  # Replace multiple whitespace with single space
    
    return text.strip()

def clean_college_name(text):
    """
    Aggressively clean college name text for accurate fuzzy matching.
    Removes common web artifacts that pollute college names.
    """
    if not text:
        return ""
    
    # Start with basic cleaning
    cleaned = clean_text(text)
    
    # Remove rating scores and review counts (more aggressive patterns)
    cleaned = re.sub(r'\d+\.\d+\s*(?:out of \d+)?\s*(?:stars?)?', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\(\s*\d+[\.,]?\d*[KM]?\s*(?:Reviews?|Ratings?)\s*\)', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\d+[\.,]?\d*[KM]?\s*(?:Reviews?|Ratings?)', '', cleaned, flags=re.IGNORECASE)
    
    # Remove view counts and engagement metrics
    cleaned = re.sub(r'\(\s*\d+[\.,]?\d*[KM]?\s*Views?\s*\)', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\d+[\.,]?\d*[KM]?\s*Views?', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\d+\s*(?:people\s*)?viewed', '', cleaned, flags=re.IGNORECASE)
    
    # Remove location duplicates (e.g., "IIM Mumbai, Mumbai" -> "IIM Mumbai")
    words = cleaned.split()
    if len(words) > 2:
        # Check if last word is repeated in the name
        last_word = words[-1].lower().strip(',')
        if any(last_word in word.lower() for word in words[:-1]):
            cleaned = ' '.join(words[:-1])
    
    # Remove common web artifacts and call-to-action text
    artifacts = [
        r'Apply Now\s*',
        r'Get Details\s*',
        r'Check Eligibility\s*',
        r'Download Brochure\s*',
        r'Compare\s*',
        r'Save\s*',
        r'Shortlist\s*',
        r'More Info\s*',
        r'Visit Website\s*',
        r'Contact\s*',
        r'Enquire Now\s*',
        r'Featured\s*',
        r'Sponsored\s*',
        r'Ad\s*',
        r'Verified\s*',
        r'Top\s*',
        r'Best\s*(?=\s|$)',  # Only remove "Best" if it's at the end or followed by space
        r'Rank\s*#?\d+\s*',
        r'#\d+\s*',
        r'Est\.\s*\d{4}\s*',
        r'Estd\.\s*\d{4}\s*',
        r'Since\s*\d{4}\s*'
    ]
    
    for artifact in artifacts:
        cleaned = re.sub(artifact, '', cleaned, flags=re.IGNORECASE)
    
    # Remove extra punctuation and normalize spaces
    cleaned = re.sub(r'[,;|•·\-]+\s*$', '', cleaned)  # Remove trailing punctuation
    cleaned = re.sub(r'^\s*[,;|•·\-]+', '', cleaned)  # Remove leading punctuation
    cleaned = re.sub(r'\s*[,;|•·]\s*', ' ', cleaned)  # Replace separators with spaces
    cleaned = re.sub(r'\s+', ' ', cleaned)  # Normalize whitespace
    
    # Remove common suffixes that might interfere with matching (but be very conservative)
    # Only remove these if they're truly at the end and don't affect the core name
    suffixes_to_remove = [
        r',?\s*India\s*$',
        r',?\s*Campus\s*$'
    ]
    
    original_cleaned = cleaned
    for suffix in suffixes_to_remove:
        test_clean = re.sub(suffix, '', cleaned, flags=re.IGNORECASE).strip()
        # Only apply if it doesn't make the name too short or generic
        if (len(test_clean) >= 5 and 
            test_clean.lower() not in ['iim', 'iit', 'nit', 'iiit']):
            cleaned = test_clean
    
    # Final cleanup
    cleaned = cleaned.strip()
    
    # If cleaning made the text too short or empty, return original cleaned version
    if len(cleaned) < 3:
        return original_cleaned.strip()
    
    return cleaned

def find_best_college_match(search_query, college_candidates, min_score_threshold=70):
    """
    Enhanced college matching with multi-stage fuzzy matching and validation.
    
    Args:
        search_query (str): The college name to search for
        college_candidates (list): List of tuples (raw_text, element)
        min_score_threshold (int): Minimum acceptable fuzzy match score
        
    Returns:
        tuple: (best_match_info, confidence_level) or (None, 'no_match')
    """
    if not college_candidates:
        return None, 'no_candidates'
    
    # Clean the search query
    clean_query = clean_college_name(search_query)
    print(f"   🧹 Cleaned search query: '{search_query}' -> '{clean_query}'")
    
    # Prepare cleaned candidates with their original data
    cleaned_candidates = []
    for i, (raw_text, element) in enumerate(college_candidates):
        cleaned_text = clean_college_name(raw_text)
        if cleaned_text:  # Only include non-empty cleaned names
            cleaned_candidates.append({
                'index': i,
                'raw_text': raw_text,
                'cleaned_text': cleaned_text,
                'element': element
            })
            print(f"   🧹 Candidate {i+1}: '{raw_text}' -> '{cleaned_text}'")
    
    if not cleaned_candidates:
        return None, 'no_valid_candidates'
    
    print(f"   📊 Evaluating {len(cleaned_candidates)} cleaned candidates...")
    
    # Stage 1: Exact match on cleaned text (highest confidence)
    for candidate in cleaned_candidates:
        if candidate['cleaned_text'].lower() == clean_query.lower():
            print(f"   ✅ EXACT MATCH found: {candidate['cleaned_text']}")
            return {
                'candidate': candidate,
                'score': 100.0,
                'match_type': 'exact',
                'raw_text': candidate['raw_text']
            }, 'high_confidence'
    
    # Stage 2: Multiple fuzzy matching algorithms for robustness
    scoring_methods = [
        ('token_sort_ratio', fuzz.token_sort_ratio),
        ('token_set_ratio', fuzz.token_set_ratio),
        ('ratio', fuzz.ratio),
        ('partial_ratio', fuzz.partial_ratio)
    ]
    
    candidate_scores = []
    
    for candidate in cleaned_candidates:
        scores = {}
        for method_name, scorer in scoring_methods:
            score = scorer(clean_query, candidate['cleaned_text'])
            scores[method_name] = score
        
        # Calculate weighted composite score (token_sort_ratio gets highest weight)
        composite_score = (
            scores['token_sort_ratio'] * 0.4 +
            scores['token_set_ratio'] * 0.3 +
            scores['ratio'] * 0.2 +
            scores['partial_ratio'] * 0.1
        )
        
        candidate_scores.append({
            'candidate': candidate,
            'composite_score': composite_score,
            'individual_scores': scores,
            'raw_text': candidate['raw_text']
        })
        
        print(f"   📈 {candidate['cleaned_text']}: {composite_score:.1f} "
              f"(sort:{scores['token_sort_ratio']}, set:{scores['token_set_ratio']}, "
              f"ratio:{scores['ratio']}, partial:{scores['partial_ratio']})")
    
    # Sort by composite score
    candidate_scores.sort(key=lambda x: x['composite_score'], reverse=True)
    
    if not candidate_scores:
        return None, 'no_scores'
    
    best_match = candidate_scores[0]
    best_score = best_match['composite_score']
    
    # Stage 3: Confidence assessment and validation
    if best_score < min_score_threshold:
        print(f"   ❌ Best score {best_score:.1f} below threshold {min_score_threshold}")
        return None, 'score_too_low'
    
    # Stage 4: Check for ambiguous results (multiple high-scoring matches)
    if len(candidate_scores) > 1:
        second_best_score = candidate_scores[1]['composite_score']
        score_gap = best_score - second_best_score
        
        print(f"   📊 Score gap: {score_gap:.1f} (best: {best_score:.1f}, second: {second_best_score:.1f})")
        
        # If the gap is too small, it's ambiguous
        if score_gap < 10 and best_score < 95:
            print(f"   ⚠️  Ambiguous match detected (gap: {score_gap:.1f})")
            # In ambiguous cases, prefer exact word matches
            query_words = set(clean_query.lower().split())
            
            for candidate_score in candidate_scores[:2]:  # Check top 2
                candidate_words = set(candidate_score['candidate']['cleaned_text'].lower().split())
                if query_words.issubset(candidate_words) or candidate_words.issubset(query_words):
                    print(f"   ✅ Resolved ambiguity with word-level match: {candidate_score['candidate']['cleaned_text']}")
                    best_match = candidate_score
                    best_score = candidate_score['composite_score']
                    break
    
    # Stage 5: Determine confidence level
    confidence = 'low_confidence'
    if best_score >= 85:
        confidence = 'high_confidence'
    elif best_score >= 65:
        confidence = 'medium_confidence'
    
    print(f"   🎯 BEST MATCH: '{best_match['candidate']['cleaned_text']}' "
          f"(score: {best_score:.1f}, confidence: {confidence})")
    
    return {
        'candidate': best_match['candidate'],
        'score': best_score,
        'match_type': 'fuzzy',
        'raw_text': best_match['raw_text'],
        'individual_scores': best_match['individual_scores']
    }, confidence

def extract_course_name(text):
    """Extract clean course name from text"""
    if not text:
        return ""
    
    # Clean the text first
    cleaned = clean_text(text)
    
    # Split by common separators and take the first meaningful part
    parts = re.split(r'[₹\-\(\)]', cleaned)
    course_name = parts[0].strip()
    
    # Remove common prefixes/suffixes
    course_name = re.sub(r'^(Courses?\s*&\s*Fees?|Course)\s*', '', course_name, flags=re.IGNORECASE)
    
    # If course name is still just fees info, try to extract degree from URL or text
    if not course_name or re.match(r'^[\d\s\-₹,\.]+$', course_name):
        # Try to find degree patterns like B.Com, M.Sc, etc.
        degree_match = re.search(r'\b(B\.[A-Za-z]+|M\.[A-Za-z]+|BA|MA|BSc|MSc|BCom|MCom)\b', text, re.IGNORECASE)
        if degree_match:
            return degree_match.group(1).upper()
    
    return course_name if len(course_name) > 2 else "General Course"

def extract_fees(text, prefer_current_year=True):
    """Extract clean fee amount from text, preferring current year fees"""
    if not text:
        return ""
    
    # Look for fee patterns like ₹X,XXX or ₹X.XX lakhs
    fee_pattern = r'₹[\d,]+(?:\.\d+)?(?:\s*-\s*₹?[\d,]+(?:\.\d+)?)?'
    matches = re.findall(fee_pattern, text)
    
    if matches:
        # If prefer current year, avoid fees that mention previous years
        current_year = 2025
        if prefer_current_year:
            for match in matches:
                # Check if this fee is associated with outdated info
                surrounding_text = text[max(0, text.find(match)-50):text.find(match)+len(match)+50]
                if not re.search(r'(2023|2024|In 20\d{2}\s*-\s*20\d{2})', surrounding_text):
                    fee = re.sub(r'\s+', ' ', match).strip()
                    return fee
        
        # If no current year fee found, take the first one
        fee = matches[0]
        fee = re.sub(r'\s+', ' ', fee).strip()
        return fee
    
    return ""

def extract_all_course_categories(driver, wait):
    """Extract all course categories available on the page"""
    categories = []
    
    # Handle any popups first
    handle_popups(driver)
    
    # Look for category tabs or filters
    category_selectors = [
        ".course-filter a",
        ".course-tab a", 
        ".category-tab a",
        "nav a[href*='course']",
        ".nav-tabs a",
        "button[data-course-type]",
        "a[data-category]"
    ]
    
    for selector in category_selectors:
        try:
            category_elements = driver.find_elements(By.CSS_SELECTOR, selector)
            if category_elements:
                print(f"   📂 Found {len(category_elements)} category tabs using: {selector}")
                for elem in category_elements:
                    text = elem.text.strip()
                    href = elem.get_attribute("href") or ""
                    if text and len(text) > 2 and ("course" in href.lower() or "program" in href.lower()):
                        categories.append({
                            "name": text,
                            "element": elem,
                            "url": href
                        })
                        print(f"     📁 Found category: {text}")
                break
        except:
            continue
    
    return categories

def extract_courses_from_current_page(driver):
    """Extract course information from the current page"""
    courses = []
    
    # Look for course links on the current page
    all_links = driver.find_elements(By.CSS_SELECTOR, "a")
    
    for link in all_links:
        try:
            href = link.get_attribute("href") or ""
            text = link.text.strip()
            
            # Look for course links that contain fees and course details
            if ("courses-fees" in href and
                ("slug=" in href or "course" in href) and
                ("₹" in text or "lakhs" in text.lower() or "fees" in text.lower() or
                 re.search(r'\d+\s+Courses?\s*>?', text, re.IGNORECASE))):
                
                # Extract course name from URL slug
                course_name = extract_course_name(text)
                if course_name == "General Course" or not course_name:
                    url_match = re.search(r'slug=([^&]+)', href)
                    if url_match:
                        slug = url_match.group(1).replace('-', ' ').title()
                        slug = re.sub(r'\b(Bachelor Of|Master Of)\b', lambda m: m.group(1).upper(), slug)
                        course_name = slug
                
                courses.append({
                    "name": course_name,
                    "url": href,
                    "count": text,
                    "fees": extract_fees(text),
                    "eligibility": "",
                    "application_date": ""
                })
                
        except Exception as e:
            continue
    
    return courses

def extract_specialization_name(text):
    """Extract clean specialization name from text"""
    if not text:
        return ""
    
    # Clean the text
    cleaned = clean_text(text)
    
    # Split by newlines and take the first line (usually the specialization name)
    lines = cleaned.split('\n')
    spec_name = lines[0].strip()
    
    # Remove ratings and other artifacts
    spec_name = re.sub(r'\d+\.\d+\s*', '', spec_name)  # Remove ratings like "4.5"
    spec_name = re.sub(r'^[\d\s]*', '', spec_name)  # Remove leading numbers
    spec_name = re.sub(r'\(.*?Views?\)\s*', '', spec_name)  # Remove view counts like "(18.2K Views)"
    spec_name = re.sub(r'^\(\s*K\s*Views?\)\s*', '', spec_name)  # Remove "(K Views)" prefix
    spec_name = re.sub(r'^\(\s*[\d,\.KM]+\s*Views?\)\s*', '', spec_name)  # Remove any view count pattern
    
    return spec_name.strip() if len(spec_name.strip()) > 2 else ""

def extract_application_date(text):
    """Extract application date from text"""
    if not text:
        return ""
    
    # Look for date patterns like "DD MMM - DD MMM YYYY"
    date_pattern = r'\d{1,2}\s+[A-Za-z]{3,9}\s*-\s*\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}'
    match = re.search(date_pattern, text)
    
    if match:
        return match.group(0).strip()
    
    return ""

def extract_course_links(cell):
    """Extract course links from a table cell with better error handling"""
    try:
        # Try multiple selectors for course links
        selectors = [
            "a[href*='courses-fees']",
            "a[href*='course']", 
            "a",
            ".course-name a",
            "div a"
        ]
        
        for selector in selectors:
            try:
                link_elem = cell.find_element(By.CSS_SELECTOR, selector)
                href = link_elem.get_attribute("href")
                if href and ('course' in href.lower() or 'fees' in href.lower()):
                    # Make sure it's a full URL
                    if not href.startswith('http'):
                        href = urljoin("https://collegedunia.com", href)
                    return href
            except:
                continue
        return None
    except Exception as e:
        print(f"   ⚠ Error extracting course link: {e}")
        return None

def extract_specializations(driver, wait):
    """Extract specializations from course detail page with improved data cleaning"""
    specializations = []
    try:
        # Wait for page to load completely with explicit wait
        wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        
        # Handle any popups that might appear
        handle_popups(driver)
        
        # Wait for tables to load
        try:
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "table, .course-table")))
        except:
            pass
        
        time.sleep(2)  # Small delay for dynamic content
        
        # Scroll down to load any lazy-loaded content and check for "Load More" buttons
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(1)
        
        # Handle popups again after scrolling
        handle_popups(driver)
        
        # Try to click "Load More" or "View All" buttons if they exist
        load_more_selectors = [
            "button:contains('Load More')",
            "button:contains('View All')",
            "a:contains('Load More')",
            "a:contains('View All')",
            ".load-more",
            ".view-all",
            "button[data-load-more]"
        ]
        
        for selector in load_more_selectors:
            try:
                if "contains" in selector:
                    # Use XPath for text-based selection
                    xpath_selector = f"//button[contains(text(), 'Load More')] | //button[contains(text(), 'View All')] | //a[contains(text(), 'Load More')] | //a[contains(text(), 'View All')]"
                    load_more_btn = driver.find_element(By.XPATH, xpath_selector)
                else:
                    load_more_btn = driver.find_element(By.CSS_SELECTOR, selector)
                
                if load_more_btn.is_displayed():
                    print("   📄 Found 'Load More' button, clicking to get all data...")
                    driver.execute_script("arguments[0].click();", load_more_btn)
                    time.sleep(3)
                    handle_popups(driver)
                    break
            except:
                continue
        
        driver.execute_script("window.scrollTo(0, 0);")  # Scroll back to top
        
        # Try multiple selectors for specialization tables
        selectors = [
            "table.college-table tbody tr",
            "table tbody tr",
            ".course-list tr",
            ".specialization-table tr",
            "tr[data-course]"
        ]
        
        spec_rows = []
        for selector in selectors:
            try:
                spec_rows = driver.find_elements(By.CSS_SELECTOR, selector)
                if spec_rows:
                    print(f"   📋 Found {len(spec_rows)} specialization rows using: {selector}")
                    break
            except:
                continue
        
        if not spec_rows:
            print("   ⚠ No specialization table found with any selector")
            return specializations
            
        for spec_row in spec_rows:
            try:
                spec_cols = spec_row.find_elements(By.TAG_NAME, "td")
                if len(spec_cols) >= 1:
                    # Extract raw text from each column
                    raw_col1 = spec_cols[0].text.strip() if len(spec_cols) > 0 else ""
                    raw_col2 = spec_cols[1].text.strip() if len(spec_cols) > 1 else ""
                    raw_col3 = spec_cols[2].text.strip() if len(spec_cols) > 2 else ""
                    
                    # Clean and extract meaningful data
                    spec_name = extract_specialization_name(raw_col1)
                    
                    # Extract fees with preference for current year
                    combined_text = raw_col1 + " " + raw_col2 + " " + raw_col3
                    spec_fees = extract_fees(combined_text, prefer_current_year=True)
                    
                    spec_eligibility = clean_text(raw_col3) if raw_col3 else ""
                    application_date = extract_application_date(combined_text)
                    
                    # Enhanced validation - skip rows that don't contain actual course data
                    skip_keywords = [
                        'tuition fees', 'admission fees', 'registration fees', 'other fee', 'yearly fees',
                        'admission from rank list', 'date of closing', 'publication of rank list',
                        'rank list', 'admission', 'closing', 'publication', 'session 2025',
                        'median package', 'student admitted', 'students placed', 'particulars', 'parameters',
                        'iit delhi', 'iit kanpur', 'iit kharagpur', 'indian institute of science',
                        'bits pilani', 'mit world peace', 'iima', 'counselling', 'fee payment issues',
                        'seat allocation', 'josaa', 'round', 'phase'
                    ]
                    
                    # Also check if it's a comparison row (contains other college names)
                    is_comparison = any(keyword in spec_name.lower() for keyword in 
                                      ['iit ', 'nit ', 'iiit ', 'bits ', 'vit ', 'manipal', 'srm'])
                    
                    if (spec_name and 
                        len(spec_name) > 2 and 
                        not any(keyword in spec_name.lower() for keyword in skip_keywords) and
                        not is_comparison and
                        not re.match(r'^[\d\s\-₹,\.]+$', spec_name)):  # Skip rows with only numbers/fees
                        
                        specializations.append({
                            "Name": spec_name,
                            "Fees": spec_fees,
                            "Eligibility": spec_eligibility,
                            "Application_Date": application_date
                        })
                        print(f"   ➝ {spec_name} | {spec_fees} | {spec_eligibility} | {application_date}")
                        
            except Exception as e:
                print(f"   ⚠ Error processing specialization row: {e}")
                continue
                
    except Exception as e:
        print(f"   ⚠ Error extracting specializations: {e}")
    
    return specializations

try:
    # Step 1: Open CollegeDunia
    print("🌐 Opening CollegeDunia...")
    driver.get("https://collegedunia.com")
    print("✅ Opened collegedunia")

    # Step 2: Wait for page to load completely and handle popups
    print("⏳ Waiting for page to load...")
    wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
    time.sleep(2)  # Give time for dynamic content
    
    # Handle any initial popups
    handle_popups(driver)
    time.sleep(1)

    # Step 3: Click search button
    print("🔍 Looking for search button...")
    try:
        search_button = wait.until(
            EC.element_to_be_clickable((By.ID, "js-desktop-header-search-toggle-btn"))
        )
        print("✅ Found search button")
        search_button.click()
        print("✅ Search button clicked")
    except Exception as e:
        print(f"❌ Error clicking search button: {e}")
        # Try alternative selectors
        try:
            search_button = driver.find_element(By.CSS_SELECTOR, "button[data-college_section_name='header']")
            search_button.click()
            print("✅ Search button clicked (alternative method)")
        except Exception as e2:
            print(f"❌ Alternative search button method failed: {e2}")
            raise e

    # Step 4: Wait for search input to appear
    print("⏳ Waiting for search input to appear...")
    try:
        search_input = wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "input.search-input"))
        )
        print("✅ Found search input")
    except Exception as e:
        print(f"❌ Error finding search input: {e}")
        # Try alternative selectors
        try:
            search_input = driver.find_element(By.CSS_SELECTOR, "input[placeholder*='Search for Colleges']")
            print("✅ Found search input (alternative method)")
        except Exception as e2:
            print(f"❌ Alternative search input method failed: {e2}")
            raise e

    # Step 5: Enter college name
    print(f"⌨️ Entering college name: {college_to_search}")
    search_input.clear()
    time.sleep(1)
    search_input.send_keys(college_to_search)
    time.sleep(1)
    search_input.send_keys(Keys.ENTER)
    print("✅ Search query entered")

    # Step 6: Wait for results with explicit wait
    print("⏳ Waiting for search results to load...")
    try:
        # Wait for the search results page to load (check URL change)
        wait.until(lambda driver: "e-search" in driver.current_url)
        print("✅ Search results page loaded")
        
        # Wait a bit more for dynamic content
        time.sleep(3)
        
        # Check if we have H3 elements (college names)
        h3_elements = driver.find_elements(By.CSS_SELECTOR, "h3")
        if h3_elements:
            print(f"✅ Found {len(h3_elements)} college results")
        else:
            print("⚠️ No H3 elements found, trying alternative selectors...")
            # Try alternative selectors
            alt_selectors = [".college-name", ".institute-name", "[data-college-name]"]
            for selector in alt_selectors:
                elements = driver.find_elements(By.CSS_SELECTOR, selector)
                if elements:
                    print(f"✅ Found {len(elements)} results with {selector}")
                    break
            else:
                print("❌ No college results found with any selector")
                driver.save_screenshot("no_results.png")
                print("📸 Screenshot saved as no_results.png")
                raise Exception("No college results found")
                
    except Exception as e:
        print(f"❌ Error waiting for search results: {e}")
        # Take screenshot to see what's on the page
        driver.save_screenshot("search_error.png")
        print("📸 Screenshot saved as search_error.png")
        raise e

    # Step 7: Grab all college names from search results with enhanced extraction
    print("🔍 Looking for college results...")
    college_elements = driver.find_elements(By.CSS_SELECTOR, "h3")
    colleges = [(elem.text.strip(), elem) for elem in college_elements if elem.text.strip()]

    if not colleges:
        print("❌ No colleges found in search results")
        print("🔍 Trying alternative selectors...")
        # Try alternative selectors
        alt_selectors = [
            ".college-name",
            ".institute-name", 
            ".university-name",
            "[data-college-name]",
            ".search-result-title"
        ]
        
        for selector in alt_selectors:
            try:
                alt_elements = driver.find_elements(By.CSS_SELECTOR, selector)
                if alt_elements:
                    colleges = [(elem.text.strip(), elem) for elem in alt_elements if elem.text.strip()]
                    print(f"✅ Found {len(colleges)} colleges using selector: {selector}")
                    break
            except:
                continue
        
        if not colleges:
            print("❌ No colleges found with any selector")
            driver.save_screenshot("no_colleges_found.png")
            print("📸 Screenshot saved as no_colleges_found.png")
            raise Exception("No colleges found in search results")
    
    print(f"📋 Found {len(colleges)} raw college results")
    
    # Display raw candidates for debugging
    print("📋 Raw candidates found:")
    for i, (raw_text, _) in enumerate(colleges[:10]):  # Show first 10
        print(f"   {i+1}. '{raw_text}'")
    if len(colleges) > 10:
        print(f"   ... and {len(colleges) - 10} more")
    
    # Step 8: Enhanced multi-stage fuzzy matching
    print("🎯 Finding best match with enhanced algorithm...")
    match_result, confidence = find_best_college_match(
        college_to_search, 
        colleges, 
        min_score_threshold=50
    )

    if match_result:
        matched_candidate = match_result['candidate']
        score = match_result['score']
        match_type = match_result['match_type']
        
        print(f"🎯 SELECTED: '{match_result['raw_text']}'")
        print(f"   📊 Score: {score:.1f} | Type: {match_type} | Confidence: {confidence}")
        
        if 'individual_scores' in match_result:
            scores = match_result['individual_scores']
            print(f"   📈 Detailed scores - Sort:{scores['token_sort_ratio']}, "
                  f"Set:{scores['token_set_ratio']}, Ratio:{scores['ratio']}, "
                  f"Partial:{scores['partial_ratio']}")
        
        # Use the matched candidate
        college_element = matched_candidate['element']
        index = matched_candidate['index']
        
        # Step 8.1: Additional validation for low-confidence matches
        if confidence == 'low_confidence':
            print("⚠️  LOW CONFIDENCE MATCH - Requesting user confirmation...")
            print(f"   🎯 Selected: '{match_result['raw_text']}'")
            print(f"   🔍 Searched for: '{college_to_search}'")
            print("   💡 Consider refining your search query if this doesn't look correct")
            
            # In production, you might want to prompt user for confirmation
            # For now, we'll proceed but log the concern
            
        elif confidence == 'medium_confidence':
            print("⚡ MEDIUM CONFIDENCE MATCH - Proceeding with caution...")

        # Step 9: Open matched college
        print("🖱️ Clicking on matched college...")
        try:
            # Use the college element from the matched candidate
            
            # Look for a clickable link within the college element
            try:
                link_element = college_element.find_element(By.CSS_SELECTOR, "a")
                link_url = link_element.get_attribute("href")
                print(f"🔗 Found college link: {link_url}")
                
                # Navigate directly to the college page
                driver.get(link_url)
                print("✅ College page opened")
                
            except:
                # If no link found, try clicking the element directly
                college_element.click()
                print("✅ College page opened (direct click)")
                
        except Exception as e:
            print(f"❌ Error clicking college: {e}")
            # Try JavaScript click
            try:
                driver.execute_script("arguments[0].click();", colleges[index][1])
                print("✅ College page opened (JavaScript click)")
            except Exception as e2:
                print(f"❌ JavaScript click also failed: {e2}")
                raise e2
    
    else:
        # No suitable match found - provide detailed feedback
        print("❌ NO SUITABLE MATCH FOUND")
        print(f"   🔍 Searched for: '{college_to_search}'")
        
        if not match_result:
            print(f"   📊 Reason: {confidence}")
            
            # Show what was available for debugging
            print("   📋 Available options were:")
            for i, (raw_text, _) in enumerate(colleges[:5]):  # Show first 5
                cleaned = clean_college_name(raw_text)
                print(f"      {i+1}. '{raw_text}' -> '{cleaned}'")
            
            if len(colleges) > 5:
                print(f"      ... and {len(colleges) - 5} more")
                
        print("   💡 Suggestions:")
        print("      - Check spelling of college name")
        print("      - Try using a shorter or more common name")
        print("      - Use official college name from their website")
        print("      - Try searching without location (e.g., 'IIM' instead of 'IIM Mumbai')")
        
        # Take a screenshot for debugging
        driver.save_screenshot("no_match_found.png")
        print("📸 Screenshot saved as no_match_found.png for debugging")
        
        raise Exception(f"No suitable college match found for '{college_to_search}'")

    # Step 10: Navigate to Courses & Fees section first
    print("📚 Looking for Courses & Fees section...")

    # Wait for the college page to load completely and handle popups
    wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
    time.sleep(2)
    handle_popups(driver)

    # Look for "Courses & Fees" link or section
    courses_fees_found = False
    try:
        # Try to find and click "Courses & Fees" link
        courses_fees_selectors = [
            "a[href*='courses-fees']",
            "a:contains('Courses & Fees')",
            "a:contains('Courses')",
            ".nav-link[href*='courses']",
            "nav a[href*='courses']"
        ]
        
        for selector in courses_fees_selectors:
            try:
                if "contains" in selector:
                    # Use XPath for text-based selection
                    xpath_selector = f"//a[contains(text(), 'Courses') and contains(text(), 'Fees')]"
                    courses_link = driver.find_element(By.XPATH, xpath_selector)
                else:
                    courses_link = driver.find_element(By.CSS_SELECTOR, selector)
                
                print(f"   🔗 Found Courses & Fees link: {courses_link.get_attribute('href')}")
                driver.execute_script("arguments[0].click();", courses_link)
                courses_fees_found = True
                break
            except:
                continue
        
        if courses_fees_found:
            print("✅ Navigated to Courses & Fees section")
            time.sleep(3)  # Wait for page to load
        else:
            print("⚠️ Could not find Courses & Fees link, trying to extract from current page")
            
    except Exception as e:
        print(f"⚠️ Error navigating to Courses & Fees: {e}")

    # Step 10.1: Check for course categories/tabs first
    print("🔍 Looking for course categories...")
    categories = extract_all_course_categories(driver, wait)
    
    # Now extract main courses from the courses & fees page
    print("🔍 Looking for main courses table...")
    main_courses = []

    # Look for ALL course links that lead to detailed specializations
    print("🔍 Looking for ALL course links...")
    
    # If categories found, process each category
    if categories:
        print(f"   📂 Processing {len(categories)} course categories...")
        for cat_idx, category in enumerate(categories):
            try:
                print(f"   📁 Processing category {cat_idx+1}: {category['name']}")
                
                # Click on the category tab
                driver.execute_script("arguments[0].click();", category['element'])
                time.sleep(2)
                handle_popups(driver)
                
                # Extract courses from this category
                category_courses = extract_courses_from_current_page(driver)
                for course in category_courses:
                    course['category'] = category['name']
                    main_courses.append(course)
                    
            except Exception as e:
                print(f"   ⚠ Error processing category {category['name']}: {e}")
                continue
    
    # Also try the general approach for any missed courses
    print("   🔍 Checking for additional courses...")
    
    # Target the specific table structure from the HTML you provided
    main_course_table_found = False
    try:
        # Look for the specific table with class "jsx-558956768 table-new table-striped"
        table_selector = "table.table-new.table-striped tbody tr, table.jsx-558956768 tbody tr"
        table_rows = driver.find_elements(By.CSS_SELECTOR, table_selector)
        print(f"   📋 Found {len(table_rows)} main course table rows")
        
        for row_idx, row in enumerate(table_rows):
            try:
                cells = row.find_elements(By.TAG_NAME, "td")
                if len(cells) >= 5:  # Should have Course, Fees, Eligibility, Application Date, Action
                    
                    # Extract course name from first cell's .course-name div
                    course_cell = cells[0]
                    course_name = ""
                    fees_text = ""
                    eligibility_text = ""
                    application_date = ""
                    course_url = ""
                    course_count = ""
                    
                    # Extract course name from .course-name div
                    try:
                        course_name_elem = course_cell.find_element(By.CSS_SELECTOR, ".course-name div")
                        course_name = course_name_elem.text.strip()
                    except:
                        # Fallback to data-csm-title attribute
                        course_name = course_cell.get_attribute("data-csm-title") or ""
                    
                    # Extract course count from the "X Courses" text
                    try:
                        course_count_elem = course_cell.find_element(By.CSS_SELECTOR, ".course-name .pointer")
                        course_count = course_count_elem.text.strip()
                    except:
                        pass
                    
                    # Extract fees from second cell's link
                    try:
                        fees_link = cells[1].find_element(By.CSS_SELECTOR, "a.table-fees")
                        fees_text = fees_link.text.strip()
                        course_url = fees_link.get_attribute("href") or ""
                    except:
                        pass
                    
                    # Extract eligibility from third cell
                    try:
                        eligibility_text = cells[2].text.strip()
                    except:
                        pass
                    
                    # Extract application date from fourth cell
                    try:
                        application_date = cells[3].text.strip()
                    except:
                        pass
                    
                    # Clean and validate the extracted data
                    if course_name and course_url and len(course_name) > 2:
                        course_name = clean_text(course_name)
                        fees_text = extract_fees(fees_text, prefer_current_year=True)
                        eligibility_text = clean_text(eligibility_text)
                        application_date = extract_application_date(application_date)
                        
                        main_courses.append({
                            "name": course_name,
                            "url": course_url,
                            "count": course_count,
                            "fees": fees_text,
                            "eligibility": eligibility_text,
                            "application_date": application_date
                        })
                        print(f"   🎓 Found main course: {course_name} ({course_count}) | Fees: {fees_text} | {course_url}")
                        main_course_table_found = True
                        
            except Exception as e:
                print(f"   ⚠ Error processing table row {row_idx}: {e}")
                continue
                
    except Exception as e:
        print(f"   ⚠ Error finding main courses table: {e}")

    # If no table-based courses found, fall back to link-based detection
    if not main_course_table_found:
        print("   🔍 No structured table found, using link-based detection...")
        
        # Target the specific fee links from the HTML structure
        fee_links = driver.find_elements(By.CSS_SELECTOR, "a.table-fees")
        print(f"   💰 Found {len(fee_links)} fee links")
        
        for link in fee_links:
            try:
                href = link.get_attribute("href") or ""
                text = link.text.strip()
                
                # Get the course name from the link's data attribute or parent cell
                course_name = link.get_attribute("data-csm-title") or ""
                
                if not course_name:
                    # Try to get from parent cell
                    parent_row = link.find_element(By.XPATH, "./ancestor::tr[1]")
                    first_cell = parent_row.find_element(By.TAG_NAME, "td")
                    course_name = first_cell.get_attribute("data-csm-title") or ""
                
                if course_name and href:
                    fees_text = extract_fees(text, prefer_current_year=True)
                    
                    main_courses.append({
                        "name": course_name,
                        "url": href,
                        "count": "",
                        "fees": fees_text,
                        "eligibility": "",
                        "application_date": ""
                    })
                    print(f"   🎓 Found main course from fee link: {course_name} | Fees: {fees_text} | {href}")

            except Exception as e:
                continue

    if not main_courses:
        print("❌ No main courses found on college page")
        driver.save_screenshot("no_main_courses_found.png")
        print("📸 Screenshot saved as no_main_courses_found.png")
        raise Exception("No main courses found")
    else:
        print(f"✅ Found {len(main_courses)} main courses to process")

        # Step 11: Process each main course link
        main_window = driver.current_window_handle
        for i, main_course in enumerate(main_courses):
            try:
                course_name = main_course["name"]
                course_url = main_course["url"]
                course_count = main_course["count"]
                course_fees = main_course["fees"]
                course_eligibility = main_course["eligibility"]
                course_app_date = main_course["application_date"]

                print(f"📚 Processing main course {i+1}/{len(main_courses)}: {course_name} ({course_count})")
                print(f"   🔗 Course URL: {course_url}")

                # Add main course data
                all_courses.append({
                    "Course": course_name,
                    "Fees": course_fees,
                    "Eligibility": course_eligibility,
                    "Application Date": course_app_date,
                    "Specializations": []
                })

                # Step 12: Visit the course detail page for specializations
                try:
                    # Open new tab for specializations
                    driver.execute_script("window.open(arguments[0]);", course_url)

                    # Wait for new tab to open
                    WebDriverWait(driver, 10).until(lambda d: len(d.window_handles) > 1)

                    # Switch to new tab
                    driver.switch_to.window(driver.window_handles[-1])

                    print(f"   🔍 Extracting specializations for {course_name}...")

                    # Extract specializations from the detailed course page
                    specializations = extract_specializations(driver, wait)
                    all_courses[-1]["Specializations"] = specializations

                    print(f"   ✅ Found {len(specializations)} specializations")

                except Exception as e:
                    print(f"   ⚠ Error processing course specializations: {e}")
                finally:
                    # Always return to main window and ensure cleanup
                    try:
                        current_handles = driver.window_handles
                        if len(current_handles) > 1:
                            # Close the current tab
                            driver.close()
                            # Switch back to main window if it still exists
                            if main_window in current_handles:
                                driver.switch_to.window(main_window)
                            else:
                                # Fallback to first available window
                                driver.switch_to.window(current_handles[0])
                        elif len(current_handles) == 1:
                            # Only one window left, make sure we're on it
                            driver.switch_to.window(current_handles[0])
                    except Exception as e:
                        print(f"   ⚠ Error during window cleanup: {e}")
                        # Emergency recovery
                        try:
                            current_handles = driver.window_handles
                            if current_handles:
                                driver.switch_to.window(current_handles[0])
                        except Exception as e2:
                            print(f"   ⚠ Emergency recovery failed: {e2}")

            except Exception as e:
                print(f"   ⚠ Error processing main course {i+1}: {e}")
                continue

except Exception as e:
    print(f"❌ Error during scraping: {e}")
    if DEBUG_MODE:
        import traceback
        print("🔍 Full error traceback:")
        traceback.print_exc()
        
        # Take a screenshot for debugging
        try:
            driver.save_screenshot("error_screenshot.png")
            print("📸 Screenshot saved as error_screenshot.png")
        except:
            pass
finally:
    if DEBUG_MODE:
        print("⏳ Waiting 10 seconds before closing browser for debugging...")
        time.sleep(10)
    else:
        time.sleep(2)
    driver.quit()
    print("🚪 Browser closed")

    # Process and save collected data
    print("\n📊 Final Collected Courses:")
    for course in all_courses:
        print(f"{course['Course']} - {len(course['Specializations'])} specializations")

    # Convert to DataFrame and save to CSV with improved data handling
    print("\n💾 Preparing clean data for CSV...")
    if all_courses:
        df_data = []
        for course in all_courses:
            if course['Specializations']:
                for spec in course['Specializations']:
                    # Use specialization's application date if available, otherwise course's
                    app_date = spec.get('Application_Date', '') or course.get('Application Date', '')
                    
                    row = {
                        'Main Course': course['Course'],
                        'Specialization': spec['Name'],
                        'Fees': spec['Fees'] or course['Fees'],  # Use spec fees if available, otherwise course fees
                        'Eligibility': spec['Eligibility'] or course['Eligibility'],
                        'Application Date': app_date
                    }
                    
                    # Only add rows with meaningful data
                    if row['Main Course'] and row['Specialization']:
                        df_data.append(row)
                        print(f"   ✓ {row['Main Course']} -> {row['Specialization']}")
            else:
                # Add course without specializations
                row = {
                    'Main Course': course['Course'],
                    'Specialization': 'General',
                    'Fees': course['Fees'],
                    'Eligibility': course['Eligibility'],
                    'Application Date': course['Application Date']
                }
                
                if row['Main Course']:
                    df_data.append(row)
                    print(f"   ✓ {row['Main Course']} (General)")

        if df_data:
            # Clean the data one more time before saving
            for row in df_data:
                for key, value in row.items():
                    if isinstance(value, str):
                        # Remove any remaining newlines and extra spaces
                        row[key] = re.sub(r'\s+', ' ', value).strip()
                        # Remove quotes that might break CSV format
                        row[key] = row[key].replace('"', '').replace("'", "")
            
            # Remove duplicates while preserving order
            seen = set()
            unique_df_data = []
            for row in df_data:
                # Create a tuple of the row values for duplicate detection
                row_tuple = tuple(row.values())
                if row_tuple not in seen:
                    seen.add(row_tuple)
                    unique_df_data.append(row)
            
            df = pd.DataFrame(unique_df_data)
            
            # Save with proper CSV formatting
            df.to_csv('college_courses.csv', index=False, encoding='utf-8', quoting=1)
            print(f"✅ Clean data saved to college_courses.csv ({len(df)} rows, {len(df_data)-len(unique_df_data)} duplicates removed)")
            
            # Show sample of clean data
            print("\n📄 Sample of clean data:")
            print(df.head(5).to_string(index=False))
            
            # Show summary by main course
            print("\n📊 Data Summary by Main Course:")
            summary = df.groupby('Main Course').size().reset_index(name='Specialization Count')
            print(summary.to_string(index=False))
            
        else:
            print("⚠️ No valid data to save")
    else:
        print("⚠️ No courses collected")

