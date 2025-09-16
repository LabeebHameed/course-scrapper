import requests
import json
from datetime import datetime

url = "https://collegedunia.com/web-api/college/3260-nirmala-college-muvattupuzha/courses-fees"

headers = {
    "accept": "*/*",
    "accept-encoding": "gzip, deflate, br, zstd",
    "accept-language": "en-IN,en-GB;q=0.9,en-US;q=0.8,en;q=0.7",
    # "api-request": "<redacted>",  # Uncomment and add actual value if necessary
    "cache-control": "max-age=0",
    # "cookie": "<redacted>",  # Uncomment and add actual cookie value if necessary
    "referer": "https://collegedunia.com/college/3260-nirmala-college-muvattupuzha",
    "user-agent": "Mozilla/5.0 (Linux; Android 6.0; Nexus 5 Build/MRA58N) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Mobile Safari/537.36"
}

try:
    response = requests.get(url, headers=headers)
    response.raise_for_status()  # Raise an HTTPError for bad responses (4xx or 5xx)

    print("Status Code:", response.status_code)
    print("Request successful!")
    
    # Get JSON response
    json_data = response.json()
    
    # Save the response to a JSON file
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"course_api_response_{timestamp}.json"
    
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(json_data, f, indent=2, ensure_ascii=False)
        print(f"Response saved to: {filename}")
    except Exception as e:
        print(f"Error saving JSON file: {e}")
    
    # Debug: Print the actual response structure
    print("\nJSON Response Structure:")
    print("Available keys:", list(json_data.keys()) if isinstance(json_data, dict) else "Response is not a dictionary")
    
    # Try to find results in common field names
    possible_result_fields = ['results', 'data', 'items', 'courses', 'programs', 'college_data', 'course_list', 'fees']
    results_found = False
    
    for field in possible_result_fields:
        if field in json_data:
            print(f"\nFound results in '{field}' field:")
            results = json_data[field]
            if isinstance(results, list):
                print(f"Number of {field}: {len(results)}")
                if len(results) > 0:
                    print(f"First item structure: {list(results[0].keys()) if isinstance(results[0], dict) else type(results[0])}")
            elif isinstance(results, dict):
                print(f"'{field}' is a dictionary with keys: {list(results.keys())}")
            results_found = True
            break
    
    if not results_found:
        print("\nNo common result fields found. Check the saved JSON file for detailed analysis.")

except requests.exceptions.RequestException as e:
    print(f"An error occurred: {e}")
