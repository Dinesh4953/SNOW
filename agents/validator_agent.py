from typing import Dict, Any, List
import copy
from agents import invoke_llm_json

def run_validator_agent(state: Dict[str, Any]) -> Dict[str, Any]:
    """Validator Agent: Performs post-generation quality auditing, checks for architectural flaws,
    calculates a validation architecture score, and compiles recommended improvements.
    """
    app_name = state.get("app_name", "ServiceNow Application")
    scope = state.get("scope_prefix", "")
    roles = state.get("roles", [])
    tables = state.get("tables", [])
    groups = state.get("groups", [])
    acls = state.get("acls", [])
    catalog_items = state.get("catalog_items", [])
    business_rules = state.get("business_rules", [])
    client_scripts = state.get("client_scripts", [])
    notifications = state.get("notifications", [])
    scheduled_jobs = state.get("scheduled_jobs", [])
    flows = state.get("flows", [])
    
    print("[Validator Agent] Performing quality audit and computing AI validation score...")
    
    # Condense scripts to avoid rate limit/token issues
    app_details = {
        "app_name": app_name,
        "scope_prefix": scope,
        "roles": roles,
        "tables": tables,
        "groups": groups,
        "acls": acls,
        "catalog_items": catalog_items,
        "business_rules": business_rules,
        "client_scripts": client_scripts,
        "notifications": notifications,
        "scheduled_jobs": scheduled_jobs,
        "flows": flows
    }
    
    condensed_details = copy.deepcopy(app_details)
    # Retain only components needed for structure validation to keep tokens under 6000 TPM
    keys_to_keep = ["app_name", "scope_prefix", "roles", "tables", "groups", "acls", "catalog_items", "business_rules", "client_scripts"]
    condensed_details = {k: condensed_details[k] for k in keys_to_keep if k in condensed_details}
    
    # Strip verbose explanation trace and documentation text
    if "tables" in condensed_details:
        for t in condensed_details["tables"]:
            t.pop("rationale", None)
            if "fields" in t:
                for f in t["fields"]:
                    f.pop("reason", None)
                    f.pop("description", None)
                    f.pop("why_decision", None)
                    f.pop("alternatives_considered", None)
                    f.pop("confidence", None)
                    
    if "business_rules" in condensed_details:
        for br in condensed_details["business_rules"]:
            if isinstance(br, dict):
                br.pop("script", None)
    if "client_scripts" in condensed_details:
        for cs in condensed_details["client_scripts"]:
            if isinstance(cs, dict):
                cs.pop("script", None)
    if "catalog_items" in condensed_details:
        for item in condensed_details["catalog_items"]:
            if isinstance(item, dict):
                item.pop("description", None)
                if "scripts" in item:
                    item.pop("scripts", None)

    prompt = (
        "You are an expert ServiceNow Technical Quality Reviewer.\n"
        "Your task is to run an automated architectural check on the designed scoped application blueprint and provide a score and list of improvements.\n\n"
        f"Application Configuration under review:\n{condensed_details}\n\n"
        "Please check the blueprint for the following common issues:\n"
        "1. Duplicate Fields: Does a table extend 'task' or 'cmdb_ci' but redeclares inherited fields? "
        "(e.g., if extends 'task', standard fields like 'state', 'priority', 'short_description', 'description', 'assignment_group', 'assigned_to', 'number', 'company' are already inherited and MUST NOT be declared as custom fields).\n"
        "2. Wrong Reference: Do reference fields link to text or target wrong tables? (e.g. requester should reference 'sys_user', department should reference 'cmn_department', company should reference 'core_company').\n"
        "3. Wrong Parent Table: Did a service request or business workflow table extend 'cmdb_ci' (hallucination) or stay custom when it should extend 'task' to inherit approvals/assignments?\n"
        "4. Missing SLA/Scheduled Jobs: Does a request process require escalation/SLA checking, but has no scheduled job or SLA engine defined?\n"
        "5. Missing Notifications: Are there no notifications defined for when a record is assigned or status changes?\n"
        "6. Missing Portal Entry: Are there request tables that don't have a corresponding Service Catalog Item?\n"
        "7. Roles/Groups Bloat: Are there more than 6 roles or groups defined?\n\n"
        "Based on these audits, formulate a validation score from 0 to 100. A perfect design gets 100. "
        "Each found issue should deduct 5-10 points. List clear, actionable improvements.\n\n"
        "You must return a JSON object with this exact schema:\n"
        "{\n"
        "  \"validator_score\": 91,\n"
        "  \"validator_improvements\": [\n"
        "    \"Use Task instead of custom table for ...\",\n"
        "    \"Department field in ... should reference cmn_department\",\n"
        "    \"Requester field in ... should reference sys_user\",\n"
        "    \"Remove duplicate inherited field ... from ...\"\n"
        "  ],\n"
        "  \"validator_explanation\": \"Summary of why this score was given, highlighting the compliance level.\"\n"
        "}"
    )
    
    result = invoke_llm_json(prompt, key_index=1, max_tokens=3000, preferred_model="llama-3.3-70b-versatile")
    
    score = result.get("validator_score", 90)
    improvements = result.get("validator_improvements", [])
    explanation = result.get("validator_explanation", "Audit completed.")
    
    if not isinstance(improvements, list):
        improvements = []
        
    return {
        "validator_score": int(score),
        "validator_improvements": improvements,
        "validator_explanation": explanation
    }
