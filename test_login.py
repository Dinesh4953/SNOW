import os
from dotenv import load_dotenv
import httpx

load_dotenv(override=True)

url = os.getenv("SN_INSTANCE_URL")
username = os.getenv("SN_USERNAME")
password = os.getenv("SN_PASSWORD")

print("=== ServiceNow PDI Connection Tester ===")
print(f"URL: {url}")
print(f"Username: {username}")
print(f"Password length: {len(password) if password else 0}")

# Call a simple table API endpoint to check authentication
endpoint = f"{url}/api/now/table/sys_user?sysparm_limit=1"
try:
    response = httpx.get(endpoint, auth=(username, password), timeout=10.0)
    if response.status_code == 200:
        print("\n[SUCCESS] CONNECTION SUCCESSFUL! Credentials are correct!")
    else:
        print(f"\n[FAILED] CONNECTION FAILED! Status code: {response.status_code}")
        print(f"Response: {response.text}")
except Exception as e:
    print(f"\n[ERROR] Connection Error: {str(e)}")
