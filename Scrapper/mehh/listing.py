import requests
import base64
import json
from datetime import datetime
import os

# The URL of the API endpoint
url = "https://collegedunia.com/web-api/listing"

# The data payload to be sent in the 'data' query parameter
# This needs to be a JSON object, then base64 encoded
data_payload = {
    "url": "delhi-ncr-colleges",
    "view": "table",
    "isMobile": True,
    "v1": "false"
}

# Encode the JSON payload to base64
encoded_data = base64.b64encode(json.dumps(data_payload).encode('utf-8')).decode('utf-8')

# Construct the full URL with the encoded data in the query parameter
full_url = f"{url}?data={encoded_data}"

# Define the headers to replicate the request headers
# Note: Some headers like ':authority', ':method', etc. are pseudo-headers
# used in HTTP/2 and are handled by the requests library internally.
# We include the most relevant application-level headers.
headers = {
    "Accept": "*/*",
    "Accept-Encoding": "gzip, deflate, br, zstd",
    "Accept-Language": "en-IN,en-GB;q=0.9,en-US;q=0.8,en;q=0.7",
    "Cache-Control": "max-age=0",
    # WARNING: Including cookies in your script might have privacy or authentication implications.
    # Only include this if you understand the risks and it's necessary for the request.
    # "Cookie": "<redacted>", # Replace with actual cookie value if needed
    "Referer": "https://collegedunia.com/",
    "User-Agent": "Mozilla/5.0 (Linux; Android 6.0; Nexus 5 Build/MRA58N) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Mobile Safari/537.36",
    # The 'sec-ch-ua' headers are client hints and not strictly necessary for basic replication
    # "sec-ch-ua": "<redacted>",
    # "sec-ch-ua-mobile": "<redacted>",
    # "sec-ch-ua-platform": "<redacted>",
    # "sec-fetch-dest": "<redacted>",
    # "sec-fetch-mode": "<redacted>",
    # "sec-fetch-site": "<redacted>",
}

def save_response_to_file(response_data, filename=None):
    """Save the JSON response to a file with timestamp."""
    if filename is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"college_listing_{timestamp}.json"
    
    # Ensure the directory exists
    os.makedirs(os.path.dirname(filename) if os.path.dirname(filename) else '.', exist_ok=True)
    
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(response_data, f, indent=2, ensure_ascii=False)
    
    return filename

try:
    # Make the GET request
    response = requests.get(full_url, headers=headers)

    # Check if the request was successful (status code 200)
    if response.status_code == 200:
        print("Request successful!")
        print("Status Code:", response.status_code)
        
        try:
            # Parse the JSON response
            response_data = response.json()
            print("Response received and parsed successfully!")
            
            # Save the response to a JSON file
            saved_filename = save_response_to_file(response_data)
            print(f"Response saved to: {saved_filename}")
            
            # Print some basic info about the response
            if isinstance(response_data, dict):
                print(f"Response contains {len(response_data)} top-level keys")
                if 'data' in response_data:
                    print(f"Data section type: {type(response_data['data'])}")
                    if isinstance(response_data['data'], list):
                        print(f"Number of items in data: {len(response_data['data'])}")
            
        except json.JSONDecodeError as e:
            print(f"Failed to parse JSON response: {e}")
            print("Raw response text:", response.text[:500])  # First 500 chars
            
    else:
        print(f"Request failed with status code: {response.status_code}")
        print("Response Body:", response.text)

except requests.exceptions.RequestException as e:
    print(f"An error occurred during the request: {e}")

