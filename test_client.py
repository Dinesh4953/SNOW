import requests
import json
import time

BASE_URL = "http://localhost:8000/api"

def run_test():
    print("=== Testing ServiceNow AI Solution Architect Backend ===")
    
    # 1. Define the business problem
    print("Enter your business problem statement (or press Enter to use the default AI Devices app):")
    problem = input("> ").strip()
    
    if not problem:
        problem = (
            "We need a custom application to manage AI devices (e.g., smart cameras, sensor hubs). "
            "We need to store the devices in an AI Devices table that tracks name, category, model, and price. "
            "We also need a Device Request table to track orders from users, storing requester name, company, "
            "quantity requested, total price, and the status of the request."
        )
    
    # 2. Trigger blueprint generation
    print("\n[Step 1] Sending problem statement to /api/generate...")
    start_time = time.time()
    response = requests.post(
        f"{BASE_URL}/generate",
        json={"problem_statement": problem}
    )
    
    if response.status_code != 200:
        print(f"Error generating blueprint: {response.status_code} - {response.text}")
        return
        
    blueprint = response.json()
    print(f"Blueprint generated successfully in {time.time() - start_time:.2f} seconds!")
    print(f"\n--- Application Name: {blueprint['app_name']} ---")
    print(f"Scope Prefix: {blueprint['scope_prefix']}")
    print(blueprint["summary"])
    
    # 3. Ask user if they want to deploy
    print("\n--- Deploy Application ---")
    confirm = input("Would you like to deploy this blueprint to your ServiceNow Lab Instance? (y/n): ")
    if confirm.lower().strip() == 'y':
        print("\n[Step 2] Deploying application to ServiceNow...")
        deploy_start = time.time()
        deploy_response = requests.post(
            f"{BASE_URL}/deploy",
            json={"blueprint": blueprint}
        )
        
        if deploy_response.status_code != 200:
            print(f"Error deploying application: {deploy_response.status_code} - {deploy_response.text}")
            return
            
        result = deploy_response.json()
        print(f"\n🎉 Deployment completed successfully in {time.time() - deploy_start:.2f} seconds!")
        print(f"Status: {result.get('status')}")
        print(f"Message: {result.get('message')}")
        print("\nDeployment Logs:")
        for log in result.get("logs", []):
            print(f" - {log}")

        # 4. Verify deployment
        print("\n--- Verify Deployed Assets ---")
        verify_confirm = input("Would you like to run the automated verification audit? (y/n): ")
        if verify_confirm.lower().strip() == 'y':
            print("\n[Step 3] Auditing ServiceNow Instance configurations...")
            verify_response = requests.post(
                f"{BASE_URL}/verify",
                json={"blueprint": blueprint}
            )
            if verify_response.status_code == 200:
                audit = verify_response.json().get("audit", {})
                print("\n🔍 Verification Audit Results:")
                for group_name, items in audit.items():
                    print(f"\n📁 Category: {group_name.upper()}")
                    for item in items:
                        check = "✅" if item["verified"] else "❌"
                        typ_str = f" [{item['type']}]" if "type" in item else ""
                        print(f"  {check} {item['name']}{typ_str}")
            else:
                print(f"Error auditing deployment: {verify_response.status_code} - {verify_response.text}")
    else:
        print("\nDeployment skipped.")

if __name__ == "__main__":
    run_test()
