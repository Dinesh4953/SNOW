from typing import List, Dict, Any, Optional
from agents import invoke_llm_json

def run_table_agent(state: Dict[str, Any]) -> Dict[str, Any]:
    """Maps logical entities (from Architecture Agent) to ServiceNow scoped tables, 
    defining names, labels, suffixes, and preserving pre-determined inheritance/rationales and decision traces.
    """
    entities = state.get("entities", [])
    existing_blueprint = state.get("existing_blueprint")
    
    entities_str = "\n".join([
        f"- {e.get('name')}: {e.get('description')} (Extends: {e.get('extends_table') or 'null'}, Rationale: {e.get('rationale')}, Confidence: {e.get('confidence')}, Alternatives: {e.get('alternatives_considered')})"
        for e in entities
    ])
    
    print("[Table Agent] Mapping logical entities to ServiceNow table structures with Decision Trace...")
    
    existing_context = ""
    if existing_blueprint:
        existing_context = (
            f"\nAn existing application design already exists:\n"
            f"App Name: {existing_blueprint.get('app_name')}\n"
            f"Scope Prefix: {existing_blueprint.get('scope_prefix')}\n"
            f"Existing Tables: {[{'name': t['name'], 'extends': t.get('extends_table')} for t in existing_blueprint.get('tables', [])]}\n"
            f"Modify/update the schema incrementally. Retain existing tables unless they need to be replaced."
        )

    prompt = (
        "Based on these pre-decided architecture entities, generate the ServiceNow application name, scope prefix, and tables list.\n"
        "Remember ServiceNow naming rules:\n"
        "1. Scoped tables must reside in the app scope. Generate a unique scope prefix based on the application name, starting with 'x_snc_' followed by a 3 to 8 character snake_case abbreviation of the app name (e.g., if the app is 'Clinical Trial Management', generate 'x_snc_clin_trial'). Table names will be prefix + '_' + suffix (e.g., x_snc_clin_trial_request).\n"
        "2. Table Suffix: Choose a snake_case suffix for each table. Keep it short (at most 15 characters long) so prefix + suffix fits inside 30 characters.\n"
        "3. Inheritance & Rationale: You MUST preserve the exact `extends_table` and `rationale` pre-decided for each entity. Do not override or ignore them.\n\n"
        f"{existing_context}\n\n"
        f"Pre-Decided Entities:\n{entities_str}\n\n"
        "You must return a JSON object with this exact schema:\n"
        "{\n"
        "  \"app_name\": \"App Name\",\n"
        "  \"scope_prefix\": \"x_snc_scope_prefix\",\n"
        "  \"tables\": [\n"
        "    {\n"
        "      \"logical_name\": \"Entity Name matching the input list\",\n"
        "      \"label\": \"ServiceNow Label (e.g. Device Request)\",\n"
        "      \"suffix\": \"snake_case_suffix (e.g. device_request)\",\n"
        "      \"extends_table\": \"must match the pre-decided extends_table (task, cmdb_ci, or null)\",\n"
        "      \"rationale\": \"must match the pre-decided rationale\"\n"
        "    }\n"
        "  ]\n"
        "}"
    )
    
    result = invoke_llm_json(prompt, key_index=3, max_tokens=1024, preferred_model="llama-3.3-70b-versatile")
    
    app_name = result.get("app_name", "Generated App")
    scope_prefix = result.get("scope_prefix", "x_snc_app")
    tables = result.get("tables", [])
    if not isinstance(tables, list):
        tables = []
        
    if len(tables) > 4:
        tables = tables[:4]
        
    existing_tables_fields = {}
    if existing_blueprint and "tables" in existing_blueprint:
        for t in existing_blueprint["tables"]:
            existing_tables_fields[t["name"]] = t.get("fields", [])
    
    tables_list = []
    entity_map = {e["name"].lower(): e for e in entities}
    
    for t in tables:
        if isinstance(t, dict):
            logical_name = t.get("logical_name", "")
            suffix = t.get("suffix", "")
            label = t.get("label", "")
            extends_table = t.get("extends_table")
            rationale = t.get("rationale", "")
            confidence = 0.95
            alternatives = []
            why = "Configured based on ServiceNow dictionary rules."
            
            matched_ent = entity_map.get(logical_name.lower()) or entity_map.get(label.lower())
            if matched_ent:
                extends_table = matched_ent.get("extends_table")
                rationale = matched_ent.get("rationale")
                confidence = matched_ent.get("confidence", 0.95)
                alternatives = matched_ent.get("alternatives_considered", [])
                why = matched_ent.get("why_decision", "")
        else:
            suffix = str(t).lower().replace(" ", "_")
            label = str(t)
            extends_table = None
            rationale = "Custom table defined for application metadata."
            confidence = 0.95
            alternatives = []
            why = "Configured based on ServiceNow dictionary rules."
            
        if extends_table == "null" or extends_table == "None" or not extends_table:
            extends_table = None
            
        if suffix.startswith(scope_prefix):
            full_table_name = suffix
        else:
            full_table_name = f"{scope_prefix}_{suffix}"
            
        fields = existing_tables_fields.get(full_table_name, [])
            
        tables_list.append({
            "name": full_table_name,
            "label": label,
            "extends_table": extends_table,
            "rationale": rationale,
            "confidence": confidence,
            "alternatives_considered": alternatives,
            "why_decision": why,
            "fields": fields
        })
        
    return {
        "app_name": app_name,
        "scope_prefix": scope_prefix,
        "tables": tables_list
    }
