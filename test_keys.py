import os
from dotenv import load_dotenv
import httpx

# Load env with override=True to match backend
load_dotenv(override=True)
from config import Config

keys = {
    "GROQ_API_KEY": Config.GROQ_API_KEY,
    "GROQ_API_1": Config.GROQ_API_1,
    "GROQ_API_2": Config.GROQ_API_2,
    "GROQ_API_3": Config.GROQ_API_3,
    "GROQ_API_4": Config.GROQ_API_4,
}

print("=== Groq API Key Diagnoser ===")
print(f"Configured Model (GROQ_MODEL): {Config.GROQ_MODEL}\n")
for name, key in keys.items():
    if not key:
        print(f"{name}: [Missing]")
        continue
    
    # Print key preview (first 10 and last 5 characters)
    preview = f"{key[:10]}...{key[-5:]}" if len(key) > 15 else "Invalid Length"
    print(f"\nTesting {name} ({preview})...")
    
    # Try a simple HTTP POST request directly to Groq's chat completions API
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": Config.GROQ_MODEL,
        "messages": [{"role": "user", "content": "ping"}],
        "max_tokens": 5
    }
    
    try:
        response = httpx.post(url, headers=headers, json=payload, timeout=5.0)
        if response.status_code == 200:
            print(f"[SUCCESS] {name}: WORKING!")
        else:
            print(f"[FAILED] {name}: (Status {response.status_code} - {response.text})")
    except Exception as e:
        print(f"[ERROR] {name}: Error connecting: {str(e)}")
