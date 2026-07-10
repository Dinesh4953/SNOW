from typing import List, Dict, Any
from agents import invoke_llm_json

def run_requirement_agent(state: Dict[str, Any]) -> Dict[str, Any]:
    """Analyzes the problem statement and extracts requirements and loopholes, supporting updates."""
    problem = state.get("problem_statement", "")
    existing_blueprint = state.get("existing_blueprint")
    
    print(f"[Requirement Agent] Analyzing requirements for: '{problem[:60]}...'")
    
    existing_context = ""
    if existing_blueprint:
        existing_context = f"\nAn existing application design already exists:\n{existing_blueprint}\nYour task is to MODIFY/UPDATE this architecture to incorporate the new changes: '{problem}'. Do NOT lose previous requirements unless explicitly requested."

    prompt = (
        "Act as an experienced ServiceNow Lead Solution Architect. Analyze the business problem statement and extract/update actors, functional requirements, constraints, and loopholes.\n"
        "Crucial Instruction: Think deeply and expand on the requirement by adding standard enterprise features to make the application premium and production-grade. "
        "Identify potential loopholes or missing components (e.g. missing SLAs, escalation, auditing/logging, technician availability) and suggest how to remediate them. "
        f"{existing_context}\n\n"
        f"Problem/Change Request:\n{problem}\n\n"
        "You must return a JSON object with this exact schema:\n"
        "{\n"
        "  \"actors\": [\"stakeholder/user group name\"],\n"
        "  \"functional_requirements\": [\"description of requirement\"],\n"
        "  \"constraints\": [\"description of constraint\"],\n"
        "  \"loopholes\": [\n"
        "    {\n"
        "      \"name\": \"Name of loophole (e.g., Missing Escalation)\",\n"
        "      \"description\": \"Description of risk\",\n"
        "      \"remediation\": \"Mitigation action designed into the app\"\n"
        "    }\n"
        "  ]\n"
        "}"
    )
    
    result = invoke_llm_json(prompt, key_index=1, max_tokens=1024, preferred_model="llama-3.1-8b-instant")
    
    actors = result.get("actors", [])
    frs = result.get("functional_requirements", [])
    constraints = result.get("constraints", [])
    loopholes = result.get("loopholes", [])
    
    return {
        "requirements": {
            "actors": actors,
            "functional_requirements": frs,
            "constraints": constraints
        },
        "loopholes": loopholes
    }
