from typing import List, Dict, Any
from agents import invoke_llm_json

def run_entity_agent(state: Dict[str, Any]) -> Dict[str, Any]:
    """Detects logical database entities from the requirements."""
    requirements = state.get("requirements", {})
    actors = ", ".join(requirements.get("actors", []))
    frs = "\n- ".join(requirements.get("functional_requirements", []))
    
    print("[Entity Agent] Detecting database entities...")
    
    prompt = (
        "Act as a ServiceNow Database Architect. Identify the primary database entities (tables) needed to support these requirements.\n"
        f"Actors: {actors}\n"
        f"Functional Requirements:\n- {frs}\n\n"
        "Crucial Guideline: Do not limit yourself only to what is explicitly named. Think of auxiliary supporting tables "
        "that are standard in premium applications of this type (e.g. Satisfaction Surveys, Department Routing configurations). "
        "CRITICAL CONSTRAINT: You MUST limit the total number of tables designed to **at most 3 to 5 core tables**. "
        "Do NOT design a massive layout of 15, 20 or 30 tables. Only design the most essential 3-5 tables so that the schema is dense, concise, and fits within the token execution limits.\n\n"
        "You must return a JSON object with this exact schema:\n"
        "{\n"
        "  \"entities\": [\n"
        "    {\n"
        "      \"name\": \"Entity Name\",\n"
        "      \"description\": \"Description of the table\"\n"
        "    }\n"
        "  ]\n"
        "}"
    )
    
    result = invoke_llm_json(prompt, key_index=2, max_tokens=512, preferred_model="llama-3.1-8b-instant")
    entities = result.get("entities", [])
    if not isinstance(entities, list):
        entities = []
    
    # Programmatic guardrail: strictly limit to the top 4 core entities
    if len(entities) > 4:
        entities = entities[:4]
        
    entities_list = []
    for e in entities:
        if isinstance(e, dict):
            entities_list.append({"name": e.get("name", ""), "description": e.get("description", "")})
        elif isinstance(e, str):
            entities_list.append({"name": e, "description": "Entity extracted from requirements."})
            
    return {"entities": entities_list}
