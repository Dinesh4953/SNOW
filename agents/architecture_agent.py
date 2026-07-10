from typing import List, Dict, Any
from agents import invoke_llm_json, retrieve_kb_context

def run_architecture_agent(state: Dict[str, Any]) -> Dict[str, Any]:
    """Architecture Agent: Detects database entities, queries the ServiceNow Knowledge Base (RAG),
    and decides the inheritance model with a Decision Trace (Confidence, Alternatives, Why).
    """
    requirements = state.get("requirements", {})
    actors = ", ".join(requirements.get("actors", []))
    frs = "\n- ".join(requirements.get("functional_requirements", []))
    
    print("[Architecture Agent] Deciding database entities and table inheritance with RAG and Decision Trace...")
    
    # RAG Retrieval from local Knowledge Base
    kb_context = retrieve_kb_context(["task", "cmdb_ci", "incident"])
    
    prompt = (
        "You are a Principal ServiceNow Architect.\n"
        "Your task is to identify the core database entities (tables) needed to support these requirements and decide their inheritance model.\n\n"
        f"Actors: {actors}\n"
        f"Functional Requirements:\n- {frs}\n\n"
        f"ServiceNow Dictionary Guidelines (RAG):\n{kb_context}\n\n"
        "Inheritance Rules:\n"
        "1. Deciding inheritance: For each table, determine whether it should extend:\n"
        "   - 'task': For requests, processes, tickets, incidents, or records needing workflow lifecycles, states, and assignment routing.\n"
        "   - 'cmdb_ci': For physical assets, devices, servers, or configuration items.\n"
        "   - null (standalone): For lookup data, HR registries, configuration parameters.\n"
        "2. **DECISION TRACE (EXPLAINABILITY)**: For each table choice, supply:\n"
        "   - `confidence`: Confidence score (0.0 to 1.0) e.g., 0.94.\n"
        "   - `alternatives_considered`: Other parent tables or custom models considered but rejected.\n"
        "   - `why_decision` (Explainability): A thorough explanation of why this inheritance model is selected, why alternative models were rejected, and how it aligns to ServiceNow best practices. (This will be shown when users click 'Why?' on the UI).\n"
        "3. CRITICAL CONSTRAINT: You MUST limit the total number of tables designed to at most 3 to 4 core tables. Keep the schema compact. "
        "Do NOT design custom tables for standard ServiceNow entities like Users, Staff, Guests, Vendors, or Companies. These are already handled by standard tables like sys_user and core_company. Only design custom tables for the core custom business processes (e.g. Guest Requests, Maintenance Tasks, Inspections, Benchmarks)!\n\n"
        "You must return a JSON object with this exact schema:\n"
        "{\n"
        "  \"entities\": [\n"
        "    {\n"
        "      \"name\": \"Entity/Table Label (e.g. Device Request)\",\n"
        "      \"description\": \"Description of what the table stores\",\n"
        "      \"extends_table\": \"task or cmdb_ci or null\",\n"
        "      \"rationale\": \"Short summary of the architectural choice\",\n"
        "      \"confidence\": 0.94,\n"
        "      \"alternatives_considered\": [\"custom standalone table\"],\n"
        "      \"why_decision\": \"Thorough explanation of the choice and alternative rejections for user explainability.\"\n"
        "    }\n"
        "  ]\n"
        "}"
    )
    
    result = invoke_llm_json(prompt, key_index=3, max_tokens=2560, preferred_model="llama-3.3-70b-versatile")
    entities = result.get("entities", [])
    
    if not isinstance(entities, list):
        entities = []
        
    if len(entities) > 4:
        entities = entities[:4]
        
    entities_list = []
    for e in entities:
        if isinstance(e, dict):
            ext = e.get("extends_table")
            if ext == "null" or ext == "None" or not ext:
                ext = None
            entities_list.append({
                "name": e.get("name", ""),
                "description": e.get("description", ""),
                "extends_table": ext,
                "rationale": e.get("rationale", "Custom table defined for application metadata."),
                "confidence": float(e.get("confidence", 0.95)),
                "alternatives_considered": e.get("alternatives_considered", []),
                "why_decision": e.get("why_decision", "Selected based on ServiceNow data dictionary rules.")
            })
            
    return {"entities": entities_list}
