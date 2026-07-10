from typing import List, Dict, Any, Optional
from agents import invoke_llm_json

def run_workflow_agent(state: Dict[str, Any]) -> Dict[str, Any]:
    """Designs business rules, client scripts, scheduled jobs, notifications,
    UI policies, form layouts, and flows, ensuring automation scripts are highly business-specific.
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
        
    print("[Workflow Agent] Designing Business Rules, Client Scripts, Notifications, and Jobs...")
    
    existing_context = ""
    if existing_blueprint:
        existing_context = (
            f"\nAn existing application design already exists with automation elements:\n"
            f"Business Rules: {[br['name'] for br in existing_blueprint.get('business_rules', [])]}\n"
            f"Client Scripts: {[cs['name'] for cs in existing_blueprint.get('client_scripts', [])]}\n"
            f"UI Policies: {[uip['short_description'] for uip in existing_blueprint.get('ui_policies', [])]}\n"
            f"Flows: {[f['name'] for f in existing_blueprint.get('flows', [])]}\n"
            f"Please modify/update these workflows incrementally. Retain existing workflows unless they need changes."
        )

    prompt = (
        "Design server-side and client-side logic, notifications, jobs, modules, UI policies, form layouts, and flows for this ServiceNow application.\n"
        f"Scope Prefix: {scope_prefix}\n"
        f"Tables & Fields:\n{tables_info}\n"
        f"Functional Requirements:\n- {frs}\n\n"
        f"{existing_context}\n\n"
        "Guidelines:\n"
        "1. **BUSINESS-SPECIFIC CLIENT SCRIPTS & GLIDEAJAX**:\n"
        "   - You MUST generate client scripts and business rules that are contextually realistic and business-specific to the application domain.\n"
        "   - Write advanced client scripts that use **GlideAjax** to query a server-side Script Include (e.g. calling a client callable script GetLocationDetails using GlideAjax) to auto-populate related fields like Department, Manager, or Site Address rather than setting hardcoded client strings.\n"
        "   - Ensure scripts contain complete, syntax-valid JavaScript wrappers: `function onLoad() { ... }` or `function onChange(control, oldValue, newValue, isLoading) { ... }` or `function onSubmit() { ... }`.\n"
        "2. **UI Policies (`sys_ui_policy`):** Create UI Policies to dynamically control field visibility, read-only, and mandatory states on form views. Make sure these UI policies also enforce business-specific rules rather than generic ones.\n"
        "3. **ROBUST BUSINESS RULES & ABORT ACTIONS**:\n"
        "   - Create Business Rules (`sys_script`) for database validations and data integrity. Wrapped in `(function executeRule(current, previous) { ... })(current, previous);`.\n"
        "   - When fields are missing or values are invalid, DO NOT default them to placeholders. Instead, **abort the database action** and show an error message: `gs.addErrorMessage('Error message'); current.setAbortAction(true);`.\n"
        "4. Create Notifications (`sysevent_email_action`) and Events (`sysevent_register`) for transactional communications. E.g., trigger when a record is assigned or state changes.\n"
        "5. **SAFE SCHEDULED JOBS**:\n"
        "   - Create Scheduled Jobs (`sysauto_script`) to execute background script sweeps. E.g., checking SLA expirations or sending daily reminders.\n"
        "   - Design Scheduled Jobs with safe business logic rules: DO NOT blindly sweep table statuses (e.g., don't set status='in_progress' daily). Use date logic (e.g., check `start_date <= gs.daysAgo(0) && current.state == 'pending'`) and avoid changing completed/cancelled statuses.\n"
        "6. Create clean Module Navigation links (`sys_app_module`) under the application menu.\n"
        "7. Design form layouts (`sys_ui_section`) by partitioning fields into grid sections.\n"
        "8. **COMPLEX MULTI-STAGE FLOWS**:\n"
        "   - Design realistic, multi-stage Flow Designer Flows (e.g. Trigger: Service Catalog -> Approval from Manager -> Compliance Review -> Security Review -> Update Status -> Activation Notification).\n\n"
        "You must return a JSON object with this exact schema:\n"
        "{\n"
        "  \"business_rules\": [\n"
        "    {\n"
        "      \"name\": \"Name\",\n"
        "      \"table\": \"table_name\",\n"
        "      \"when\": \"before or after\",\n"
        "      \"insert\": true,\n"
        "      \"update\": true,\n"
        "      \"script\": \"Javascript code\"\n"
        "    }\n"
        "  ],\n"
        "  \"client_scripts\": [\n"
        "    {\n"
        "      \"name\": \"Name\",\n"
        "      \"table\": \"table_name\",\n"
        "      \"type\": \"onLoad or onChange or onSubmit\",\n"
        "      \"field\": \"field_name_or_null\",\n"
        "      \"script\": \"Javascript code\"\n"
        "    }\n"
        "  ],\n"
        "  \"notifications\": [\n"
        "    {\n"
        "      \"name\": \"Name\",\n"
        "      \"event_name\": \"event_name_dot_separated\",\n"
        "      \"subject\": \"Subject\",\n"
        "      \"body\": \"HTML body\",\n"
        "      \"recipient_groups\": [\"Group Name\"],\n"
        "      \"recipient_fields\": [\"assigned_to\"]\n"
        "    }\n"
        "  ],\n"
        "  \"scheduled_jobs\": [\n"
        "    {\n"
        "      \"name\": \"Name\",\n"
        "      \"run_type\": \"daily\",\n"
        "      \"run_time\": \"23:00:00 (HH:MM:SS format)\",\n"
        "      \"script\": \"Javascript code\"\n"
        "    }\n"
        "  ],\n"
        "  \"modules\": [\n"
        "    {\n"
        "      \"title\": \"Title\",\n"
        "      \"table\": \"table_name\",\n"
        "      \"filter\": \"active=true\",\n"
        "      \"roles\": [\"role_name\"]\n"
        "    }\n"
        "  ],\n"
        "  \"ui_policies\": [\n"
        "    {\n"
        "      \"table\": \"table_name\",\n"
        "      \"short_description\": \"Description\",\n"
        "      \"conditions\": \"state=delivered\",\n"
        "      \"actions\": [\n"
        "        {\n"
        "          \"field\": \"field_name\",\n"
        "          \"visible\": \"true or false or leave_alone\",\n"
        "          \"mandatory\": \"true or false or leave_alone\",\n"
        "          \"disabled\": \"true or false or leave_alone\"\n"
        "        }\n"
        "      ]\n"
        "    }\n"
        "  ],\n"
        "  \"form_sections\": [\n"
        "    {\n"
        "      \"table\": \"table_name\",\n"
        "      \"title\": \"Section Title\",\n"
        "      \"fields\": [\"field_name\"]\n"
        "    }\n"
        "  ],\n"
        "  \"flows\": [\n"
        "    {\n"
        "      \"name\": \"Flow Name\",\n"
        "      \"trigger\": {\n"
        "        \"type\": \"Service Catalog or Created or Updated\",\n"
        "        \"table\": \"table_name_or_null\"\n"
        "      },\n"
        "      \"actions\": [\n"
        "        {\n"
        "          \"name\": \"Action Name\",\n"
        "          \"config\": \"Configuration detail\"\n"
        "        }\n"
        "      ]\n"
        "    }\n"
        "  ]\n"
        "}"
    )
    
    result = invoke_llm_json(prompt, key_index=3, max_tokens=4000, preferred_model="llama-3.3-70b-versatile")
    
    brs = result.get("business_rules", [])
    cs = result.get("client_scripts", [])
    notifs = result.get("notifications", [])
    jobs = result.get("scheduled_jobs", [])
    mods = result.get("modules", [])
    uip = result.get("ui_policies", [])
    fsec = result.get("form_sections", [])
    flw = result.get("flows", [])
        
    mapped_brs = []
    for b in brs:
        if isinstance(b, dict):
            mapped_brs.append({
                "name": b.get("name"),
                "table": b.get("table"),
                "when": b.get("when", "before"),
                "insert": b.get("insert", True),
                "update": b.get("update", True),
                "script": b.get("script")
            })
            
    mapped_cs = []
    for c_item in cs:
        if isinstance(c_item, dict):
            mapped_cs.append({
                "name": c_item.get("name"),
                "table": c_item.get("table"),
                "type": c_item.get("type", "onLoad"),
                "field": c_item.get("field"),
                "script": c_item.get("script")
            })
            
    mapped_notifs = []
    for n in notifs:
        if isinstance(n, dict):
            mapped_notifs.append({
                "name": n.get("name"),
                "event_name": n.get("event_name"),
                "subject": n.get("subject"),
                "body": n.get("body"),
                "recipient_groups": n.get("recipient_groups", []),
                "recipient_fields": n.get("recipient_fields", [])
            })
            
    mapped_jobs = []
    for j in jobs:
        if isinstance(j, dict):
            mapped_jobs.append({
                "name": j.get("name"),
                "run_type": j.get("run_type", "daily"),
                "script": j.get("script")
            })
            
    mapped_mods = []
    for m in mods:
        if isinstance(m, dict):
            mapped_mods.append({
                "title": m.get("title"),
                "table": m.get("table"),
                "filter": m.get("filter"),
                "roles": m.get("roles", [])
            })
 
    mapped_uip = []
    for p in uip:
        if isinstance(p, dict):
            actions_list = p.get("actions", [])
            mapped_actions = []
            for act in actions_list:
                if isinstance(act, dict):
                    mapped_actions.append({
                        "field": act.get("field"),
                        "visible": act.get("visible", "leave_alone"),
                        "mandatory": act.get("mandatory", "leave_alone"),
                        "disabled": act.get("disabled", "leave_alone")
                    })
            mapped_uip.append({
                "table": p.get("table"),
                "short_description": p.get("short_description"),
                "conditions": p.get("conditions"),
                "actions": mapped_actions
            })
 
    mapped_fsec = []
    for s in fsec:
        if isinstance(s, dict):
            mapped_fsec.append({
                "table": s.get("table"),
                "title": s.get("title", "General"),
                "fields": s.get("fields", [])
            })
 
    mapped_flw = []
    for f in flw:
        if isinstance(f, dict):
            t_data = f.get("trigger", {})
            actions_list = f.get("actions", [])
            mapped_actions = []
            for act in actions_list:
                if isinstance(act, dict):
                    mapped_actions.append({
                        "name": act.get("name"),
                        "config": act.get("config")
                    })
            mapped_flw.append({
                "name": f.get("name"),
                "trigger": {
                    "type": t_data.get("type") if isinstance(t_data, dict) else "Service Catalog",
                    "table": t_data.get("table") if isinstance(t_data, dict) else None
                },
                "actions": mapped_actions
            })
            
    return {
        "business_rules": mapped_brs,
        "client_scripts": mapped_cs,
        "notifications": mapped_notifs,
        "scheduled_jobs": mapped_jobs,
        "modules": mapped_mods,
        "ui_policies": mapped_uip,
        "form_sections": mapped_fsec,
        "flows": mapped_flw
    }
