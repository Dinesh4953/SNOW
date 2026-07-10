from typing import List, Dict, Any
from agents import invoke_llm_json

def run_security_agent(state: Dict[str, Any]) -> Dict[str, Any]:
    """Designs the application's roles, groups, test users, and ACL access matrices,
    strictly limiting roles/groups to at most 6.
    """
    tables = state.get("tables", [])
    scope_prefix = state.get("scope_prefix", "x_snc_app")
    requirements = state.get("requirements", {})
    existing_blueprint = state.get("existing_blueprint")
    
    tables_info = "\n".join([f"- {t['name']} (extends: {t.get('extends_table') or 'None'})" for t in tables])
    actors = ", ".join(requirements.get("actors", []))
    
    print("[Security Agent] Designing user groups, test users, and field-level ACLs (max 6 roles)...")
    
    existing_context = ""
    if existing_blueprint:
        existing_context = (
            f"\nAn existing application design already exists with security configurations:\n"
            f"Roles: {[r['name'] for r in existing_blueprint.get('roles', [])]}\n"
            f"Groups: {[g['name'] for g in existing_blueprint.get('groups', [])]}\n"
            f"ACLs: {[{'table': a['table'], 'field': a['field'], 'op': a['operation']} for a in existing_blueprint.get('acls', [])]}\n"
            f"Please update the security structure incrementally. Retain existing roles, groups, and ACLs unless they need changes."
        )

    prompt = (
        "Design the security access control list (ACL) rules, roles, and user groups for this ServiceNow scoped application.\n"
        f"Scope Prefix: {scope_prefix}\n"
        f"Actors: {actors}\n"
        f"Tables:\n{tables_info}\n\n"
        f"{existing_context}\n\n"
        "Guidelines:\n"
        "1. **CRITICAL ROLE LIMIT**: Limit the total number of roles and groups designed to **at most 6** (typically 3 to 6). Too many roles clutter ServiceNow security. Ensure they are professional and directly match the domain (e.g. for municipal services: Citizen, Permit Officer, Inspection Officer, Licensing Officer, Department Manager, City Administrator).\n"
        "2. Prefix roles with the scope prefix using an underscore, NOT a dot (e.g., 'x_snc_muni_citizen', 'x_snc_muni_permit_officer', 'x_snc_muni_admin'). ServiceNow scoped roles must conventionally use underscores to avoid platform evaluation edge cases.\n"
        "3. **ROLE EXPLAINABILITY & PERMISSIONS**: For every role, write a clear list of specific permissions granted (e.g. ['Read Compliance Check', 'Write Audit Resolution']) and a detailed rationale justifying why the role is needed.\n"
        "4. **USER GROUPS**: Create corresponding User Groups for the designed roles (create at least 3 to 5 distinct, professional user groups representing the main roles, e.g., 'Trial Operations', 'Clinical Coordinators', 'Compliance Reviewers', 'Administrators'). Assign the appropriate roles to these groups.\n"
        "5. Design Table-Level ACLs (read, write, create, delete) for all custom tables using these roles.\n"
        "6. **FIELD-LEVEL ACLs**: Design specific field-level ACL rules for sensitive fields (e.g. restricting read/write access of critical fields like 'trial_protocol' or approval/state fields to specific roles like manager/compliance, and blocking other roles). Specifically, identify administrative fields (e.g., 'company', 'budget_amount', 'status') that should ONLY be editable/writeable by the administrator role, and create specific field-level Write ACLs restricting write access solely to the administrator role while granting other roles only Read access.\n"
        "7. **ADMINISTRATOR ACCESS OVERRIDE**: The application administrator role (e.g., 'x_snc_app_admin') MUST be explicitly added to all table-level and field-level ACLs for Read, Write, Create, and Delete. No table or field should ever be hidden or blocked from the administrator under any circumstances!\n"
        "8. Define 1 or 2 mock test user accounts for each group with password 'Dinesh@2006!'.\n\n"
        "You must return a JSON object with this exact schema:\n"
        "{\n"
        "  \"roles\": [\n"
        "    {\n"
        "      \"name\": \"scope_prefix.role_name\",\n"
        "      \"description\": \"Description of role permissions\",\n"
        "      \"permissions\": [\"Read Compliance Check\", \"Write Audit Resolution\"],\n"
        "      \"rationale\": \"Responsible for reviewing audits and signing off checklists.\"\n"
        "    }\n"
        "  ],\n"
        "  \"groups\": [\n"
        "    {\n"
        "      \"name\": \"Group Name\",\n"
        "      \"roles\": [\"scope_prefix.role_name\"],\n"
        "      \"members\": [\"username\"]\n"
        "    }\n"
        "  ],\n"
        "  \"acls\": [\n"
        "    {\n"
        "      \"table\": \"table_name\",\n"
        "      \"field\": \"* or field_name\",\n"
        "      \"operation\": \"read or write or create or delete\",\n"
        "      \"roles\": [\"role_name\"]\n"
        "    }\n"
        "  ]\n"
        "}"
    )
    
    result = invoke_llm_json(prompt, key_index=1, max_tokens=2500, preferred_model="llama-3.3-70b-versatile")
    
    roles = result.get("roles", [])
    groups = result.get("groups", [])
    acls = result.get("acls", [])
    
    # Programmatically enforce the limit of 6 roles/groups as a safeguard
    if len(roles) > 6:
        roles = roles[:6]
    if len(groups) > 6:
        groups = groups[:6]
    
    # Support incremental merging
    existing_roles = {r["name"]: r for r in state.get("roles", [])}
    for r in roles:
        if isinstance(r, dict) and "name" in r:
            existing_roles[r["name"]] = r
            
    admin_role_name = f"{scope_prefix}.admin"
    if admin_role_name not in existing_roles:
        existing_roles[admin_role_name] = {"name": admin_role_name, "description": "Administrator with full application access."}
        
    mapped_roles = list(existing_roles.values())
    
    mapped_groups = []
    for g in groups:
        if isinstance(g, str):
            clean_name = g
            role_name = clean_name.lower().replace(" ", "_")
            assigned_roles = [f"{scope_prefix}.admin"]
            if any(k in clean_name.lower() for k in ["citizen", "user", "staff", "guest", "requester"]):
                assigned_roles = [f"{scope_prefix}.user"]
            mapped_groups.append({
                "name": clean_name,
                "roles": assigned_roles,
                "members": [role_name + "_user"]
            })
        elif isinstance(g, dict):
            mapped_groups.append({
                "name": g.get("name", ""),
                "roles": g.get("roles", []),
                "members": g.get("members", [])
            })
            
    mapped_acls = []
    if isinstance(acls, list):
        for a in acls:
            if isinstance(a, dict):
                mapped_acls.append({
                    "table": a.get("table", ""),
                    "field": a.get("field", "*"),
                    "operation": a.get("operation", "read"),
                    "roles": a.get("roles", []),
                    "active": True
                })
                
    return {
        "roles": mapped_roles,
        "groups": mapped_groups,
        "acls": mapped_acls
    }
