from typing import List, Dict, Any, Optional
from agents import invoke_llm_json, retrieve_kb_context

def run_field_agent(state: Dict[str, Any]) -> Dict[str, Any]:
    """Generates schema fields for tables with explanation rationales, 
    RAG support, and Decision Trace explainability (Confidence, Alternatives, Why).
    """
    tables = state.get("tables", [])
    requirements = state.get("requirements", {})
    existing_blueprint = state.get("existing_blueprint")
    frs = "\n- ".join(requirements.get("functional_requirements", []))
    
    table_info = "\n".join([
        f"- Table: {t.get('name')} (Label: {t.get('label')}, Extends: {t.get('extends_table') or 'None'}, Rationale: {t.get('rationale')})" 
        for t in tables
    ])
    
    print("[Field Agent] Designing schema fields for tables with RAG and Decision Trace...")
    
    # RAG Retrieval from local Knowledge Base
    kb_context = retrieve_kb_context(["sys_user", "cmn_department", "core_company", "sys_user_group"])
    
    prompt = (
        "Design columns/fields for each of the following tables based on the requirements.\n\n"
        f"Tables under design:\n{table_info}\n\n"
        f"Functional Requirements:\n- {frs}\n\n"
        f"ServiceNow Reference Standards (RAG):\n{kb_context}\n\n"
        f"{existing_context if 'existing_context' in locals() else ''}\n\n"
        "ServiceNow Schema Design Guidelines:\n"
        "1. **DO NOT DUPLICATE INHERITED FIELDS**: "
        "   - If a table extends 'task', do NOT declare: number, state, priority, short_description, description, assignment_group, assigned_to, company, comments, work_notes.\n"
        "   - If a table extends 'cmdb_ci', do NOT declare: name, asset, company, serial_number, cost.\n"
        "2. **STANDARD REFERENCES**: Use standard ServiceNow system tables for relationships:\n"
        "   - User reference -> sys_user\n"
        "   - Department reference -> cmn_department\n"
        "   - Company reference -> core_company\n"
        "   - Group reference -> sys_user_group\n"
        "3. **DECISION TRACE (EXPLAINABILITY)**: For every field (especially reference and choice fields), supply:\n"
        "   - `confidence`: Confidence score (0.0 to 1.0) e.g., 0.96.\n"
        "   - `alternatives_considered`: Other field types or referenced tables considered but rejected.\n"
        "   - `why_decision` (Explainability): Detailed explanation of why this field type and reference target are chosen, why alternatives were rejected, and how it avoids data duplication. (This will be shown when users click 'Why?' on the UI).\n"
        "4. Provide choices for choice fields.\n\n"
        "You must return a JSON object with this exact schema:\n"
        "{\n"
        "  \"tables_fields\": [\n"
        "    {\n"
        "      \"table_name\": \"internal_table_name\",\n"
        "      \"fields\": [\n"
        "        {\n"
        "          \"name\": \"column_name_in_snake_case (e.g. requester)\",\n"
        "          \"label\": \"Display Label (e.g. Requester)\",\n"
        "          \"type\": \"string or integer or boolean or reference or choice or datetime\",\n"
        "          \"max_length\": 40,\n"
        "          \"mandatory\": false,\n"
        "          \"reference_table\": \"sys_user or core_company or cmn_department or null\",\n"
        "          \"choices\": [\"Option 1\", \"Option 2\"],\n"
        "          \"reason\": \"Short reason summary\",\n"
        "          \"confidence\": 0.96,\n"
        "          \"alternatives_considered\": [\"string field\", \"core_company\"],\n"
        "          \"why_decision\": \"Detailed explanation of why referencing sys_user is best to leverage profiles and avoid text duplication.\"\n"
        "        }\n"
        "      ]\n"
        "    }\n"
        "  ],\n"
        "  \"relationships\": [\n"
        "    {\n"
        "      \"from_table\": \"source_table_name\",\n"
        "      \"to_table\": \"target_table_name\",\n"
        "      \"field\": \"field_name\",\n"
        "      \"type\": \"reference\",\n"
        "      \"description\": \"Description of the relationship\"\n"
        "    }\n"
        "  ],\n"
        "  \"best_practices\": [\n"
        "    {\n"
        "      \"rule\": \"Rule followed\",\n"
        "      \"benefit\": \"Benefit explanation\"\n"
        "    }\n"
        "  ]\n"
        "}"
    )
    
    result = invoke_llm_json(prompt, key_index=4, max_tokens=4000, preferred_model="llama-3.3-70b-versatile")
    
    tables_fields = result.get("tables_fields", [])
    relationships = result.get("relationships", [])
    best_practices = result.get("best_practices", [])
    
    tables_map = {t["name"]: t for t in tables}
    
    def parse_field(f):
        if isinstance(f, dict):
            name = f.get("name", "")
            label = f.get("label", name.replace("_", " ").capitalize())
            field_type = f.get("type", "string")
            max_length = f.get("max_length", 40)
            mandatory = f.get("mandatory", False)
            reference_table = f.get("reference_table")
            choices = f.get("choices")
            reason = f.get("reason", "Field created for metadata.")
            confidence = float(f.get("confidence", 0.95))
            alternatives = f.get("alternatives_considered", [])
            why = f.get("why_decision", "Configured to link profiles and follow dictionary standards.")
        else:
            name = str(f).lower().replace(" ", "_")
            label = str(f).replace("_", " ").capitalize()
            field_type = "string"
            max_length = 40
            mandatory = False
            reference_table = None
            choices = None
            reason = "Auto-parsed field."
            confidence = 0.95
            alternatives = []
            why = "Configured to link profiles and follow dictionary standards."
            
        if reference_table == "null" or reference_table == "None" or not reference_table:
            reference_table = None

        return {
            "name": name,
            "label": label,
            "type": field_type,
            "max_length": max_length,
            "mandatory": mandatory,
            "reference_table": reference_table,
            "choices": choices,
            "reason": reason,
            "confidence": confidence,
            "alternatives_considered": alternatives,
            "why_decision": why
        }

    def merge_fields(existing_fields, new_fields):
        existing_map = {f["name"]: f for f in existing_fields}
        for nf in new_fields:
            existing_map[nf["name"]] = nf
        return list(existing_map.values())

    if isinstance(tables_fields, list):
        for tf in tables_fields:
            if isinstance(tf, dict):
                table_name = tf.get("table_name", "")
                fields = tf.get("fields", [])
                
                matched_table = None
                for k in tables_map.keys():
                    if k == table_name or k.lower() == table_name.lower() or k.lower().endswith(f"_{table_name.lower()}") or table_name.lower().endswith(f"_{k.lower()}"):
                        matched_table = tables_map[k]
                        break
                        
                if matched_table is not None:
                    parsed_fields = []
                    extends = matched_table.get("extends_table") or ""
                    extends = extends.lower()
                    
                    for f in fields:
                        parsed = parse_field(f)
                        fname = parsed["name"].lower()
                        
                        if extends == "task" and fname in [
                            "number", "state", "priority", "short_description", "description", 
                            "assignment_group", "assigned_to", "company", "work_notes", "comments", 
                            "opened_by", "sys_created_on", "sys_updated_on"
                        ]:
                            continue
                            
                        if extends == "cmdb_ci" and fname in [
                            "name", "asset", "company", "serial_number", "model_number", "cost", "install_date"
                        ]:
                            continue
                            
                        parsed_fields.append(parsed)
                        
                    matched_table["fields"] = merge_fields(matched_table.get("fields", []), parsed_fields)

    scope_prefix = state.get("scope_prefix", "x_snc_app")
    roles = [
        {"name": f"{scope_prefix}.user", "description": "General user of the application."},
        {"name": f"{scope_prefix}.admin", "description": "Administrator with full application access."}
    ]
    
    return {
        "tables": list(tables_map.values()),
        "roles": roles,
        "relationships": relationships,
        "best_practices": best_practices
    }
