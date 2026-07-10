from typing import List, Dict, Any, Optional
from agents import invoke_llm_json

def run_catalog_agent(state: Dict[str, Any]) -> Dict[str, Any]:
    """Designs Service Catalog items, variables, and Catalog Client Scripts,
    ensuring variables are highly context-specific to the service type.
    """
    tables = state.get("tables", [])
    scope_prefix = state.get("scope_prefix", "x_snc_app")
    requirements = state.get("requirements", {})
    existing_blueprint = state.get("existing_blueprint")
    frs = "\n- ".join(requirements.get("functional_requirements", []))
    
    tables_info = ""
    for t in tables:
        fields_str = ", ".join([f"{f['name']} ({f['type']})" for f in t.get("fields", [])])
        tables_info += f"- {t['name']} (extends: {t.get('extends_table') or 'None'}). Fields: {fields_str}\n"
        
    print("[Catalog Agent] Designing Service Catalog items and business-specific variables...")
    
    existing_context = ""
    if existing_blueprint:
        existing_context = (
            f"\nAn existing application design already exists with catalog items:\n"
            f"{[{'name': c['name'], 'variables': [v['name'] for v in c.get('variables', [])]} for c in existing_blueprint.get('catalog_items', [])]}\n"
            f"Please update the catalog items incrementally. Preserve existing catalog items, variables, and scripts unless they need changes."
        )

    prompt = (
        "Design Service Catalog items for this application to let users submit requests from the Service Portal.\n"
        f"Scope Prefix: {scope_prefix}\n"
        f"Tables & Fields:\n{tables_info}\n"
        f"Functional Requirements:\n- {frs}\n\n"
        f"{existing_context}\n\n"
        "Guidelines:\n"
        "1. Create a Catalog Item for any request-based table (e.g., 'Building Permit Request' or 'Noise Complaint').\n"
        "2. **BUSINESS-SPECIFIC VARIABLES & VARIABLE SETS (DO NOT USE GENERIC VARIABLES)**:\n"
        "   - You MUST generate variables that are custom-designed for the specific type of service item under design.\n"
        "   - Do NOT generate generic variables like 'Priority', 'Description', or 'Approval Checkbox' for all catalog items. This is unrealistic.\n"
        "   - **VARIABLE SETS**: Group common, reusable variables together into logical **Variable Sets** (e.g. design a 'Location Details' Variable Set containing Address, State, and Country, rather than duplicating individual location fields across forms). Document these Variable Sets in the design summary.\n"
        "   - For example, a 'Building Permit' catalog item should have variables like: Construction Address, Building Type (Residential/Commercial), Estimated Cost, Property Owner Name, and Document Upload reference.\n"
        "   - A 'Noise Complaint' catalog item should have variables like: Location/Address, Time of Occurrence, Noise Type (Loud Music, Construction, Barking Dog), and Photo/Evidence upload.\n"
        "   - Map types correctly: Reference (sys_user or core_company), Select Box (choices list), Single Line Text, Checkbox.\n"
        "3. **RICH FORM FIELDS**: For each Catalog Item, generate a highly complete and detailed form by including at least 5 to 8 business-specific variables (questions) capturing all relevant attributes of the request (e.g., for clinical trials: trial sponsor company, therapeutic area, estimated cost, estimated start date, investigator email, phase, and target patient count).\n"
        "4. Implement Catalog Client Scripts (onLoad, onChange, onSubmit) using standard ServiceNow client APIs (g_form):\n"
        "   - onLoad: E.g., auto-populate the requester variable with the current user (`g_form.setValue('requester', g_user.userID);`).\n"
        "   - onChange: E.g., if permit type is 'Commercial', show estimated area and architect name; if 'Residential', hide them.\n"
        "   - Ensure scripts contain complete, syntax-valid JavaScript wrappers: `function onLoad() { ... }` or `function onChange(control, oldValue, newValue, isLoading) { ... }` or `function onSubmit() { ... }`.\n\n"
        "You must return a JSON object with this exact schema:\n"
        "{\n"
        "  \"catalog_items\": [\n"
        "    {\n"
        "      \"name\": \"Catalog Item Name (e.g., Building Permit Request)\",\n"
        "      \"description\": \"Description of the catalog item\",\n"
        "      \"variables\": [\n"
        "        {\n"
        "          \"name\": \"variable_name_snake_case (e.g., construction_address)\",\n"
        "          \"label\": \"Display Label (e.g., Construction Address)\",\n"
        "          \"type\": \"Select Box or Single Line Text or Reference or Checkbox\",\n"
        "          \"reference_table\": \"sys_user or core_company or null\",\n"
        "          \"choices\": [\"Option 1\", \"Option 2\"],\n"
        "          \"mandatory\": false,\n"
        "          \"order\": 100\n"
        "        }\n"
        "      ],\n"
        "      \"scripts\": [\n"
        "        {\n"
        "          \"name\": \"Script Name (e.g., Toggle Permit Fields)\",\n"
        "          \"type\": \"onLoad or onChange or onSubmit\",\n"
        "          \"variable\": \"variable_name_snake_case_or_null\",\n"
        "          \"script\": \"Javascript code\"\n"
        "        }\n"
        "      ]\n"
        "    }\n"
        "  ]\n"
        "}"
    )
    
    result = invoke_llm_json(prompt, key_index=2, max_tokens=3000, preferred_model="llama-3.3-70b-versatile")
    items = result.get("catalog_items", [])
        
    mapped_items = []
    for item in items:
        if isinstance(item, dict):
            name = item.get("name")
            desc = item.get("description", "")
            vars_list = item.get("variables", [])
            scripts_list = item.get("scripts", [])
        else:
            name = ""
            desc = ""
            vars_list = []
            scripts_list = []
            
        mapped_vars = []
        for v in vars_list:
            if isinstance(v, dict):
                ref_tbl = v.get("reference_table")
                if ref_tbl == "null" or ref_tbl == "None" or not ref_tbl:
                    ref_tbl = None
                mapped_vars.append({
                    "name": v.get("name"),
                    "label": v.get("label"),
                    "type": v.get("type", "Single Line Text"),
                    "reference_table": ref_tbl,
                    "choices": v.get("choices"),
                    "mandatory": v.get("mandatory", False),
                    "order": v.get("order", 100)
                })
                
        mapped_scripts = []
        for s in scripts_list:
            if isinstance(s, dict):
                mapped_scripts.append({
                    "name": s.get("name"),
                    "type": s.get("type", "onChange"),
                    "variable": s.get("variable"),
                    "script": s.get("script")
                })
                
        mapped_items.append({
            "name": name,
            "description": desc,
            "variables": mapped_vars,
            "scripts": mapped_scripts
        })
        
    return {
        "catalog_items": mapped_items
    }
