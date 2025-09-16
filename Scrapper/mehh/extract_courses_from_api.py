import json
import pandas as pd
from datetime import datetime
import re

def clean_fee_amount(fee_text):
    """Clean and standardize fee amounts"""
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

def extract_courses_from_api_response(json_file_path):
    """Extract course information from the API JSON response"""
    
    print(f"📖 Reading API response from: {json_file_path}")
    
    try:
        with open(json_file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        print(f"❌ Error reading JSON file: {e}")
        return []
    
    # Extract college name
    college_name = data.get('college_name', 'Unknown College')
    print(f"🏫 College: {college_name}")
    
    # Extract course data ONLY from course_data section
    course_data = data.get('course_data', {})
    courses_list = course_data.get('courses', [])
    total_expected = course_data.get('course_count', 0)
    
    print(f"📚 Found {len(courses_list)} courses in course_data section")
    print(f"📊 Expected total: {total_expected} courses")
    
    all_courses = []
    
    for course in courses_list:
        try:
            # Extract main course information
            main_course_name = course.get('display_name', course.get('short_head', 'Unknown Course'))
            course_level = course.get('level', '')
            duration = course.get('duration', '')
            eligibility = course.get('eligibility', '')
            course_type = course.get('type', 'Full Time')
            
            # Extract main course fees
            fees_data = course.get('fees_data', {})
            main_course_fees = ""
            if fees_data:
                amount = fees_data.get('amount')
                if amount:
                    main_course_fees = clean_fee_amount(amount)
            
            # Extract admission dates
            admission = course.get('admission', {})
            admission_start = admission.get('admission_start_date', '')
            admission_end = admission.get('admission_end_date', '')
            application_date = ""
            if admission_start and admission_end:
                application_date = f"{admission_start} to {admission_end}"
            
            # Check if course has specializations/streams
            streams = course.get('streams', [])
            
            if streams:
                # Course has specializations
                print(f"   📋 Processing {main_course_name} with {len(streams)} specializations...")
                
                for stream in streams:
                    try:
                        # Extract specialization details
                        spec_name = stream.get('name', 'General')
                        spec_display_name = stream.get('display_course_name', stream.get('course_name', spec_name))
                        
                        # Extract specialization fees
                        spec_fees_data = stream.get('fees_data', {})
                        spec_fees = ""
                        if spec_fees_data:
                            spec_amount = spec_fees_data.get('amount')
                            if spec_amount:
                                spec_fees = clean_fee_amount(spec_amount)
                        
                        # Use specialization fees if available, otherwise main course fees
                        final_fees = spec_fees or main_course_fees
                        
                        # Extract total course fee if available
                        total_fee_data = stream.get('total_current_fee', {}).get('general', {})
                        total_fee = total_fee_data.get('amount', '')
                        if total_fee:
                            total_fee_text = clean_fee_amount(total_fee)
                            if total_fee_text:
                                final_fees = f"{final_fees} (Total: {total_fee_text})"
                        
                        all_courses.append({
                            'Main Course': main_course_name,
                            'Specialization': spec_name,
                            'Fees': final_fees,
                            'Eligibility': eligibility,
                            'Application Date': application_date,
                            'Duration': duration,
                            'Course Type': course_type,
                            'Level': course_level
                        })
                        
                        print(f"     ✓ {spec_name} | {final_fees}")
                        
                    except Exception as e:
                        print(f"     ⚠ Error processing specialization: {e}")
                        continue
            else:
                # Course without specializations
                print(f"   📋 Processing {main_course_name} (no specializations)")
                
                all_courses.append({
                    'Main Course': main_course_name,
                    'Specialization': 'General',
                    'Fees': main_course_fees,
                    'Eligibility': eligibility,
                    'Application Date': application_date,
                    'Duration': duration,
                    'Course Type': course_type,
                    'Level': course_level
                })
                
                print(f"     ✓ General | {main_course_fees}")
                
        except Exception as e:
            print(f"   ⚠ Error processing course: {e}")
            continue
    
    print(f"\n📊 Extraction Summary:")
    print(f"   - Total courses extracted: {len(all_courses)}")
    print(f"   - Expected from API: {total_expected}")
    
    return all_courses

def main():
    """Main function to extract courses and save to CSV"""
    
    # Input JSON file (update this path if needed)
    json_file = "course_api_response_55201_20250913_230613.json"
    
    print("🚀 Starting course extraction from API data...")
    print("=" * 60)
    
    # Extract courses
    courses = extract_courses_from_api_response(json_file)
    
    if not courses:
        print("❌ No courses extracted!")
        return
    
    print(f"\n✅ Successfully extracted {len(courses)} course entries")
    
    # Create DataFrame
    df = pd.DataFrame(courses)
    
    # Remove duplicates based on course name and specialization
    print("🧹 Removing duplicates...")
    
    original_count = len(df)
    df['dedup_key'] = df['Main Course'].str.strip() + " | " + df['Specialization'].str.strip()
    df_unique = df.drop_duplicates(subset=['dedup_key']).drop(columns=['dedup_key']).reset_index(drop=True)
    removed_count = len(df) - len(df_unique)
    
    if removed_count > 0:
        print(f"   🗑️ Removed {removed_count} duplicate entries")
    
    print(f"\n📊 Final Summary:")
    print(f"   - Total entries from course_data: {original_count}")
    print(f"   - Final unique courses: {len(df_unique)}")
    print(f"   - Expected from API: 43 courses")
    
    if len(df_unique) != 43:
        print(f"   ⚠️ Count mismatch: Got {len(df_unique)}, expected 43")
    
    # Save to CSV
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_filename = f"nirmala_college_courses_api_{timestamp}.csv"
    
    try:
        df_unique.to_csv(csv_filename, index=False, encoding='utf-8')
        print(f"💾 Data saved to: {csv_filename}")
        print(f"📊 Total records: {len(df_unique)}")
        
        # Display summary
        print("\n📈 Course Summary:")
        print("=" * 40)
        summary = df_unique.groupby('Main Course').size().reset_index(name='Specialization Count')
        print(summary.to_string(index=False))
        
        print(f"\n📄 Sample data (first 5 rows):")
        print("=" * 80)
        pd.set_option('display.max_columns', None)
        pd.set_option('display.width', None)
        pd.set_option('display.max_colwidth', 50)
        print(df_unique.head().to_string(index=False))
        
        # Show fee ranges
        print(f"\n💰 Fee Analysis:")
        print("=" * 40)
        fee_info = df_unique[df_unique['Fees'] != '']['Fees'].value_counts().head(10)
        print("Most common fee structures:")
        for fee, count in fee_info.items():
            print(f"  {fee}: {count} courses")
            
    except Exception as e:
        print(f"❌ Error saving CSV: {e}")

if __name__ == "__main__":
    main()
