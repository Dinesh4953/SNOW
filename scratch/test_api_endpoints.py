import subprocess
import time
import requests
import sys
import os

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

def main():
    print("=== Testing FastAPI Endpoints (Generate -> Auto-Fix) ===")
    
    # 1. Start uvicorn server in background
    print("Starting FastAPI server on localhost:8088...")
    server_process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8088"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    )
    
    # Wait for server to boot
    time.sleep(8)
    
    try:
        # Check if server is running
        print("Checking server status at http://127.0.0.1:8088/docs...")
        try:
            r_health = requests.get("http://127.0.0.1:8088/docs", timeout=5)
            print(f"Health check status: {r_health.status_code}")
        except Exception as e:
            print(f"Server did not respond yet: {str(e)}")
            return

        # 2. Call /api/generate
        problem = (
            "We need a municipal service request application where citizens can submit building permit requests and noise complaints. "
            "Permit officers need to review, approve, and schedule inspections. "
            "We need automated assignment notifications and daily SLA check runs."
        )
        print("\nSending Generate Request...")
        start_time = time.time()
        res_gen = requests.post(
            "http://127.0.0.1:8088/api/generate",
            json={"problem_statement": problem},
            timeout=600.0
        )
        
        if res_gen.status_code != 200:
            print(f"Generate failed: {res_gen.status_code} - {res_gen.text}")
            return
            
        blueprint = res_gen.json()
        print(f"Generate successful in {time.time() - start_time:.2f}s!")
        print(f"Initial Validator Score: {blueprint.get('validator_score')}/100")
        print("Initial Recommended Improvements:")
        for imp in blueprint.get('validator_improvements', []):
            print(f" - {imp}")

        # 3. Call /api/fix
        print("\nSending Fix Request to apply improvements automatically...")
        start_time = time.time()
        res_fix = requests.post(
            "http://127.0.0.1:8088/api/fix",
            json={"blueprint": blueprint},
            timeout=600.0
        )
        
        if res_fix.status_code != 200:
            print(f"Fix failed: {res_fix.status_code} - {res_fix.text}")
            return
            
        fixed_blueprint = res_fix.json()
        print(f"Fix successful in {time.time() - start_time:.2f}s!")
        print(f"Updated Validator Score: {fixed_blueprint.get('validator_score')}/100")
        print("Updated Improvements:")
        if fixed_blueprint.get('validator_improvements'):
            for imp in fixed_blueprint.get('validator_improvements', []):
                print(f" - {imp}")
        else:
            print(" 🎉 Zero improvements remaining! Clean architectural validation.")
            
    finally:
        print("\nStopping FastAPI server...")
        server_process.terminate()
        try:
            stdout, stderr = server_process.communicate(timeout=5)
            print("\n=== FastAPI Server Logs ===")
            print(stdout.decode('utf-8', errors='ignore'))
            if stderr:
                print("=== FastAPI Server Errors ===")
                print(stderr.decode('utf-8', errors='ignore'))
        except Exception as e:
            print(f"Could not read server logs: {str(e)}")
        print("Server stopped.")

if __name__ == "__main__":
    main()
