#!/usr/bin/env python3
"""
mainAPI.py - Integrated College Search and Course Extraction
==========================================================

This script combines the functionality of nameApi.py and courceApi.py:
1. Search for colleges by name using the global search API
2. Extract college IDs from search results
3. Fetch detailed course and fee information for each college

Author: Senior Software Architect
Date: 2025-09-13
"""

import requests
import json
import pandas as pd
from datetime import datetime
import re
import time
import os
from rapidfuzz import fuzz, process
from dateutil import parser


def load_college_data_from_excel(excel_file_path, college_column="College Name", aishe_column="Aishe Code"):
    """
    Load college names and AISHE codes from Excel spreadsheet using pandas
    
    Args:
        excel_file_path: Path to the Excel file (.xlsx)
        college_column: Name of the column containing college names
        aishe_column: Name of the column containing AISHE codes
        
    Returns:
        list: List of tuples (college_name, aishe_code) or empty list if error
    """
    print(f"📁 Loading college data from Excel file: {excel_file_path}")
    
    try:
        # Check if file exists
        if not os.path.exists(excel_file_path):
            print(f"❌ Error: Excel file not found at path: {excel_file_path}")
            return []
        
        # Check file extension
        if not excel_file_path.lower().endswith(('.xlsx', '.xls')):
            print(f"❌ Error: File must be an Excel file (.xlsx or .xls), got: {excel_file_path}")
            return []
        
        # Load Excel file into DataFrame
        print("🔄 Reading Excel file...")
        df = pd.read_excel(excel_file_path)
        
        # Check if DataFrame is empty
        if df.empty:
            print("❌ Error: Excel file is empty")
            return []
        
        print(f"📊 Excel file loaded successfully with {len(df)} rows and {len(df.columns)} columns")
        print(f"📋 Available columns: {list(df.columns)}")
        
        # Check if specified columns exist
        missing_columns = []
        final_college_column = college_column
        final_aishe_column = aishe_column
        
        # Check college name column
        if college_column not in df.columns:
            print(f"❌ Warning: Column '{college_column}' not found in Excel file")
            # Try common alternative column names
            alternative_names = [
                'college_name', 'College_Name', 'COLLEGE NAME', 'college name',
                'name', 'Name', 'NAME', 'institution', 'Institution', 'INSTITUTION',
                'college', 'College', 'COLLEGE'
            ]
            
            for alt_name in alternative_names:
                if alt_name in df.columns:
                    print(f"💡 Found alternative college column '{alt_name}', using it instead")
                    final_college_column = alt_name
                    break
            else:
                missing_columns.append(college_column)
        
        # Check AISHE code column
        if aishe_column not in df.columns:
            print(f"❌ Warning: Column '{aishe_column}' not found in Excel file")
            # Try common alternative AISHE column names
            aishe_alternatives = [
                'aishe_code', 'AISHE_CODE', 'Aishe_Code', 'AISHE Code',
                'aishe', 'AISHE', 'code', 'Code', 'CODE'
            ]
            
            for alt_name in aishe_alternatives:
                if alt_name in df.columns:
                    print(f"💡 Found alternative AISHE column '{alt_name}', using it instead")
                    final_aishe_column = alt_name
                    break
            else:
                missing_columns.append(aishe_column)
        
        if missing_columns:
            print(f"❌ Error: Required columns not found: {missing_columns}")
            print(f"💡 Available columns: {list(df.columns)}")
            return [], None
        
        # Extract college data
        college_data = []
        for index, row in df.iterrows():
            college_name = str(row[final_college_column]).strip()
            aishe_code = str(row[final_aishe_column]).strip()
            
            # Skip empty or invalid entries
            if not college_name or college_name.lower() in ['nan', 'none', '']:
                continue
            if not aishe_code or aishe_code.lower() in ['nan', 'none', '']:
                print(f"⚠️ Warning: Missing AISHE code for '{college_name}', skipping...")
                continue
            
            college_data.append((college_name, aishe_code))
        
        # Remove duplicates while preserving order
        seen = set()
        unique_college_data = []
        for college_name, aishe_code in college_data:
            key = (college_name, aishe_code)
            if key not in seen:
                seen.add(key)
                unique_college_data.append((college_name, aishe_code))
        
        print(f"✅ Successfully loaded {len(unique_college_data)} unique college entries")
        
        if len(college_data) != len(unique_college_data):
            duplicates_removed = len(college_data) - len(unique_college_data)
            print(f"🗑️ Removed {duplicates_removed} duplicate entries")
        
        # Show preview of first few college entries
        preview_count = min(5, len(unique_college_data))
        print(f"📋 Preview of first {preview_count} college entries:")
        for i, (name, aishe) in enumerate(unique_college_data[:preview_count], 1):
            print(f"   {i}. {name} (AISHE: {aishe})")
        
        if len(unique_college_data) > preview_count:
            print(f"   ... and {len(unique_college_data) - preview_count} more")
        
        # Also return the full DataFrame for additional college data
        return unique_college_data, df
        
    except FileNotFoundError:
        print(f"❌ Error: Excel file not found: {excel_file_path}")
        return [], None
    except PermissionError:
        print(f"❌ Error: Permission denied accessing file: {excel_file_path}")
        return [], None
    except Exception as e:
        print(f"❌ Error loading Excel file: {str(e)}")
        print(f"💡 Please ensure the file is a valid Excel file and not currently open in another application")
        return [], None


# Global course ID counter for tracking auto-increment per AISHE code
course_id_counters = {}

def ensure_results_folder():
    """
    Create results folder if it doesn't exist
    
    Returns:
        str: Path to results folder
    """
    results_folder = "results"
    if not os.path.exists(results_folder):
        os.makedirs(results_folder)
        print(f"📁 Created results folder: {results_folder}")
    return results_folder




def create_result_entry(searched_item, aishe_code, status, data_found=None, error_message="", courses_count=0):
    """
    Create a standardized result entry for status tracking
    
    Args:
        searched_item: Original college name from Excel
        aishe_code: AISHE code from Excel
        status: 'Success', 'Not Found', or 'Error'
        data_found: College information found (if any)
        error_message: Error details (if applicable)
        courses_count: Number of courses found (if successful)
        
    Returns:
        dict: Standardized result entry
    """
    return {
        'Searched_Item': searched_item,
        'AISHE_Code': aishe_code,
        'Status': status,
        'College_Found': data_found.get('name', '') if data_found else '',
        'College_ID': data_found.get('id', '') if data_found else '',
        'Location': data_found.get('location', '') if data_found else '',
        'Courses_Count': courses_count,
        'Error_Message': error_message,
        'Timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

def generate_course_id(aishe_code):
    """
    Generate a unique course ID in format: "${AISHE Code}-${Auto Increment From 001}"
    
    Args:
        aishe_code: AISHE code from Excel (e.g., "C-6498")
        
    Returns:
        str: Unique course ID (e.g., "C-6498-001")
    """
    if aishe_code not in course_id_counters:
        course_id_counters[aishe_code] = 0
    
    course_id_counters[aishe_code] += 1
    counter = course_id_counters[aishe_code]
    
    return f"{aishe_code}-{counter:03d}"


def parse_date_string(date_str):
    """
    Parse date string to ISO format for MongoDB
    
    Args:
        date_str: Date string from API
        
    Returns:
        str: ISO formatted date string or empty string if invalid
    """
    if not date_str or date_str == "null":
        return ""
    
    try:
        # Try to parse the date string
        parsed_date = parser.parse(str(date_str))
        return parsed_date.isoformat()
    except (ValueError, TypeError):
        # If parsing fails, return empty string
        return ""


def extract_numeric_fee(fee_text):
    """
    Extract numeric fee amount from fee text
    
    Args:
        fee_text: Fee text from API
        
    Returns:
        int: Numeric fee amount or 0 if not parseable
    """
    if not fee_text or fee_text == "null":
        return 0
    
    # If it's already a number
    if isinstance(fee_text, (int, float)):
        return int(fee_text)
    
    # If it's a string, extract numbers
    fee_str = str(fee_text).strip()
    if not fee_str or fee_str.lower() in ['null', 'none', '0']:
        return 0
    
    # Remove currency symbols and extract numbers
    numeric_match = re.search(r'[\d,]+', fee_str.replace('₹', '').replace('INR', '').replace(',', ''))
    if numeric_match:
        try:
            return int(numeric_match.group().replace(',', ''))
        except ValueError:
            return 0
    
    return 0


def create_fee_structure(fee_data, duration_text=""):
    """
    Create fee structure array for MongoDB schema
    
    Args:
        fee_data: Fee data from API
        duration_text: Course duration text
        
    Returns:
        list: Fee structure array for MongoDB
    """
    fee_structure = []
    
    # Extract base fee amount
    base_fee = extract_numeric_fee(fee_data.get('amount', 0))
    
    if not base_fee:
        return []
    
    # Try to determine number of years from duration
    years = 1
    if duration_text:
        year_match = re.search(r'(\d+)\s*year', duration_text.lower())
        if year_match:
            years = int(year_match.group(1))
    
    # If we have year-wise data, use it; otherwise create single year entry
    if 'year_wise' in fee_data and isinstance(fee_data['year_wise'], list):
        # Use year-wise data if available
        for year_data in fee_data['year_wise']:
            year_entry = {
                "year": str(year_data.get('year', '1')),
                "fee": str(year_data.get('fee', base_fee)),
                "application": str(year_data.get('application_fee', 0)),
                "other": str(year_data.get('other_fee', 0)),
                "total": str(year_data.get('total_fee', year_data.get('fee', base_fee)))
            }
            fee_structure.append(year_entry)
    else:
        # Create single year entry with base fee
        estimated_application_fee = max(1000, int(base_fee * 0.02))  # 2% of base fee or ₹1000
        estimated_other_fee = max(5000, int(base_fee * 0.1))  # 10% of base fee or ₹5000
        total_fee = base_fee + estimated_application_fee + estimated_other_fee
        
        year_entry = {
            "year": "1",
            "fee": str(base_fee),
            "application": str(estimated_application_fee),
            "other": str(estimated_other_fee),
            "total": str(total_fee)
        }
        fee_structure.append(year_entry)
        
        # If multi-year course, replicate for other years
        for year_num in range(2, years + 1):
            year_entry = {
                "year": str(year_num),
                "fee": str(base_fee),
                "application": "0",  # Usually only first year
                "other": str(estimated_other_fee),
                "total": str(base_fee + estimated_other_fee)
            }
            fee_structure.append(year_entry)
    
    return fee_structure


def create_course_description(course_data):
    """
    Create a meaningful course description from available API data
    
    Args:
        course_data: Course data from API
        
    Returns:
        str: Generated course description
    """
    description_parts = []
    
    # Get basic course information
    course_name = course_data.get('display_name', course_data.get('short_head', ''))
    course_level = course_data.get('level', '')
    duration = course_data.get('duration', '').strip()
    eligibility = course_data.get('eligibility', '')
    course_type = course_data.get('type', 'Full Time')
    degree_type = course_data.get('degree_could_be', '')
    
    # Stream information
    stream_data = course_data.get('stream_data', {})
    stream_name = stream_data.get('name', '') if stream_data else ''
    
    sub_stream_data = course_data.get('sub_stream_data', {})
    sub_stream_name = sub_stream_data.get('name', '') if sub_stream_data else ''
    
    # Build description
    if course_name:
        if course_level:
            description_parts.append(f"A {course_level.lower()} level program in {course_name}")
        else:
            description_parts.append(f"A program in {course_name}")
    
    # Add stream information
    if stream_name and stream_name != 'General':
        if sub_stream_name and sub_stream_name != 'General' and sub_stream_name != stream_name:
            description_parts.append(f"specializing in {stream_name} with focus on {sub_stream_name}")
        else:
            description_parts.append(f"specializing in {stream_name}")
    
    # Add duration and type
    duration_info = []
    if duration:
        duration_info.append(f"Duration: {duration}")
    if course_type:
        duration_info.append(f"Mode: {course_type}")
    if degree_type and degree_type != course_type:
        duration_info.append(f"Format: {degree_type}")
    
    if duration_info:
        description_parts.append(". ".join(duration_info))
    
    # Add eligibility
    if eligibility:
        description_parts.append(f"Eligibility: {eligibility}")
    
    # Add ranking info if available
    ranking_data = course_data.get('ranking_data', {})
    if ranking_data and ranking_data.get('rank') and ranking_data.get('agency'):
        rank = ranking_data.get('rank')
        agency = ranking_data.get('agency')
        total = ranking_data.get('total', '')
        if total:
            description_parts.append(f"Ranked #{rank} out of {total} by {agency}")
        else:
            description_parts.append(f"Ranked #{rank} by {agency}")
    
    # Add reviews info if available
    reviews_count = course_data.get('reviews_count')
    course_rating = course_data.get('course_rating')
    if reviews_count and course_rating:
        description_parts.append(f"Student Rating: {course_rating}/5 based on {reviews_count} reviews")
    
    # Join all parts
    if description_parts:
        return ". ".join(description_parts) + "."
    else:
        return f"A comprehensive program offering quality education and career opportunities."


def transform_course_to_mongodb_format(course_data, college_info, aishe_code):
    """
    Transform API course data to MongoDB course schema format
    
    Args:
        course_data: Course data from API
        college_info: College information
        aishe_code: AISHE code for ID generation
        
    Returns:
        dict: MongoDB-formatted course document
    """
    # Generate unique course ID
    course_id = generate_course_id(aishe_code)
    
    # Extract main course information
    title = course_data.get('display_name', course_data.get('short_head', 'Unknown Course'))
    
    # Create description from available information since API doesn't provide dedicated description
    description = create_course_description(course_data)
    
    program_type = course_data.get('type', 'Full Time')
    duration = course_data.get('duration', '')
    eligibility = course_data.get('eligibility', '')
    course_level = course_data.get('level', '')
    
    # Extract fees and create fee structure
    fees_data = course_data.get('fees_data', {})
    base_fee = extract_numeric_fee(fees_data.get('amount', 0))
    fee_structure = create_fee_structure(fees_data, duration)
    
    # Extract admission dates
    admission = course_data.get('admission', {})
    application_start = parse_date_string(admission.get('admission_start_date', ''))
    application_end = parse_date_string(admission.get('admission_end_date', ''))
    
    # Determine course type and category
    course_type = ""
    if 'bachelor' in title.lower() or course_level.lower() == 'ug':
        course_type = "UG"
    elif 'master' in title.lower() or course_level.lower() == 'pg':
        course_type = "PG"
    elif 'phd' in title.lower() or 'doctorate' in title.lower():
        course_type = "PhD"
    else:
        course_type = course_level
    
    # Determine category from course name
    category = ""
    title_lower = title.lower()
    if any(word in title_lower for word in ['engineering', 'technology', 'computer']):
        category = "Engineering"
    elif any(word in title_lower for word in ['science', 'physics', 'chemistry', 'biology']):
        category = "Science"
    elif any(word in title_lower for word in ['arts', 'literature', 'humanities']):
        category = "Arts"
    elif any(word in title_lower for word in ['commerce', 'business', 'management']):
        category = "Commerce"
    elif any(word in title_lower for word in ['medicine', 'medical', 'nursing']):
        category = "Medical"
    
    # Create MongoDB document
    mongodb_course = {
        "id": course_id,
        "title": title,
        "description": description,
        "collegeId": aishe_code,
        "programType": program_type,
        "duration": duration,
        "eligibilityCriteria": eligibility,
        "fee": base_fee,
        "syllabusOutline": "",
        "isActive": True,
        "applicationStart": application_start,
        "applicationEnd": application_end,
        "subtitle": "",  # Will be filled with specialization name
        "type": course_type,
        "category": category,
        "feeStructure": fee_structure,
        "rating": "4.0",
        "image": "",
        "prerequisites": eligibility,  # Use eligibility as prerequisites
        "outcomes": ""
    }
    
    return mongodb_course


def evaluate_and_select_best_college(search_term, colleges_found, min_score=50):
    """
    Evaluate all college results and select the best match using fuzzy matching
    
    Args:
        search_term: Original search query
        colleges_found: List of college dictionaries from search results
        min_score: Minimum fuzzy match score to consider (0-100)
        
    Returns:
        tuple: (best_college_dict, confidence_score) or (None, 0) if no good match
    """
    if not colleges_found:
        return None, 0
    
    print(f"🎯 Evaluating {len(colleges_found)} colleges for best match to: '{search_term}'")
    
    # Create choice set: extract names and calculate scores
    choice_set = []
    for i, college in enumerate(colleges_found):
        college_name = college.get('name', 'Unknown')
        
        # Calculate multiple similarity scores for robust matching
        scores = {
            'ratio': fuzz.ratio(search_term.lower(), college_name.lower()),
            'partial_ratio': fuzz.partial_ratio(search_term.lower(), college_name.lower()),
            'token_sort_ratio': fuzz.token_sort_ratio(search_term.lower(), college_name.lower()),
            'token_set_ratio': fuzz.token_set_ratio(search_term.lower(), college_name.lower())
        }
        
        # Special handling for acronyms - check if search term appears in college name
        acronym_bonus = 0
        if len(search_term) <= 10 and search_term.upper() in college_name.upper():
            acronym_bonus = 30  # Bonus for exact acronym match
            print(f"      🎯 Acronym match found: '{search_term}' in '{college_name}'")
        
        # Weighted average score (token_set_ratio is most reliable for college names)
        base_score = (
            scores['ratio'] * 0.2 +
            scores['partial_ratio'] * 0.2 +
            scores['token_sort_ratio'] * 0.3 +
            scores['token_set_ratio'] * 0.3
        )
        
        final_score = min(100, base_score + acronym_bonus)  # Cap at 100
        
        choice_set.append({
            'index': i,
            'college': college,
            'name': college_name,
            'score': final_score,
            'detailed_scores': scores
        })
        
        print(f"   📊 [{i}] {college_name[:50]}... → Score: {final_score:.1f}")
    
    # Sort by score (highest first)
    choice_set.sort(key=lambda x: x['score'], reverse=True)
    
    # Select best match
    best_match = choice_set[0]
    
    if best_match['score'] >= min_score:
        print(f"✅ Best match: {best_match['name']} (Score: {best_match['score']:.1f})")
        print(f"   📈 Detailed scores: {best_match['detailed_scores']}")
        return best_match['college'], best_match['score']
    else:
        print(f"⚠️ No good match found. Best score: {best_match['score']:.1f} (minimum: {min_score})")
        print(f"   📋 Best candidate: {best_match['name']}")
        return None, best_match['score']


def clean_fee_amount(fee_text):
    """Clean and standardize fee amounts (from extract_courses_from_api.py)"""
    if not fee_text or fee_text == "null":
        return ""
    
    # If it's already a number, format it
    if isinstance(fee_text, (int, float)):
        if fee_text == 0:
            return ""
        return f"₹{fee_text:,}"
    
    # If it's a string, clean it
    fee_text = str(fee_text).strip()
    if not fee_text or fee_text.lower() in ['null', 'none', '0']:
        return ""
    
    # Add ₹ symbol if not present
    if not fee_text.startswith('₹') and not fee_text.startswith('INR'):
        # Check if it's just a number
        if fee_text.replace(',', '').replace('.', '').isdigit():
            return f"₹{fee_text}"
        else:
            return f"₹{fee_text}"
    
    return fee_text


def extract_courses_from_response(course_data_json, college_info, aishe_code):
    """
    Extract structured course information from API response and transform to MongoDB format
    
    Args:
        course_data_json: Raw course API response JSON
        college_info: College information dictionary
        aishe_code: AISHE code for the college
        
    Returns:
        List of MongoDB-formatted course dictionaries
    """
    college_name = college_info.get('name', 'Unknown College')
    print(f"🔄 Processing course data for: {college_name} (AISHE: {aishe_code})")
    
    # Extract course data from the response
    course_section = course_data_json.get('course_data', {})
    courses_list = course_section.get('courses', [])
    total_expected = course_section.get('course_count', 0)
    
    print(f"📚 Found {len(courses_list)} courses in course_data section")
    print(f"📊 Expected total: {total_expected} courses")
    
    all_mongodb_courses = []
    
    for course in courses_list:
        try:
            # Check if course has specializations/streams
            streams = course.get('streams', [])
            
            if streams:
                # Course has specializations
                main_course_name = course.get('display_name', course.get('short_head', 'Unknown Course'))
                print(f"   📋 Processing {main_course_name} with {len(streams)} specializations...")
                
                for stream in streams:
                    try:
                        # Create a modified course object with stream-specific data
                        course_with_stream = course.copy()
                        
                        # Update fees data with stream-specific fees if available
                        if 'fees_data' in stream:
                            course_with_stream['fees_data'] = stream['fees_data']
                        
                        # IMPORTANT: Override sub_stream_data with the actual stream name for specializations
                        # This prevents using the main course's sub_stream_data for all specializations
                        stream_name = stream.get('name', 'General')
                        course_with_stream['sub_stream_data'] = {
                            'name': stream_name,
                            'id': stream.get('id', '')
                        }
                        
                        # Transform to MongoDB format
                        mongodb_course = transform_course_to_mongodb_format(
                            course_with_stream, college_info, aishe_code
                        )
                        
                        # Set specialization as subtitle
                        mongodb_course['subtitle'] = stream_name
                        
                        # Update title to include specialization
                        if stream_name and stream_name != 'General':
                            mongodb_course['title'] = f"{main_course_name} - {stream_name}"
                        
                        all_mongodb_courses.append(mongodb_course)
                        
                        print(f"     ✓ {stream_name} | Fee: ₹{mongodb_course['fee']:,}")
                        
                    except Exception as e:
                        print(f"     ⚠️ Error processing specialization: {e}")
                        continue
            else:
                # Course without specializations
                main_course_name = course.get('display_name', course.get('short_head', 'Unknown Course'))
                print(f"   📋 Processing {main_course_name} (no specializations)")
                
                # Transform to MongoDB format
                mongodb_course = transform_course_to_mongodb_format(
                    course, college_info, aishe_code
                )
                
                # Set general subtitle
                mongodb_course['subtitle'] = 'General'
                
                all_mongodb_courses.append(mongodb_course)
                
                print(f"     ✓ General | Fee: ₹{mongodb_course['fee']:,}")
                
        except Exception as e:
            print(f"   ⚠️ Error processing course: {e}")
            continue
    
    print(f"✅ Extracted {len(all_mongodb_courses)} MongoDB course documents from {college_name}")
    return all_mongodb_courses


def export_courses_to_json(all_mongodb_courses, filename=None):
    """
    Export course data to JSON file for MongoDB insertion
    
    Args:
        all_mongodb_courses: List of MongoDB-formatted course dictionaries
        filename: Optional custom filename
        
    Returns:
        str: Path to saved JSON file
    """
    if not all_mongodb_courses:
        print("❌ No courses to export!")
        return ""
    
    if not filename:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results_folder = ensure_results_folder()
        filename = os.path.join(results_folder, f"mongodb_courses_{timestamp}.json")
    
    print(f"\n📊 Preparing JSON export for MongoDB...")
    
    # Remove duplicates based on course ID
    print("🧹 Removing duplicates...")
    
    original_count = len(all_mongodb_courses)
    seen_ids = set()
    unique_courses = []
    
    for course in all_mongodb_courses:
        course_id = course.get('id', '')
        if course_id and course_id not in seen_ids:
            seen_ids.add(course_id)
            unique_courses.append(course)
        elif not course_id:
            print(f"⚠️ Warning: Course without ID found: {course.get('title', 'Unknown')}")
    
    removed_count = original_count - len(unique_courses)
    if removed_count > 0:
        print(f"   🗑️ Removed {removed_count} duplicate entries")
    
    # Data validation and cleanup
    print("🔍 Validating and cleaning data...")
    validated_courses = []
    
    for course in unique_courses:
        try:
            # Ensure required fields are present
            if not course.get('id'):
                print(f"⚠️ Skipping course without ID: {course.get('title', 'Unknown')}")
                continue
            
            if not course.get('title'):
                print(f"⚠️ Skipping course without title: ID {course.get('id', 'Unknown')}")
                continue
            
            # Clean and validate data types
            validated_course = course.copy()
            
            # Ensure fee is numeric
            if not isinstance(validated_course.get('fee'), (int, float)):
                validated_course['fee'] = 0
            
            # Ensure boolean fields are boolean
            validated_course['isActive'] = bool(validated_course.get('isActive', True))
            
            # Ensure dates are properly formatted or empty
            for date_field in ['applicationStart', 'applicationEnd']:
                date_value = validated_course.get(date_field, '')
                if date_value and not isinstance(date_value, str):
                    validated_course[date_field] = str(date_value)
            
            # Ensure fee structure is properly formatted
            fee_structure = validated_course.get('feeStructure', [])
            if not isinstance(fee_structure, list):
                validated_course['feeStructure'] = []
            
            validated_courses.append(validated_course)
            
        except Exception as e:
            print(f"⚠️ Error validating course {course.get('id', 'Unknown')}: {e}")
            continue
    
    print(f"✅ Validated {len(validated_courses)} courses for export")
    
    try:
        # Save to JSON file with proper formatting
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(validated_courses, f, indent=2, ensure_ascii=False, default=str)
        
        print(f"💾 MongoDB-ready JSON saved to: {filename}")
        print(f"📊 Total course documents: {len(validated_courses)}")
        
        # Display summary
        print("\n📈 Course Summary:")
        print("=" * 50)
        
        # College breakdown
        college_summary = {}
        for course in validated_courses:
            college_id = course.get('collegeId', 'Unknown')
            college_summary[college_id] = college_summary.get(college_id, 0) + 1
        
        print("📋 Courses by College (AISHE Code):")
        for college_id, count in sorted(college_summary.items()):
            print(f"   - {college_id}: {count} courses")
        
        # Course type breakdown
        type_summary = {}
        for course in validated_courses:
            course_type = course.get('type', 'Unknown')
            type_summary[course_type] = type_summary.get(course_type, 0) + 1
        
        print(f"\n📋 Courses by Type:")
        for course_type, count in sorted(type_summary.items(), key=lambda x: x[1], reverse=True):
            print(f"   - {course_type}: {count} courses")
        
        # Fee analysis
        print(f"\n💰 Fee Analysis:")
        print("=" * 40)
        fees = [course.get('fee', 0) for course in validated_courses if course.get('fee', 0) > 0]
        if fees:
            avg_fee = sum(fees) / len(fees)
            min_fee = min(fees)
            max_fee = max(fees)
            print(f"  Average Fee: ₹{avg_fee:,.0f}")
            print(f"  Min Fee: ₹{min_fee:,}")
            print(f"  Max Fee: ₹{max_fee:,}")
            print(f"  Courses with fee data: {len(fees)}/{len(validated_courses)}")
        else:
            print("  No fee information available")
        
        # Category breakdown
        category_summary = {}
        for course in validated_courses:
            category = course.get('category', 'Uncategorized')
            if category:  # Only count non-empty categories
                category_summary[category] = category_summary.get(category, 0) + 1
        
        if category_summary:
            print(f"\n📋 Courses by Category:")
            for category, count in sorted(category_summary.items(), key=lambda x: x[1], reverse=True):
                print(f"   - {category}: {count} courses")
        
        return filename
        
    except Exception as e:
        print(f"❌ Error saving JSON: {e}")
        return ""


def export_status_report(status_results, filename=None):
    """
    Export comprehensive status report to CSV for accountability
    
    Args:
        status_results: List of result dictionaries with status tracking
        filename: Optional custom filename
        
    Returns:
        str: Path to saved CSV file
    """
    if not status_results:
        print("❌ No status results to export!")
        return ""
    
    if not filename:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results_folder = ensure_results_folder()
        filename = os.path.join(results_folder, f"college_processing_status_report_{timestamp}.csv")
    
    print(f"\n📊 Generating comprehensive status report...")
    
    try:
        # Create DataFrame from status results
        df = pd.DataFrame(status_results)
        
        # Save to CSV
        df.to_csv(filename, index=False, encoding='utf-8')
        
        print(f"💾 Status report saved to: {filename}")
        print(f"📊 Total entries: {len(df)}")
        
        # Generate status summary
        print("\n📈 Processing Status Summary:")
        print("=" * 50)
        
        status_counts = df['Status'].value_counts()
        for status, count in status_counts.items():
            percentage = (count / len(df)) * 100
            print(f"   - {status}: {count} ({percentage:.1f}%)")
        
        # Show successful colleges with course counts
        successful = df[df['Status'] == 'Success']
        if not successful.empty:
            print(f"\n✅ Successfully Processed Colleges ({len(successful)}):")
            for _, row in successful.iterrows():
                print(f"   - {row['College_Found']}: {row['Courses_Count']} courses (AISHE: {row['AISHE_Code']})")
        
        # Show failed colleges
        failed = df[df['Status'] == 'Not Found']
        if not failed.empty:
            print(f"\n⚠️ Colleges Not Found ({len(failed)}):")
            for _, row in failed.head(10).iterrows():  # Show first 10
                print(f"   - {row['Searched_Item']} (AISHE: {row['AISHE_Code']})")
            if len(failed) > 10:
                print(f"   ... and {len(failed) - 10} more")
        
        # Show error cases
        errors = df[df['Status'] == 'Error']
        if not errors.empty:
            print(f"\n❌ Processing Errors ({len(errors)}):")
            for _, row in errors.head(10).iterrows():  # Show first 10
                error_msg = row['Error_Message'][:100] + "..." if len(row['Error_Message']) > 100 else row['Error_Message']
                print(f"   - {row['Searched_Item']}: {error_msg}")
            if len(errors) > 10:
                print(f"   ... and {len(errors) - 10} more")
        
        # Show total courses collected
        total_courses = df['Courses_Count'].sum()
        print(f"\n📚 Total MongoDB Course Documents: {total_courses}")
        
        return filename
        
    except Exception as e:
        print(f"❌ Error generating status report: {e}")
        return ""


def transform_college_to_mongodb_format(college_info, aishe_code, course_data_json=None, excel_data=None):
    """
    Transform college data to MongoDB college schema format
    
    Args:
        college_info: College information from search API
        aishe_code: AISHE code from Excel
        course_data_json: Optional course API response for additional data
        excel_data: Optional Excel row data for additional college info
        
    Returns:
        dict: MongoDB-formatted college document
    """
    # Extract basic college information
    college_name = college_info.get('name', 'Unknown College')
    college_id = aishe_code  # Use AISHE code as college ID
    location = college_info.get('location', '')
    
    # Extract state and district - prioritize Excel data, fallback to API location
    state = ""
    district = ""
    website = ""
    establish_year = 0
    college_type = ""
    management = ""
    university_name = ""
    university_type = ""
    
    # Primary source: Excel data
    if excel_data:
        state = str(excel_data.get('State', '')).strip()
        district = str(excel_data.get('District', '')).strip()
        website = str(excel_data.get('Website', '')).strip()
        
        establish_year_str = str(excel_data.get('Year Of Establishment', '0'))
        try:
            establish_year = int(establish_year_str) if establish_year_str.isdigit() else 0
        except (ValueError, TypeError):
            establish_year = 0
        
        college_type = str(excel_data.get('College Type', '')).strip()
        management = str(excel_data.get('Manegement', '')).strip()  # Note: keeping original spelling from Excel
        university_name = str(excel_data.get('University Name', '')).strip()
        university_type = str(excel_data.get('University Type', '')).strip()
    
    # Fallback: Parse location from API if Excel data is missing
    if not state and not district and location:
        # Try to extract state and district from API location string
        location_parts = [part.strip() for part in location.split(',')]
        if len(location_parts) >= 2:
            district = location_parts[0]
            state = location_parts[-1]
        elif len(location_parts) == 1:
            state = location_parts[0]
    
    # Create college description from available information
    description_parts = []
    if college_name and college_name != 'Unknown College':
        description_parts.append(f"{college_name} is a higher education institution")
        
        if college_type:
            description_parts.append(f"classified as a {college_type.lower()}")
        
        if management:
            description_parts.append(f"under {management.lower()} management")
        
        if university_name:
            description_parts.append(f"affiliated with {university_name}")
        
        if establish_year > 1800:  # Reasonable year check
            description_parts.append(f"established in {establish_year}")
        
        if state:
            description_parts.append(f"located in {state}")
    
    description = ". ".join(description_parts) + "." if description_parts else "A quality higher education institution."
    
    # Extract rating and review information from course data if available
    rating = "4.0"
    reviews = "0 Reviews"
    
    if course_data_json:
        course_section = course_data_json.get('course_data', {})
        courses_list = course_section.get('courses', [])
        
        # Try to extract college rating from first course
        if courses_list:
            first_course = courses_list[0]
            course_rating = first_course.get('course_rating')
            reviews_count = first_course.get('reviews_count')
            
            if course_rating:
                rating = str(course_rating)
            
            if reviews_count:
                reviews = f"{reviews_count} Reviews"
    
    # Calculate fee range from course data
    fee_range = ""
    if course_data_json:
        course_section = course_data_json.get('course_data', {})
        courses_list = course_section.get('courses', [])
        
        fees = []
        for course in courses_list:
            fees_data = course.get('fees_data', {})
            amount = fees_data.get('amount')
            if amount and isinstance(amount, (int, float)) and amount > 0:
                fees.append(amount)
        
        if fees:
            min_fee = min(fees)
            max_fee = max(fees)
            if min_fee == max_fee:
                fee_range = f"₹{min_fee:,} per year"
            else:
                fee_range = f"₹{min_fee:,} - ₹{max_fee:,} per year"
    
    # Extract address and phone number from basic_info
    address = ""
    phone_no = ""
    
    if course_data_json:
        basic_info = course_data_json.get('basic_info', {})
        
        # Extract address
        address_data = basic_info.get('address', {})
        if address_data:
            address = address_data.get('address', '')
            # Clean up HTML tags from address
            if address:
                address = re.sub(r'<[^>]+>', ' ', address)  # Remove HTML tags
                address = re.sub(r'\s+', ' ', address).strip()  # Clean up whitespace
        
        # Extract phone number
        phone_data = basic_info.get('phone_no', [])
        if phone_data and isinstance(phone_data, list):
            # Get the first phone number value
            for phone_entry in phone_data:
                if isinstance(phone_entry, dict) and phone_entry.get('value'):
                    phone_no = phone_entry.get('value', '').strip()
                    break
                elif isinstance(phone_entry, str) and phone_entry.strip():
                    phone_no = phone_entry.strip()
                    break
    
    # Create MongoDB college document
    mongodb_college = {
        "id": college_id,
        "name": college_name,
        "category": college_type,  # Using college type as category
        "state": state,
        "district": district,
        "website": website,
        "establishYear": establish_year,
        "type": college_type,
        "manegement": management,  # Note: keeping original spelling
        "universityName": university_name,
        "universityType": university_type,
        "description": description,
        "address": address,
        "phone_no": phone_no,
        "rating": rating,
        "reviews": reviews,
        "courses": [],  # Will be populated with course IDs
        "feeRange": fee_range,
        "isActive": True
    }
    
    return mongodb_college


def export_colleges_to_json(all_mongodb_colleges, filename=None):
    """
    Export college data to JSON file for MongoDB insertion
    
    Args:
        all_mongodb_colleges: List of MongoDB-formatted college dictionaries
        filename: Optional custom filename
        
    Returns:
        str: Path to saved JSON file
    """
    if not all_mongodb_colleges:
        print("❌ No colleges to export!")
        return ""
    
    if not filename:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results_folder = ensure_results_folder()
        filename = os.path.join(results_folder, f"mongodb_colleges_{timestamp}.json")
    
    print(f"\n📊 Preparing college JSON export for MongoDB...")
    
    # Remove duplicates based on college ID
    print("🧹 Removing duplicate colleges...")
    
    original_count = len(all_mongodb_colleges)
    seen_ids = set()
    unique_colleges = []
    
    for college in all_mongodb_colleges:
        college_id = college.get('id', '')
        if college_id and college_id not in seen_ids:
            seen_ids.add(college_id)
            unique_colleges.append(college)
        elif not college_id:
            print(f"⚠️ Warning: College without ID found: {college.get('name', 'Unknown')}")
    
    removed_count = original_count - len(unique_colleges)
    if removed_count > 0:
        print(f"   🗑️ Removed {removed_count} duplicate entries")
    
    print(f"✅ Validated {len(unique_colleges)} colleges for export")
    
    try:
        # Save to JSON file with proper formatting
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(unique_colleges, f, indent=2, ensure_ascii=False, default=str)
        
        print(f"💾 MongoDB-ready college JSON saved to: {filename}")
        print(f"📊 Total college documents: {len(unique_colleges)}")
        
        # Display summary
        print("\n📈 College Summary:")
        print("=" * 50)
        
        # State breakdown
        state_summary = {}
        for college in unique_colleges:
            state = college.get('state', 'Unknown')
            if state:
                state_summary[state] = state_summary.get(state, 0) + 1
        
        print("📋 Colleges by State:")
        for state, count in sorted(state_summary.items(), key=lambda x: x[1], reverse=True):
            print(f"   - {state}: {count} colleges")
        
        # Type breakdown
        type_summary = {}
        for college in unique_colleges:
            college_type = college.get('type', 'Unknown')
            if college_type:
                type_summary[college_type] = type_summary.get(college_type, 0) + 1
        
        print(f"\n📋 Colleges by Type:")
        for college_type, count in sorted(type_summary.items(), key=lambda x: x[1], reverse=True):
            print(f"   - {college_type}: {count} colleges")
        
        # Management breakdown
        mgmt_summary = {}
        for college in unique_colleges:
            mgmt = college.get('manegement', 'Unknown')
            if mgmt:
                mgmt_summary[mgmt] = mgmt_summary.get(mgmt, 0) + 1
        
        print(f"\n📋 Colleges by Management:")
        for mgmt, count in sorted(mgmt_summary.items(), key=lambda x: x[1], reverse=True):
            print(f"   - {mgmt}: {count} colleges")
        
        return filename
        
    except Exception as e:
        print(f"❌ Error saving college JSON: {e}")
        return ""


def search_colleges(search_term="AMALA COLLEGE OF NURSING, THRISSUR", country_id="2"):
    """
    Search for colleges using the global search API (from nameApi.py)
    
    Args:
        search_term: College name or search query
        country_id: Country ID (default: "2" for India)
        
    Returns:
        tuple: (json_data, colleges_found)
    """
    print(f"🔍 Searching for colleges: '{search_term}'")
    
    url = "https://collegedunia.com/web-api/nc/global-search"
    
    params = {
        "page_type": "in",
        "countryId": country_id,
        "term": search_term
    }
    
    headers = {
        "accept": "*/*",
        "accept-encoding": "gzip, deflate, br, zstd",
        "accept-language": "en-IN,en-GB;q=0.9,en-US;q=0.8,en;q=0.7",
        "cache-control": "max-age=0",
        "referer": "https://collegedunia.com/",
        "user-agent": "Mozilla/5.0 (Linux; Android 6.0; Nexus 5 Build/MRA58N) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Mobile Safari/537.36"
    }
    
    try:
        response = requests.get(url, params=params, headers=headers)
        
        if response.status_code == 200:
            print("✅ Search request successful!")
            json_data = response.json()
            
            # Skip JSON export - only keeping CSV output
            print(f"📊 Processing search response data...")
            
            # Analyze response structure
            print(f"📋 Response contains {len(json_data.keys()) if isinstance(json_data, dict) else 0} data fields")
            
            # Try to find results in common field names (including 'output' for this API)
            possible_result_fields = ['output', 'results', 'data', 'items', 'colleges', 'institutions']
            results_found = False
            colleges_found = []
            
            for field in possible_result_fields:
                if field in json_data:
                    print(f"📋 Found {len(json_data[field])} results in '{field}' field")
                    results = json_data[field]
                    if isinstance(results, list):
                        # Extract college information
                        for item in results:
                            if isinstance(item, dict):
                                college_info = {
                                    'name': item.get('name', item.get('title', item.get('college_name', 'Unknown'))),
                                    'id': item.get('entity_id', item.get('id', item.get('college_id', ''))),  # API uses 'entity_id'
                                    'url': item.get('url', item.get('college_url', '')),
                                    'location': item.get('location', item.get('city', '')),
                                    'raw_data': item
                                }
                                
                                # Extract college ID from URL if not directly available
                                if not college_info['id'] and college_info['url']:
                                    id_match = re.search(r'/(\d+)-', college_info['url'])
                                    if id_match:
                                        college_info['id'] = id_match.group(1)
                                
                                if college_info['name'] != 'Unknown':
                                    colleges_found.append(college_info)
                    
                    results_found = True
                    break
            
            if not results_found:
                print("⚠️ No college data found in search response")
            
            return json_data, colleges_found
            
        else:
            print(f"❌ Search request failed with status code: {response.status_code}")
            print("Response body:")
            print(response.text)
            return None, []
            
    except requests.exceptions.RequestException as e:
        print(f"❌ An error occurred during the search request: {e}")
        return None, []


def fetch_college_courses(college_id, college_name="", college_url=""):
    """
    Fetch course and fee information for a specific college (from courceApi.py)
    
    Args:
        college_id: College ID
        college_name: College name for URL construction
        college_url: Full college URL from search results
        
    Returns:
        dict: Course data or None if failed
    """
    print(f"📚 Fetching courses for college ID: {college_id}")
    
    # Use the college URL from search results and append /courses-fees
    if college_url:
        # Remove any leading slash and ensure proper format
        clean_url = college_url.strip('/')
        url = f"https://collegedunia.com/web-api/{clean_url}/courses-fees"
    else:
        # Fallback to the pattern that works for college ID 3260
        url = f"https://collegedunia.com/web-api/college/{college_id}/courses-fees"
    
    headers = {
        "accept": "*/*",
        "accept-encoding": "gzip, deflate, br, zstd",
        "accept-language": "en-IN,en-GB;q=0.9,en-US;q=0.8,en;q=0.7",
        "cache-control": "max-age=0",
        "referer": f"https://collegedunia.com/college/{college_id}",
        "user-agent": "Mozilla/5.0 (Linux; Android 6.0; Nexus 5 Build/MRA58N) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Mobile Safari/537.36"
    }
    
    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        
        print("✅ Course request successful!")
        print("Status Code:", response.status_code)
        
        # Get JSON response
        json_data = response.json()
        
        # Skip JSON export - only keeping CSV output
        print(f"📊 Processing course response data...")
        
        # Analyze response structure  
        print(f"📋 Response contains {len(json_data.keys()) if isinstance(json_data, dict) else 0} data fields")
        
        # Try to find results in common field names (including 'course_data' which this API uses)
        possible_result_fields = ['course_data', 'results', 'data', 'items', 'courses', 'programs', 'college_data', 'course_list', 'fees']
        results_found = False
        
        for field in possible_result_fields:
            if field in json_data:
                results = json_data[field]
                if isinstance(results, list):
                    print(f"📋 Found {len(results)} items in '{field}' field")
                elif isinstance(results, dict):
                    print(f"📋 Found '{field}' data structure")
                results_found = True
                break
        
        if not results_found:
            print("⚠️ No course data structure found in response")
        
        return json_data
        
    except requests.exceptions.RequestException as e:
        print(f"❌ An error occurred: {e}")
        return None


def integrated_college_search_and_courses(search_term="", aishe_code="", max_colleges=3, export_json=True):
    """
    Integrated function that combines college search and course extraction
    
    Args:
        search_term: College search query
        aishe_code: AISHE code for the college (if known)
        max_colleges: Maximum number of colleges to process
        export_json: Whether to export JSON (set False for batch processing)
        
    Returns:
        dict: Combined results with search data, course data, and JSON filename
    """
    print("🚀 Starting integrated college search and course extraction")
    print("=" * 80)
    
    # Reset course ID counter for this AISHE code to ensure fresh start
    global course_id_counters
    if aishe_code:
        course_id_counters[aishe_code] = 0
        print(f"🔄 Course ID counter reset for {aishe_code}")
    
    # Step 1: Search for colleges
    search_data, colleges_found = search_colleges(search_term)
    
    if not colleges_found:
        print("❌ No colleges found in search results")
        return {"search_data": search_data, "colleges": [], "courses": {}, "json_file": ""}
    
    print(f"\n📊 Found {len(colleges_found)} colleges in search results")
    
    # Use intelligent selection instead of naive "first N" approach
    if max_colleges == 1:
        # Single best match mode - use fuzzy matching
        best_college, confidence_score = evaluate_and_select_best_college(search_term, colleges_found)
        if best_college:
            colleges_to_process = [best_college]
            print(f"📋 Selected best match with {confidence_score:.1f}% confidence")
        else:
            colleges_to_process = []
            print("❌ No acceptable match found")
    else:
        # Multiple colleges mode - rank all and take top N
        print(f"🎯 Ranking all colleges and selecting top {max_colleges}")
        ranked_colleges = []
        
        for college in colleges_found:
            _, score = evaluate_and_select_best_college(search_term, [college])
            ranked_colleges.append((college, score))
        
        # Sort by score and take top N
        ranked_colleges.sort(key=lambda x: x[1], reverse=True)
        colleges_to_process = [college for college, score in ranked_colleges[:max_colleges] if score >= 50]
        
        print(f"📋 Selected {len(colleges_to_process)} colleges with acceptable scores")
    
    # Step 2: Fetch and process course data for each college
    results = {
        "search_data": search_data,
        "colleges": colleges_found,
        "courses": {},
        "json_file": ""
    }
    
    all_mongodb_courses = []  # Collect all courses for JSON export
    
    for i, college in enumerate(colleges_to_process, 1):
        print(f"\n--- Processing College {i}/{len(colleges_to_process)} ---")
        print(f"🏫 Name: {college['name']}")
        print(f"🆔 ID: {college['id']}")
        print(f"📍 Location: {college['location']}")
        
        if college['id']:
            # Use provided AISHE code or generate a placeholder
            college_aishe_code = aishe_code or f"API-{college['id']}"
            
            # Fetch course data
            course_data = fetch_college_courses(college['id'], college['name'], college['url'])
            
            if course_data:
                # Store raw course data
                results["courses"][college['id']] = {
                    "college_info": college,
                    "course_data": course_data,
                    "aishe_code": college_aishe_code
                }
                
                # Note: Course extraction is handled in batch processing loop
                # to avoid duplicate processing and counter increments
            else:
                print(f"❌ Failed to fetch course data for {college['name']}")
            
            # Add delay between requests to be respectful
            if i < len(colleges_to_process):
                print("⏳ Waiting 2 seconds before next request...")
                time.sleep(2)
        else:
            print("⚠️ No college ID found, skipping course extraction")
    
    # Step 3: Export all courses to JSON (optional)
    if export_json and all_mongodb_courses:
        print(f"\n🔄 Exporting {len(all_mongodb_courses)} courses to JSON...")
        json_filename = export_courses_to_json(all_mongodb_courses)
        results["json_file"] = json_filename
    elif not export_json:
        print(f"📋 Skipping JSON export (batch mode) - {len(all_mongodb_courses)} courses collected")
    else:
        print("⚠️ No courses to export")
    
    # Final Summary
    print(f"\n📊 FINAL SUMMARY")
    print("=" * 50)
    print(f"Search term: '{search_term}'")
    print(f"AISHE code: '{aishe_code or 'Auto-generated'}'")
    print(f"Colleges found: {len(colleges_found)}")
    print(f"Colleges processed: {len(colleges_to_process)}")
    print(f"Course data fetched: {len(results['courses'])}")
    print(f"Total MongoDB course documents: {len(all_mongodb_courses)}")
    if results["json_file"]:
        print(f"JSON file: {results['json_file']}")
    
    return results


def process_colleges_from_excel(excel_file_path, college_column="College Name", aishe_column="Aishe Code", max_colleges_per_search=1, delay_seconds=2):
    """
    Process a batch of college names and AISHE codes from an Excel spreadsheet
    
    Args:
        excel_file_path: Path to the Excel file containing college data
        college_column: Name of the column containing college names
        aishe_column: Name of the column containing AISHE codes
        max_colleges_per_search: Maximum number of colleges to process per search term
        delay_seconds: Delay in seconds between API requests
        
    Returns:
        dict: Results with all processed data and JSON filename
    """
    print("🎓 Batch College Processing from Excel File")
    print("=" * 80)
    
    # Reset course ID counters for fresh start
    global course_id_counters
    course_id_counters = {}
    print("🔄 Course ID counters reset for fresh batch processing")
    
    # Step 1: Load college data from Excel file
    college_data_list, excel_df = load_college_data_from_excel(excel_file_path, college_column, aishe_column)
    
    if not college_data_list:
        print("❌ No college data loaded from Excel file. Exiting.")
        return {"total_colleges": 0, "processed_colleges": 0, "total_courses": 0, "json_file": "", "college_json_file": "", "errors": []}
    
    # Create Excel data lookup for additional college information
    excel_data_lookup = {}
    if excel_df is not None:
        for index, row in excel_df.iterrows():
            college_name = str(row.get(college_column, '')).strip()
            aishe_code = str(row.get(aishe_column, '')).strip()
            if college_name and aishe_code:
                key = (college_name, aishe_code)
                excel_data_lookup[key] = row.to_dict()
    
    print(f"\n🚀 Starting batch processing of {len(college_data_list)} colleges...")
    print("=" * 80)
    
    # Initialize master lists for aggregating results
    all_mongodb_courses_combined = []
    all_mongodb_colleges_combined = []  # Collect college data
    status_results = []  # Universal status tracking for every college
    processed_colleges = 0
    
    # Step 2: Universal processing loop - EVERY iteration creates a status entry
    for i, (college_name, aishe_code) in enumerate(college_data_list, 1):
        print(f"\n🎯 Processing college {i}/{len(college_data_list)}: '{college_name}' (AISHE: {aishe_code})")
        print("-" * 60)
        
        # Initialize result entry for this college (will be populated based on outcome)
        result_entry = None
        courses_extracted = 0
        
        try:
            # Attempt to process the college
            results = integrated_college_search_and_courses(
                search_term=college_name,
                aishe_code=aishe_code,
                max_colleges=max_colleges_per_search,
                export_json=False  # Don't export individual JSONs
            )
            
            # Check if any colleges were found in search
            if not results.get("colleges"):
                # No colleges found in search results
                result_entry = create_result_entry(
                    searched_item=college_name,
                    aishe_code=aishe_code,
                    status="Not Found",
                    error_message="No colleges found in search results"
                )
                print(f"⚠️ No colleges found in search results for '{college_name}'")
                
            elif not results.get("courses"):
                # Colleges found but no course data retrieved
                college_found = results["colleges"][0] if results["colleges"] else None
                result_entry = create_result_entry(
                    searched_item=college_name,
                    aishe_code=aishe_code,
                    status="Not Found",
                    data_found=college_found,
                    error_message="College found but no course data available"
                )
                print(f"⚠️ College found but no course data for '{college_name}'")
                
            else:
                # Success: Extract courses from each college in this search
                college_found = None
                for college_id, college_data in results["courses"].items():
                    course_data = college_data["course_data"]
                    college_info = college_data["college_info"]
                    stored_aishe_code = college_data["aishe_code"]
                    
                    # Store the college info for status tracking
                    if not college_found:
                        college_found = college_info
                    
                    extracted_courses = extract_courses_from_response(course_data, college_info, stored_aishe_code)
                    
                    if extracted_courses:
                        all_mongodb_courses_combined.extend(extracted_courses)
                        courses_extracted += len(extracted_courses)
                        print(f"   ✅ Added {len(extracted_courses)} MongoDB course documents from {college_info['name']}")
                    
                    # Create college document with Excel data
                    excel_data = excel_data_lookup.get((college_name, aishe_code), {})
                    college_doc = transform_college_to_mongodb_format(
                        college_info=college_info,
                        aishe_code=stored_aishe_code,
                        course_data_json=course_data,
                        excel_data=excel_data
                    )
                    
                    # Add course IDs to college document
                    course_ids = [course.get('id', '') for course in extracted_courses if course.get('id')]
                    college_doc['courses'] = course_ids
                    
                    all_mongodb_colleges_combined.append(college_doc)
                    print(f"   ✅ Added college document for {college_info['name']}")
                
                if courses_extracted > 0:
                    # Success with courses extracted
                    result_entry = create_result_entry(
                        searched_item=college_name,
                        aishe_code=aishe_code,
                        status="Success",
                        data_found=college_found,
                        courses_count=courses_extracted
                    )
                    print(f"✅ Successfully processed '{college_name}' - {courses_extracted} courses")
                    processed_colleges += 1
                else:
                    # College and API data found but no courses extracted
                    result_entry = create_result_entry(
                        searched_item=college_name,
                        aishe_code=aishe_code,
                        status="Not Found",
                        data_found=college_found,
                        error_message="Course data found but extraction failed"
                    )
                    print(f"⚠️ Course extraction failed for '{college_name}'")
                
        except Exception as e:
            # Error during processing
            error_message = str(e)
            result_entry = create_result_entry(
                searched_item=college_name,
                aishe_code=aishe_code,
                status="Error",
                error_message=error_message
            )
            print(f"❌ Error processing '{college_name}': {error_message}")
        
        # CRITICAL: Always append result entry - ensures 1:1 correspondence with input
        if result_entry:
            status_results.append(result_entry)
        else:
            # Fallback - should never happen, but ensures universal tracking
            status_results.append(create_result_entry(
                searched_item=college_name,
                aishe_code=aishe_code,
                status="Error",
                error_message="Unknown processing error - no result generated"
            ))
        
        # Add delay between requests to prevent overwhelming the server
        if i < len(college_data_list):
            print(f"⏳ Waiting {delay_seconds} seconds before next request...")
            time.sleep(delay_seconds)
    
    # Step 3: Export all courses to a single JSON file
    json_filename = ""
    if all_mongodb_courses_combined:
        print(f"\n🔄 Creating COMBINED JSON with ALL {len(all_mongodb_courses_combined)} MongoDB course documents...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results_folder = ensure_results_folder()
        json_filename = os.path.join(results_folder, f"batch_colleges_mongodb_{timestamp}.json")
        json_file = export_courses_to_json(all_mongodb_courses_combined, json_filename)
        
        if json_file:
            print(f"\n🎉 FINAL COMBINED JSON: {json_file}")
            json_filename = json_file
        else:
            print("❌ Failed to create combined JSON file")
    else:
        print("⚠️ No courses collected from any college")
    
    # Step 3.5: Export all colleges to a single JSON file
    college_json_filename = ""
    if all_mongodb_colleges_combined:
        print(f"\n🔄 Creating COLLEGE JSON with ALL {len(all_mongodb_colleges_combined)} MongoDB college documents...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results_folder = ensure_results_folder()
        college_json_filename = os.path.join(results_folder, f"batch_colleges_data_{timestamp}.json")
        college_json_file = export_colleges_to_json(all_mongodb_colleges_combined, college_json_filename)
        
        if college_json_file:
            print(f"\n🎉 FINAL COLLEGE JSON: {college_json_file}")
            college_json_filename = college_json_file
        else:
            print("❌ Failed to create college JSON file")
    else:
        print("⚠️ No college documents collected")
    
    # Step 4: Generate comprehensive status report (CRITICAL - ensures accountability)
    status_report_filename = ""
    if status_results:
        print(f"\n🔄 Generating comprehensive status report for ALL {len(status_results)} colleges...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results_folder = ensure_results_folder()
        status_report_filename = os.path.join(results_folder, f"college_processing_status_report_{timestamp}.csv")
        status_file = export_status_report(status_results, status_report_filename)
        
        if status_file:
            print(f"\n📋 ACCOUNTABILITY REPORT: {status_file}")
            status_report_filename = status_file
        else:
            print("❌ Failed to create status report")
    else:
        print("⚠️ No status results to report (this should never happen)")
    
    # Final summary
    print(f"\n📊 FINAL BATCH PROCESSING SUMMARY")
    print("=" * 70)
    print(f"Total colleges in Excel: {len(college_data_list)}")
    print(f"Successfully processed: {processed_colleges}")
    print(f"Failed to process: {len(college_data_list) - processed_colleges}")
    print(f"Total MongoDB course documents: {len(all_mongodb_courses_combined)}")
    
    # File outputs
    print(f"\n📁 Output Files:")
    if json_filename:
        print(f"   - MongoDB Courses JSON: {json_filename}")
    if college_json_filename:
        print(f"   - MongoDB Colleges JSON: {college_json_filename}")
    if status_report_filename:
        print(f"   - Status Report: {status_report_filename}")
    
    # Verify 1:1 correspondence
    if len(status_results) == len(college_data_list):
        print(f"\n✅ ACCOUNTABILITY VERIFIED: {len(status_results)} status entries for {len(college_data_list)} input colleges")
    else:
        print(f"\n⚠️ ACCOUNTABILITY WARNING: {len(status_results)} status entries for {len(college_data_list)} input colleges")
    
    # Show breakdown by college if successful
    if all_mongodb_courses_combined:
        try:
            college_breakdown = {}
            for course in all_mongodb_courses_combined:
                college_id = course.get('collegeId', 'Unknown')
                college_breakdown[college_id] = college_breakdown.get(college_id, 0) + 1
            
            print(f"\n📈 Course Breakdown by College (AISHE Code):")
            sorted_colleges = sorted(college_breakdown.items(), key=lambda x: x[1], reverse=True)
            for college_id, count in sorted_colleges[:10]:  # Show top 10
                print(f"   - {college_id}: {count} courses")
            if len(sorted_colleges) > 10:
                print(f"   ... and {len(sorted_colleges) - 10} more colleges")
        except Exception as e:
            print(f"⚠️ Could not generate breakdown: {e}")
    
    return {
        "total_colleges": len(college_data_list),
        "processed_colleges": processed_colleges,
        "total_courses": len(all_mongodb_courses_combined),
        "json_file": json_filename,
        "college_json_file": college_json_filename,
        "status_report_file": status_report_filename,
        "status_results": status_results
    }


def main():
    """
    Main function demonstrating Excel-based batch processing functionality
    """
    print("🎓 College Search and Course Extraction Tool - Excel Batch Processing")
    print("=" * 80)
    
    # Configuration - Excel file settings
    excel_file_path = "test.xlsx"  # Default Excel file name
    college_column = "College Name"  # Default college name column
    aishe_column = "Aishe Code"  # Default AISHE code column
    max_colleges_per_search = 1  # Limit to avoid overwhelming the API
    delay_seconds = 3  # Delay between requests (increased for safety)
    
    # Check if Excel file exists, otherwise provide helpful message
    if not os.path.exists(excel_file_path):
        print(f"📋 Excel file '{excel_file_path}' not found in current directory.")
        print("💡 Please create an Excel file with college data or specify the correct path.")
        print("\n📝 Expected Excel file format:")
        print("   - File name: College-ALL COLLEGE.xlsx (or specify custom path)")
        print("   - Column 1: 'College Name' (or specify custom column)")
        print("   - Column 2: 'Aishe Code' (or specify custom column)")
        print("   - Each row should contain one college name and its AISHE code")
        print("\n🔧 You can also modify the configuration in the main() function:")
        print(f"   - excel_file_path = '{excel_file_path}'")
        print(f"   - college_column = '{college_column}'")
        print(f"   - aishe_column = '{aishe_column}'")
        
        # Fallback to hardcoded example for demonstration
        print(f"\n🔄 Falling back to hardcoded example for demonstration...")
        
        # Original hardcoded processing for demonstration with AISHE codes
        example_colleges = [
            ("MES ARTS AND SCIENCE COLLEGE, nilambur", "DEMO-001"),
            ("Amrita School of Pharmacy, Kochi", "DEMO-002"),
            ("Mar Athanasios College for Advanced Studies, Tiruvalla", "DEMO-003"),
        ]
        
        # Collect all courses from all search terms and colleges
        all_mongodb_courses_combined = []
        processed_count = 0
        
        for i, (search_term, demo_aishe) in enumerate(example_colleges, 1):
            print(f"\n🎯 Processing example {i}/{len(example_colleges)}: '{search_term}' (AISHE: {demo_aishe})")
            print("-" * 60)
            
            try:
                # Process each search term but don't export individual JSONs
                results = integrated_college_search_and_courses(
                    search_term=search_term, 
                    aishe_code=demo_aishe,
                    max_colleges=max_colleges_per_search, 
                    export_json=False
                )
                
                if results["courses"]:
                    # Extract courses from each college in this search
                    for college_id, college_data in results["courses"].items():
                        course_data = college_data["course_data"]
                        college_info = college_data["college_info"]
                        stored_aishe_code = college_data["aishe_code"]
                        
                        extracted_courses = extract_courses_from_response(course_data, college_info, stored_aishe_code)
                        
                        if extracted_courses:
                            all_mongodb_courses_combined.extend(extracted_courses)
                            print(f"   ✅ Added {len(extracted_courses)} MongoDB course documents from {college_info['name']}")
                    
                    processed_count += 1
                    print(f"✅ Successfully processed '{search_term}'")
                else:
                    print(f"⚠️ No course data extracted for '{search_term}'")
                    
            except Exception as e:
                print(f"❌ Error processing '{search_term}': {e}")
            
            # Add delay between requests
            if i < len(example_colleges):
                print(f"⏳ Waiting {delay_seconds} seconds before next request...")
                time.sleep(delay_seconds)
        
        # Export results
        if all_mongodb_courses_combined:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            results_folder = ensure_results_folder()
            json_filename = os.path.join(results_folder, f"example_colleges_mongodb_{timestamp}.json")
            json_file = export_courses_to_json(all_mongodb_courses_combined, json_filename)
            
            if json_file:
                print(f"\n🎉 EXAMPLE JSON CREATED: {json_file}")
                print(f"📊 Total MongoDB course documents: {len(all_mongodb_courses_combined)}")
        
        print("\n🏁 Example processing completed!")
        return
    
    # Process colleges from Excel file
    print(f"📁 Processing colleges from Excel file: {excel_file_path}")
    print(f"📋 Looking for college column: '{college_column}'")
    print(f"📋 Looking for AISHE column: '{aishe_column}'")
    print(f"⚙️ Max colleges per search: {max_colleges_per_search}")
    print(f"⏱️ Delay between requests: {delay_seconds} seconds")
    
    try:
        results = process_colleges_from_excel(
            excel_file_path=excel_file_path,
            college_column=college_column,
            aishe_column=aishe_column,
            max_colleges_per_search=max_colleges_per_search,
            delay_seconds=delay_seconds
        )
        
        print(f"\n🏁 Batch processing completed!")
        print(f"📊 Final Results Summary:")
        print(f"   - Total colleges in Excel: {results['total_colleges']}")
        print(f"   - Successfully processed: {results['processed_colleges']}")
        print(f"   - Total MongoDB course documents: {results['total_courses']}")
        if results.get('json_file'):
            print(f"   - MongoDB Courses JSON: {results['json_file']}")
        if results.get('college_json_file'):
            print(f"   - MongoDB Colleges JSON: {results['college_json_file']}")
        if results.get('status_report_file'):
            print(f"   - Status report CSV: {results['status_report_file']}")
        
        # Show accountability verification
        status_count = len(results.get('status_results', []))
        if status_count == results['total_colleges']:
            print(f"   ✅ Accountability: {status_count}/{results['total_colleges']} colleges tracked")
        else:
            print(f"   ⚠️ Accountability: {status_count}/{results['total_colleges']} colleges tracked")
        
    except Exception as e:
        print(f"❌ Critical error during batch processing: {e}")
        print("💡 Please check your Excel file format and try again.")


if __name__ == "__main__":
    main()
