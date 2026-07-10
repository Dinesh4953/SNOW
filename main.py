import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from models import GenerateRequest, DeployRequest, AppBlueprint, FixRequest
from fastapi.responses import HTMLResponse
from agents import invoke_llm_json
from agents.validator_agent import run_validator_agent
from graph import create_architect_graph
from servicenow_client import ServiceNowClient
from config import Config
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="ServiceNow AI Solution Architect Backend",
    description="Translates natural language requirements into ServiceNow scoped applications.",
    version="1.0.0"
)

# Enable CORS for frontend connectivity
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def startup_event():
    # Print configuration verification on startup
    errors = Config.validate()
    if errors:
        for err in errors:
            logger.warning(f"Config Validation Warning: {err}")
    else:
        logger.info("Configuration successfully loaded and validated.")
        logger.info(f"Using Groq Model: {Config.GROQ_MODEL}")

@app.post("/api/generate", response_model=AppBlueprint)
def generate_app_blueprint(request: GenerateRequest):
    """Triggers the LangGraph agent swarm to construct or modify the scoped application blueprint."""
    try:
        logger.info(f"Received generation request: {request.problem_statement}")
        
        # Compile and run the LangGraph
        graph = create_architect_graph()
        initial_state = {
            "problem_statement": request.problem_statement,
            "existing_blueprint": request.existing_blueprint.dict() if request.existing_blueprint else None,
            "requirements": {},
            "entities": [],
            "app_name": "",
            "scope_prefix": "",
            "description": f"Custom application generated from: '{request.problem_statement[:50]}...'",
            "roles": [],
            "tables": [],
            "groups": [],
            "acls": [],
            "catalog_items": [],
            "notifications": [],
            "business_rules": [],
            "client_scripts": [],
            "scheduled_jobs": [],
            "modules": [],
            "ui_policies": [],
            "form_sections": [],
            "flows": [],
            "summary": "",
            "relationships": [],
            "loopholes": [],
            "best_practices": [],
            "architecture_score": None,
            "cost_estimation": None
        }
        
        final_state = graph.invoke(initial_state)
        
        # Format output as AppBlueprint
        blueprint = AppBlueprint(
            app_name=final_state.get("app_name", "Generated App"),
            scope_prefix=final_state.get("scope_prefix", "x_snc_app"),
            description=final_state.get("description", "Generated application."),
            roles=final_state.get("roles", []),
            tables=final_state.get("tables", []),
            groups=final_state.get("groups", []),
            acls=final_state.get("acls", []),
            catalog_items=final_state.get("catalog_items", []),
            notifications=final_state.get("notifications", []),
            business_rules=final_state.get("business_rules", []),
            client_scripts=final_state.get("client_scripts", []),
            scheduled_jobs=final_state.get("scheduled_jobs", []),
            modules=final_state.get("modules", []),
            ui_policies=final_state.get("ui_policies", []),
            form_sections=final_state.get("form_sections", []),
            flows=final_state.get("flows", []),
            summary=final_state.get("summary", ""),
            # Advanced design advisor features
            architecture_score=final_state.get("architecture_score"),
            cost_estimation=final_state.get("cost_estimation"),
            relationships=final_state.get("relationships", []),
            loopholes=final_state.get("loopholes", []),
            best_practices=final_state.get("best_practices", []),
            # Validator features (AI Review)
            validator_score=final_state.get("validator_score"),
            validator_improvements=final_state.get("validator_improvements", []),
            validator_explanation=final_state.get("validator_explanation", "")
        )
        return blueprint

    except Exception as e:
        logger.exception("Error running generation pipeline")
        raise HTTPException(status_code=500, detail=str(e))
def generate_deployment_manifest(blueprint) -> str:
    # 1. Group ACLs by (table, field)
    table_acls = {}
    field_acls = {}
    
    def clean_role(role_name):
        return role_name.split(".")[-1]
        
    for acl in getattr(blueprint, 'acls', []):
        tbl = acl.table
        fld = acl.field
        op = acl.operation.lower()
        cleaned_roles = [clean_role(r) for r in acl.roles]
        
        if fld == "*":
            if tbl not in table_acls:
                table_acls[tbl] = {"read": [], "write": [], "create": [], "delete": []}
            if op in table_acls[tbl]:
                table_acls[tbl][op].extend(cleaned_roles)
        else:
            key = (tbl, fld)
            if key not in field_acls:
                field_acls[key] = {"read": [], "write": [], "hidden": []}
            if op == "read":
                field_acls[key]["read"].extend(cleaned_roles)
            elif op == "write":
                field_acls[key]["write"].extend(cleaned_roles)

    # For field-level hidden roles: any role that belongs to the app but is NOT in read/write
    all_app_roles = [clean_role(r.name) for r in blueprint.roles]
    for key, rights in field_acls.items():
        read_write_roles = set(rights["read"] + rights["write"])
        hidden_roles = [r for r in all_app_roles if r not in read_write_roles]
        rights["hidden"] = hidden_roles

    html = []
    # Style wrapper
    html.append('<div style="font-family: -apple-system, BlinkMacSystemFont, \'Segoe UI\', Roboto, Helvetica, Arial, sans-serif; color: #1e293b; background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05), 0 2px 4px -1px rgba(0,0,0,0.03); max-width: 900px; margin: 20px auto; overflow: hidden;">')
    
    # Header Banner
    html.append('  <div style="background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%); padding: 24px; color: #ffffff;">')
    html.append(f'    <h2 style="margin: 0; font-size: 22px; font-weight: 700; letter-spacing: -0.025em;">🎉 Deployment Success!</h2>')
    html.append(f'    <p style="margin: 6px 0 0 0; opacity: 0.9; font-size: 14px;">Successfully deployed <strong>{blueprint.app_name}</strong> (Scope: <code>{blueprint.scope_prefix}</code>) to ServiceNow.</p>')
    html.append('  </div>')
    
    # Content body
    html.append('  <div style="padding: 24px; display: flex; flex-direction: column; gap: 24px;">')
    
    # 1. Elevate Role Alert
    html.append('    <div style="background-color: #fef3c7; border-left: 4px solid #f59e0b; padding: 16px; border-radius: 6px; display: flex; gap: 12px; align-items: flex-start;">')
    html.append('      <span style="font-size: 20px;">🔑</span>')
    html.append('      <div>')
    html.append('        <strong style="color: #92400e; font-size: 14px; display: block; margin-bottom: 4px;">PDI Security Elevation Required</strong>')
    html.append('        <span style="color: #b45309; font-size: 13px; line-height: 1.5;">To create and test these Access Control (ACL) rules in your PDI, you must elevate your session: Click your profile icon in the top-right corner of ServiceNow &rarr; select <strong>Elevate Roles</strong> &rarr; check <strong>security_admin</strong> &rarr; click <strong>Update</strong>.</span>')
    html.append('      </div>')
    html.append('    </div>')
    
    # 2. Roles Created
    html.append('    <div>')
    html.append('      <h3 style="margin: 0 0 12px 0; font-size: 16px; font-weight: 600; color: #0f172a; border-bottom: 1px solid #e2e8f0; padding-bottom: 8px; display: flex; align-items: center; gap: 8px;"><span>👥</span> Security Roles</h3>')
    html.append('      <div style="overflow-x: auto;">')
    html.append('        <table style="width: 100%; border-collapse: collapse; text-align: left; font-size: 13px;">')
    html.append('          <thead>')
    html.append('            <tr style="border-bottom: 2px solid #e2e8f0; color: #475569;">')
    html.append('              <th style="padding: 8px 12px; font-weight: 600;">Role Name</th>')
    html.append('              <th style="padding: 8px 12px; font-weight: 600;">Operational Rationale</th>')
    html.append('              <th style="padding: 8px 12px; font-weight: 600;">Granted Privileges</th>')
    html.append('            </tr>')
    html.append('          </thead>')
    html.append('          <tbody>')
    for r in blueprint.roles:
        rationale_val = getattr(r, 'rationale', None) or "Standard operations."
        perms_list = getattr(r, 'permissions', [])
        perms_str = ", ".join([f"<code>{p}</code>" for p in perms_list]) if perms_list else "<code>Access All</code>"
        html.append(f'            <tr style="border-bottom: 1px solid #f1f5f9;">')
        html.append(f'              <td style="padding: 8px 12px; font-weight: 600; color: #4f46e5;"><code>{r.name}</code></td>')
        html.append(f'              <td style="padding: 8px 12px; color: #334155;">{r.description}. <em style="color: #64748b; display: block; font-size: 12px;">({rationale_val})</em></td>')
        html.append(f'              <td style="padding: 8px 12px; color: #0284c7;">{perms_str}</td>')
        html.append(f'            </tr>')
    html.append('          </tbody>')
    html.append('        </table>')
    html.append('      </div>')
    html.append('    </div>')

    # 3. Access Control Lists (ACL Matrix) - Tables
    html.append('    <div>')
    html.append('      <h3 style="margin: 0 0 12px 0; font-size: 16px; font-weight: 600; color: #0f172a; border-bottom: 1px solid #e2e8f0; padding-bottom: 8px; display: flex; align-items: center; gap: 8px;"><span>🛡️</span> Table-Level ACL Rules</h3>')
    html.append('      <div style="overflow-x: auto;">')
    html.append('        <table style="width: 100%; border-collapse: collapse; text-align: left; font-size: 13px;">')
    html.append('          <thead>')
    html.append('            <tr style="border-bottom: 2px solid #e2e8f0; background-color: #f1f5f9; color: #475569;">')
    html.append('              <th style="padding: 10px 12px; font-weight: 600; width: 40%;">Table Asset</th>')
    html.append('              <th style="padding: 10px 12px; font-weight: 600; text-align: center;">Read</th>')
    html.append('              <th style="padding: 10px 12px; font-weight: 600; text-align: center;">Write</th>')
    html.append('              <th style="padding: 10px 12px; font-weight: 600; text-align: center;">Create</th>')
    html.append('              <th style="padding: 10px 12px; font-weight: 600; text-align: center;">Delete</th>')
    html.append('            </tr>')
    html.append('          </thead>')
    html.append('          <tbody>')
    for tbl, ops in table_acls.items():
        tbl_label = tbl
        for t in blueprint.tables:
            if t.name == tbl:
                tbl_label = t.label
                break
        html.append(f'            <tr style="border-bottom: 1px solid #e2e8f0;">')
        html.append(f'              <td style="padding: 10px 12px; font-weight: 500;"><strong>{tbl_label}</strong><br><code style="font-size: 11px; color: #64748b;">{tbl}</code></td>')
        
        for op in ["read", "write", "create", "delete"]:
            roles_str = ""
            if ops[op]:
                badges = []
                for r in ops[op]:
                    color_style = "background-color: #e0f2fe; color: #0369a1;" if op == "read" else \
                                  "background-color: #d1fae5; color: #047857;" if op == "write" else \
                                  "background-color: #fef3c7; color: #b45309;" if op == "create" else \
                                  "background-color: #fee2e2; color: #b91c1c;"
                    badges.append(f'<span style="display: inline-block; padding: 2px 5px; border-radius: 4px; font-size: 11px; font-weight: 500; {color_style} margin: 2px;">{r}</span>')
                roles_str = "".join(badges)
            else:
                roles_str = '<span style="color: #cbd5e1; font-size: 11px;">&mdash;</span>'
            html.append(f'              <td style="padding: 10px 12px; text-align: center;">{roles_str}</td>')
        html.append(f'            </tr>')
    html.append('          </tbody>')
    html.append('        </table>')
    html.append('      </div>')
    html.append('    </div>')

    # 4. Access Control Lists (ACL Matrix) - Fields
    if field_acls:
        html.append('    <div>')
        html.append('      <h3 style="margin: 0 0 12px 0; font-size: 16px; font-weight: 600; color: #0f172a; border-bottom: 1px solid #e2e8f0; padding-bottom: 8px; display: flex; align-items: center; gap: 8px;"><span>🔒</span> Field-Level ACL Rules</h3>')
        html.append('      <div style="overflow-x: auto;">')
        html.append('        <table style="width: 100%; border-collapse: collapse; text-align: left; font-size: 13px;">')
        html.append('          <thead>')
        html.append('            <tr style="border-bottom: 2px solid #e2e8f0; background-color: #f1f5f9; color: #475569;">')
        html.append('              <th style="padding: 10px 12px; font-weight: 600; width: 40%;">Field Asset</th>')
        html.append('              <th style="padding: 10px 12px; font-weight: 600; text-align: center;">Read</th>')
        html.append('              <th style="padding: 10px 12px; font-weight: 600; text-align: center;">Write</th>')
        html.append('              <th style="padding: 10px 12px; font-weight: 600; text-align: center; color: #ef4444;">Hidden / Denied</th>')
        html.append('            </tr>')
        html.append('          </thead>')
        html.append('          <tbody>')
        for (tbl, fld), ops in field_acls.items():
            tbl_label = tbl
            for t in blueprint.tables:
                if t.name == tbl:
                    tbl_label = t.label
                    break
            html.append(f'            <tr style="border-bottom: 1px solid #e2e8f0;">')
            html.append(f'              <td style="padding: 10px 12px; font-weight: 500;"><code>{fld}</code><br><span style="font-size: 11px; color: #64748b;">on {tbl_label}</span></td>')
            
            for op in ["read", "write", "hidden"]:
                roles_str = ""
                if ops[op]:
                    badges = []
                    for r in ops[op]:
                        color_style = "background-color: #e0f2fe; color: #0369a1;" if op == "read" else \
                                      "background-color: #d1fae5; color: #047857;" if op == "write" else \
                                      "background-color: #fee2e2; color: #b91c1c;"
                        badges.append(f'<span style="display: inline-block; padding: 2px 5px; border-radius: 4px; font-size: 11px; font-weight: 500; {color_style} margin: 2px;">{r}</span>')
                    roles_str = "".join(badges)
                else:
                    roles_str = '<span style="color: #cbd5e1; font-size: 11px;">&mdash;</span>'
                html.append(f'              <td style="padding: 10px 12px; text-align: center;">{roles_str}</td>')
            html.append(f'            </tr>')
        html.append('          </tbody>')
        html.append('        </table>')
        html.append('      </div>')
        html.append('    </div>')

    # 5. Database Schema & Fields
    html.append('    <div>')
    html.append('      <h3 style="margin: 0 0 12px 0; font-size: 16px; font-weight: 600; color: #0f172a; border-bottom: 1px solid #e2e8f0; padding-bottom: 8px; display: flex; align-items: center; gap: 8px;"><span>🗄️</span> Database Schema</h3>')
    html.append('      <div style="display: flex; flex-direction: column; gap: 16px;">')
    for t in blueprint.tables:
        extends_str = f' <span style="font-weight: normal; color: #64748b;">(extends <code>{t.extends_table}</code>)</span>' if t.extends_table else ''
        html.append(f'        <div style="border: 1px solid #e2e8f0; border-radius: 8px; overflow: hidden; background-color: #ffffff;">')
        html.append(f'          <div style="background-color: #f8fafc; padding: 10px 14px; border-bottom: 1px solid #e2e8f0; font-weight: 600; color: #0f172a;">{t.label} (<code>{t.name}</code>){extends_str}</div>')
        html.append(f'          <div style="padding: 12px;">')
        html.append(f'            <table style="width: 100%; border-collapse: collapse; text-align: left; font-size: 12px;">')
        html.append(f'              <thead>')
        html.append(f'                <tr style="border-bottom: 1px solid #e2e8f0; color: #64748b;">')
        html.append(f'                  <th style="padding: 6px 8px; font-weight: 500;">Field</th>')
        html.append(f'                  <th style="padding: 6px 8px; font-weight: 500;">Type</th>')
        html.append(f'                  <th style="padding: 6px 8px; font-weight: 500;">Properties</th>')
        html.append(f'                  <th style="padding: 6px 8px; font-weight: 500;">Functional Description</th>')
        html.append(f'                </tr>')
        html.append(f'              </thead>')
        html.append(f'              <tbody>')
        for f in t.fields:
            props = []
            if f.mandatory:
                props.append('<span style="color: #ef4444; font-weight: 600;">Mandatory</span>')
            if getattr(f, 'reference_table', None):
                props.append(f'Ref: <code>{f.reference_table}</code>')
            if getattr(f, 'choices', None):
                props.append(f'Choices: {", ".join(f.choices)}')
            props_str = " | ".join(props) if props else '<span style="color: #cbd5e1;">&mdash;</span>'
            html.append(f'                <tr style="border-bottom: 1px solid #f1f5f9;">')
            html.append(f'                  <td style="padding: 6px 8px; font-weight: 600; color: #0f172a;">{f.label}<br><code style="font-size: 10px; color: #64748b;">{f.name}</code></td>')
            html.append(f'                  <td style="padding: 6px 8px; color: #475569;"><code>{f.type}</code></td>')
            html.append(f'                  <td style="padding: 6px 8px; color: #475569;">{props_str}</td>')
            html.append(f'                  <td style="padding: 6px 8px; color: #334155;">{f.reason}</td>')
            html.append(f'                </tr>')
        html.append(f'              </tbody>')
        html.append(f'            </table>')
        html.append(f'          </div>')
        html.append(f'        </div>')
    html.append('      </div>')
    html.append('    </div>')

    # 6. Service Catalog
    html.append('    <div>')
    html.append('      <h3 style="margin: 0 0 12px 0; font-size: 16px; font-weight: 600; color: #0f172a; border-bottom: 1px solid #e2e8f0; padding-bottom: 8px; display: flex; align-items: center; gap: 8px;"><span>🛍️</span> Service Catalog Items</h3>')
    html.append('      <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 16px;">')
    for item in blueprint.catalog_items:
        html.append(f'        <div style="border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px; background-color: #ffffff; display: flex; flex-direction: column; gap: 10px;">')
        html.append(f'          <div>')
        html.append(f'            <h4 style="margin: 0; font-size: 14px; font-weight: 600; color: #4f46e5;">{item.name}</h4>')
        html.append(f'            <p style="margin: 4px 0 0 0; font-size: 12px; color: #64748b;">{item.description}</p>')
        html.append(f'          </div>')
        html.append(f'          <div style="font-size: 12px;">')
        html.append(f'            <strong style="color: #475569; display: block; margin-bottom: 4px;">Form Questions:</strong>')
        html.append(f'            <ul style="margin: 0; padding-left: 18px; color: #334155; line-height: 1.6;">')
        for v in item.variables:
            mand_tag = ' <span style="color: #ef4444;">*</span>' if v.mandatory else ''
            ref_str = f' (ref <code>{v.reference_table}</code>)' if getattr(v, 'reference_table', None) else ''
            html.append(f'              <li><code>{v.name}</code> ({v.type}){mand_tag}{ref_str}</li>')
        html.append(f'            </ul>')
        html.append(f'          </div>')
        html.append(f'        </div>')
    html.append('      </div>')
    html.append('    </div>')

    # 7. Workflow and Automation
    html.append('    <div>')
    html.append('      <h3 style="margin: 0 0 12px 0; font-size: 16px; font-weight: 600; color: #0f172a; border-bottom: 1px solid #e2e8f0; padding-bottom: 8px; display: flex; align-items: center; gap: 8px;"><span>⚙️</span> Automation &amp; Business Logic</h3>')
    html.append('      <div style="display: flex; flex-direction: column; gap: 12px; font-size: 13px;">')
    
    if blueprint.business_rules:
        html.append('        <div>')
        html.append('          <strong style="color: #0f172a; display: block; margin-bottom: 6px;">Business Rules:</strong>')
        for br in blueprint.business_rules:
            html.append(f'          <div style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 10px; margin-bottom: 8px;">')
            html.append(f'            <span style="font-weight: 600; color: #4f46e5;">{br.name}</span> on <code>{br.table}</code> (runs <code>{br.when}</code>)<br>')
            html.append(f'            <code style="font-size: 11px; color: #047857; display: block; margin-top: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">{br.script}</code>')
            html.append(f'          </div>')
        html.append('        </div>')
        
    if blueprint.client_scripts:
        html.append('        <div>')
        html.append('          <strong style="color: #0f172a; display: block; margin-bottom: 6px;">Client Scripts:</strong>')
        for cs in blueprint.client_scripts:
            html.append(f'          <div style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 10px; margin-bottom: 8px;">')
            html.append(f'            <span style="font-weight: 600; color: #0891b2;">{cs.name}</span> on <code>{cs.table}</code> (Type: <code>{cs.type}</code>)<br>')
            html.append(f'            <code style="font-size: 11px; color: #047857; display: block; margin-top: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">{cs.script}</code>')
            html.append(f'          </div>')
        html.append('        </div>')

    if blueprint.scheduled_jobs:
        html.append('        <div>')
        html.append('          <strong style="color: #0f172a; display: block; margin-bottom: 6px;">Scheduled Sweep Jobs:</strong>')
        for j in blueprint.scheduled_jobs:
            time_str = f" at <code>{j.run_time}</code>" if getattr(j, 'run_time', None) else ""
            html.append(f'          <div style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 10px; margin-bottom: 8px;">')
            html.append(f'            <span style="font-weight: 600; color: #d97706;">{j.name}</span> (Frequency: <code>{j.run_type}</code>{time_str})')
            html.append(f'          </div>')
        html.append('        </div>')

    html.append('      </div>')
    html.append('    </div>')

    # 8. Flows Designer
    html.append('    <div>')
    html.append('      <h3 style="margin: 0 0 12px 0; font-size: 16px; font-weight: 600; color: #0f172a; border-bottom: 1px solid #e2e8f0; padding-bottom: 8px; display: flex; align-items: center; gap: 8px;"><span>🌀</span> Flow Designer Visual Guides</h3>')
    html.append('      <div style="display: flex; flex-direction: column; gap: 20px;">')
    for fl in blueprint.flows:
        trigger_tbl = f" on table <code>{fl.trigger.table}</code>" if getattr(fl.trigger, 'table', None) else ""
        html.append(f'        <div style="border: 1px solid #e2e8f0; border-radius: 8px; background-color: #ffffff; padding: 20px;">')
        html.append(f'          <h4 style="margin: 0 0 16px 0; font-size: 15px; font-weight: 600; color: #7c3aed; border-bottom: 1px dashed #e2e8f0; padding-bottom: 8px;">{fl.name}</h4>')
        html.append(f'          <div style="max-width: 600px; margin: 0 auto; display: flex; flex-direction: column; align-items: center;">')
        
        # 1. Trigger Node
        html.append(f'            <div style="background-color: #fff7ed; border: 1px solid #ffedd5; border-left: 5px solid #f97316; border-radius: 8px; padding: 12px 16px; width: 100%; box-shadow: 0 2px 4px rgba(0,0,0,0.02);">')
        html.append(f'              <span style="font-weight: 700; color: #c2410c; font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; display: block; margin-bottom: 4px;">⚡ Trigger Node</span>')
        html.append(f'              <span style="font-size: 13px; color: #431407;"><strong>{fl.trigger.type}</strong>{trigger_tbl}</span>')
        html.append(f'            </div>')
        
        # Connect to actions
        if fl.actions:
            html.append('            <div style="width: 2px; height: 24px; border-left: 2px dashed #cbd5e1; margin: 0 auto;"></div>')
            
        for idx, act in enumerate(fl.actions):
            # Action Node
            html.append(f'            <div style="background-color: #f5f3ff; border: 1px solid #ddd6fe; border-left: 5px solid #7c3aed; border-radius: 8px; padding: 12px 16px; width: 100%; box-shadow: 0 2px 4px rgba(0,0,0,0.02); display: flex; align-items: flex-start; gap: 12px;">')
            html.append(f'              <span style="background-color: #7c3aed; color: #ffffff; width: 22px; height: 22px; border-radius: 50%; display: flex; justify-content: center; align-items: center; font-size: 11px; font-weight: 600; flex-shrink: 0; margin-top: 2px;">{idx+1}</span>')
            html.append(f'              <div>')
            html.append(f'                <span style="font-weight: 700; color: #5b21b6; font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; display: block; margin-bottom: 2px;">Action Step</span>')
            html.append(f'                <span style="font-size: 13px; color: #1e1b4b;"><strong>{act.name}</strong>: {act.config}</span>')
            html.append(f'              </div>')
            html.append(f'            </div>')
            
            # If not last action, draw connector
            if idx < len(fl.actions) - 1:
                html.append('            <div style="width: 2px; height: 24px; border-left: 2px dashed #cbd5e1; margin: 0 auto;"></div>')
                
        html.append(f'          </div>')
        html.append(f'        </div>')
    html.append('      </div>')
    html.append('    </div>')
    
    html.append('  </div>')
    html.append('</div>')
    
    return "".join(html)

@app.post("/api/deploy")
def deploy_to_servicenow(request: DeployRequest):
    """Deploys the generated blueprint schema to the ServiceNow Personal Developer Instance (PDI)."""
    # Check config
    errors = Config.validate()
    if any("SN_" in err for err in errors):
        raise HTTPException(
            status_code=400, 
            detail=f"ServiceNow credentials are not configured. Errors: {errors}"
        )
        
    try:
        blueprint = request.blueprint
        client = ServiceNowClient()
        logs = []
        
        # Pre-flight authorization check
        logs.append("Running pre-flight authorization check...")
        auth_status = client.check_authorization()
        if not auth_status.get("success"):
            raise HTTPException(
                status_code=502,
                detail=f"ServiceNow connection failed: {auth_status.get('error')}"
            )
        if not auth_status.get("authorized"):
            raise HTTPException(
                status_code=403,
                detail=f"ServiceNow user '{client.username}' is not authorized. Must have admin privileges."
            )
        if not auth_status.get("has_security_admin"):
            raise HTTPException(
                status_code=403,
                detail=f"ServiceNow user '{client.username}' does not have the required 'security_admin' role assigned to their account."
            )
        logs.append(f"Pre-flight check passed. User is admin and possesses 'security_admin' role.")
        
        # Step 1: Create Scoped App
        logs.append(f"Starting deployment for: {blueprint.app_name} (Scope: {blueprint.scope_prefix})")
        app_sys_id = client.create_scoped_app(
            name=blueprint.app_name,
            scope=blueprint.scope_prefix,
            description=blueprint.description
        )
        logs.append(f"Scoped application created/verified. SysID: {app_sys_id}")
        
        # Step 2: Create Roles
        for r in blueprint.roles:
            role_sys_id = client.create_role(
                role_name=r.name,
                app_sys_id=app_sys_id,
                description=r.description
            )
            logs.append(f"Role '{r.name}' created/verified. SysID: {role_sys_id}")
            
        # Step 3: Create Tables & Fields
        for t in blueprint.tables:
            table_sys_id = client.create_table(
                table_name=t.name,
                label=t.label,
                app_sys_id=app_sys_id,
                extends_table=t.extends_table
            )
            logs.append(f"Table '{t.label}' ({t.name}) created/verified. SysID: {table_sys_id}")
            
            # Create fields for table
            for f in t.fields:
                field_sys_id = client.create_field(
                    table_name=t.name,
                    field_name=f.name,
                    label=f.label,
                    field_type=f.type,
                    app_sys_id=app_sys_id,
                    max_length=f.max_length or 40,
                    mandatory=f.mandatory,
                    reference_table=f.reference_table
                )
                logs.append(f"  Field '{f.label}' ({f.name}) created. SysID: {field_sys_id}")
                
                # Add choices if applicable
                if f.type.lower() == "choice" and f.choices:
                    for idx, choice in enumerate(f.choices):
                        choice_sys_id = client.add_choice(
                            table_name=t.name,
                            field_name=f.name,
                            choice_value=choice,
                            sequence=idx,
                            app_sys_id=app_sys_id
                        )
                        logs.append(f"    Choice '{choice}' added. SysID: {choice_sys_id}")

        # Step 4: Create Modules
        # Get or create the Application Menu first to avoid orphaned modules
        app_menu_sys_id = client.get_or_create_app_menu(app_sys_id=app_sys_id, app_name=blueprint.app_name)
        logs.append(f"Application Menu '{blueprint.app_name}' created/verified. SysID: {app_menu_sys_id}")

        for m in blueprint.modules:
            mod_sys_id = client.create_module(
                title=m.title,
                table_name=m.table,
                app_sys_id=app_sys_id,
                app_menu_sys_id=app_menu_sys_id,
                filter_cond=m.filter,
                roles=m.roles
            )
            logs.append(f"Module '{m.title}' created/verified. SysID: {mod_sys_id}")

        # Step 5: Create Groups, Test Users & Memberships
        for g in blueprint.groups:
            group_sys_id = client.create_group(
                group_name=g.name,
                roles=g.roles,
                app_sys_id=app_sys_id
            )
            logs.append(f"User Group '{g.name}' created. SysID: {group_sys_id}")
            
            for member in g.members:
                user_sys_id = client.create_test_user(
                    user_name=member,
                    password="Dinesh@2006!",
                    app_sys_id=app_sys_id
                )
                if user_sys_id:
                    logs.append(f"  Test User '{member}' created. SysID: {user_sys_id}")
                    memb_sys_id = client.add_user_to_group(
                        user_sys_id=user_sys_id,
                        group_sys_id=group_sys_id,
                        app_sys_id=app_sys_id
                    )
                    logs.append(f"    Added '{member}' to group. SysID: {memb_sys_id}")

        # Step 6: Create ACL Security Rules
        for a in blueprint.acls:
            acl_sys_id = client.create_acl(
                table_name=a.table,
                field_name=a.field,
                operation=a.operation,
                roles=a.roles,
                app_sys_id=app_sys_id
            )
            logs.append(f"ACL Rule created/verified: {a.table}.{a.field} ({a.operation}). SysID: {acl_sys_id}")

        # Step 7: Create Catalog Items, Variables & Scripts
        for item in blueprint.catalog_items:
            cat_item_sys_id = client.create_catalog_item(
                name=item.name,
                description=item.description,
                app_sys_id=app_sys_id
            )
            logs.append(f"Catalog Item '{item.name}' created. SysID: {cat_item_sys_id}")
            
            for v in item.variables:
                var_sys_id = client.create_catalog_variable(
                    cat_item_sys_id=cat_item_sys_id,
                    name=v.name,
                    label=v.label,
                    type_str=v.type,
                    order=v.order,
                    mandatory=v.mandatory,
                    app_sys_id=app_sys_id,
                    reference_table=v.reference_table,
                    choices=v.choices
                )
                logs.append(f"  Variable '{v.label}' ({v.name}) created. SysID: {var_sys_id}")
                
            for s in item.scripts:
                scr_sys_id = client.create_catalog_client_script(
                    cat_item_sys_id=cat_item_sys_id,
                    name=s.name,
                    script_type=s.type,
                    variable_name=s.variable,
                    script_code=s.script,
                    app_sys_id=app_sys_id
                )
                logs.append(f"  Catalog Client Script '{s.name}' created. SysID: {scr_sys_id}")

        # Step 8: Create Client Scripts & Business Rules
        for cs in blueprint.client_scripts:
            cs_sys_id = client.create_client_script(
                name=cs.name,
                table_name=cs.table,
                script_type=cs.type,
                field_name=cs.field,
                script_code=cs.script,
                app_sys_id=app_sys_id
            )
            logs.append(f"Form Client Script '{cs.name}' created. SysID: {cs_sys_id}")
            
        for br in blueprint.business_rules:
            br_sys_id = client.create_business_rule(
                name=br.name,
                table_name=br.table,
                when=br.when,
                insert=br.insert,
                update=br.update,
                script_code=br.script,
                app_sys_id=app_sys_id
            )
            logs.append(f"Business Rule '{br.name}' created. SysID: {br_sys_id}")

        # Step 9: Create Events, Notifications & Jobs
        for n in blueprint.notifications:
            # Register the event
            evt_sys_id = client.create_event(
                event_name=n.event_name,
                table_name="sys_user", # Defaults to sys_user, resolved dynamically by recipient
                app_sys_id=app_sys_id
            )
            logs.append(f"Fired Event '{n.event_name}' registered. SysID: {evt_sys_id}")
            
            notif_sys_id = client.create_notification(
                name=n.name,
                event_name=n.event_name,
                subject=n.subject,
                body=n.body,
                recipient_groups=n.recipient_groups,
                recipient_fields=n.recipient_fields,
                app_sys_id=app_sys_id
            )
            logs.append(f"Email Notification '{n.name}' created. SysID: {notif_sys_id}")
            
        for j in blueprint.scheduled_jobs:
            job_sys_id = client.create_scheduled_job(
                name=j.name,
                run_type=j.run_type,
                script_code=j.script,
                app_sys_id=app_sys_id,
                run_time=getattr(j, "run_time", None)
            )
            logs.append(f"Scheduled Script Execution '{j.name}' created. SysID: {job_sys_id}")

        # Step 10: Create UI Policies & Actions
        for p in blueprint.ui_policies:
            policy_sys_id = client.create_ui_policy(
                table_name=p.table,
                short_description=p.short_description,
                conditions=p.conditions,
                app_sys_id=app_sys_id
            )
            logs.append(f"UI Policy '{p.short_description}' created. SysID: {policy_sys_id}")
            
            for act in p.actions:
                act_sys_id = client.create_ui_policy_action(
                    policy_sys_id=policy_sys_id,
                    field_name=act.field,
                    visible=act.visible,
                    mandatory=act.mandatory,
                    disabled=act.disabled,
                    app_sys_id=app_sys_id
                )
                logs.append(f"  UI Policy Action for '{act.field}' created. SysID: {act_sys_id}")

        # Step 11: Create Form Layout Sections & Elements
        for s in blueprint.form_sections:
            section_sys_id = client.create_ui_section(
                table_name=s.table,
                title=s.title,
                app_sys_id=app_sys_id
            )
            logs.append(f"Form Section '{s.title}' created/verified on {s.table}. SysID: {section_sys_id}")
            
            for idx, f_name in enumerate(s.fields):
                elem_sys_id = client.create_ui_element(
                    section_sys_id=section_sys_id,
                    field_name=f_name,
                    position=idx,
                    app_sys_id=app_sys_id
                )
                logs.append(f"  Form Element '{f_name}' placed at index {idx}. SysID: {elem_sys_id}")

        # Post-Deploy: Grant scoped roles to administrator to load the navigator items
        client.grant_admin_roles(app_sys_id=app_sys_id)
        logs.append("Application scoped roles granted to administrator.")

        # Step 12: Create Flow Designer Flows
        for fl in blueprint.flows:
            flow_sys_id = client.create_flow(
                name=fl.name,
                app_sys_id=app_sys_id
            )
            fl.sys_id = flow_sys_id
            logs.append(f"Flow Designer Flow '{fl.name}' registered/verified. SysID: {flow_sys_id}")

        manifest_md = generate_deployment_manifest(blueprint)
        success_msg = f"Successfully deployed {blueprint.app_name} to ServiceNow.\n\n" + manifest_md

        return {
            "status": "success",
            "message": success_msg,
            "blueprint": blueprint,
            "logs": logs
        }

    except HTTPException as he:
        raise he
    except Exception as e:
        logger.exception("Error executing deployment to PDI")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/verify")
def verify_deployment(request: DeployRequest):
    blueprint = request.blueprint
    client = ServiceNowClient()
    audit_results = {}
    
    # 1. Verify roles
    role_audit = []
    for r in blueprint.roles:
        res = client._get("sys_user_role", f"name={r.name}", "sys_id")
        role_audit.append({"name": r.name, "verified": len(res) > 0})
    audit_results["roles"] = role_audit

    # 2. Verify tables
    table_audit = []
    for t in blueprint.tables:
        res = client._get("sys_db_object", f"name={t.name}", "sys_id")
        table_audit.append({"name": t.name, "verified": len(res) > 0})
    audit_results["tables"] = table_audit

    # 3. Verify groups
    group_audit = []
    for g in blueprint.groups:
        res = client._get("sys_user_group", f"name={g.name}", "sys_id")
        group_audit.append({"name": g.name, "verified": len(res) > 0})
    audit_results["groups"] = group_audit

    # 4. Verify catalog items
    cat_audit = []
    for item in blueprint.catalog_items:
        res = client._get("sc_cat_item", f"name={item.name}", "sys_id")
        cat_audit.append({"name": item.name, "verified": len(res) > 0})
    audit_results["catalog_items"] = cat_audit

    # 5. Verify scripts & rules
    script_audit = []
    for cs in blueprint.client_scripts:
        res = client._get("sys_script_client", f"name={cs.name}", "sys_id")
        script_audit.append({"name": cs.name, "type": "Client Script", "verified": len(res) > 0})
    for br in blueprint.business_rules:
        res = client._get("sys_script", f"name={br.name}", "sys_id")
        script_audit.append({"name": br.name, "type": "Business Rule", "verified": len(res) > 0})
    audit_results["automation"] = script_audit

    # 6. Verify UI Policies
    policy_audit = []
    for p in blueprint.ui_policies:
        res = client._get("sys_ui_policy", f"table={p.table}^short_description={p.short_description}", "sys_id")
        policy_audit.append({"name": p.short_description, "verified": len(res) > 0})
    audit_results["ui_policies"] = policy_audit

    # 7. Verify Flows
    flow_audit = []
    for fl in blueprint.flows:
        res = client._get("sys_hub_flow", f"name={fl.name}", "sys_id")
        flow_audit.append({"name": fl.name, "verified": len(res) > 0})
    audit_results["flows"] = flow_audit

    return {
        "status": "success",
        "app_name": blueprint.app_name,
        "audit": audit_results
    }

@app.get("/", response_class=HTMLResponse)
def read_index():
    """Serves the premium visual dashboard UI."""
    try:
        with open("index.html", "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        return f"<h3>Error loading index.html: {str(e)}</h3>"

@app.post("/api/fix", response_model=AppBlueprint)
def fix_app_blueprint(request: FixRequest):
    """Applies the recommended improvements to the blueprint automatically using an LLM editor and re-evaluates it."""
    try:
        blueprint = request.blueprint
        logger.info(f"Received fix request for app: {blueprint.app_name}")
        
        if not blueprint.validator_improvements:
            logger.info("No improvements to apply. Returning current blueprint.")
            return blueprint
            
        # 1. Backup original scripts, codes and summaries to prevent losing them and keep payload under TPM 6000 limit
        original_brs = {br.name: br.script for br in blueprint.business_rules if br.script}
        original_cs = {cs.name: cs.script for cs in blueprint.client_scripts if cs.script}
        original_jobs = {j.name: j.script for j in blueprint.scheduled_jobs if j.script}
        original_notifs = {n.name: n.body for n in blueprint.notifications if n.body}
        original_summary = blueprint.summary
        
        original_cat_scripts = {}
        for item in blueprint.catalog_items:
            for s in item.scripts:
                if s.script:
                    original_cat_scripts[f"{item.name}::{s.name}"] = s.script

        # 2. Create a condensed copy of the blueprint for the LLM
        blueprint_to_fix = blueprint.copy()
        
        # Replace script and summary contents with short placeholders to shrink token footprint
        blueprint_to_fix.summary = "<summary_placeholder>"
        for br in blueprint_to_fix.business_rules:
            br.script = "<script_placeholder>"
        for cs in blueprint_to_fix.client_scripts:
            cs.script = "<script_placeholder>"
        for j in blueprint_to_fix.scheduled_jobs:
            j.script = "<script_placeholder>"
        for n in blueprint_to_fix.notifications:
            n.body = "<body_placeholder>"
        for item in blueprint_to_fix.catalog_items:
            for s in item.scripts:
                s.script = "<script_placeholder>"

        improvements_str = "\n".join([f"- {imp}" for imp in blueprint.validator_improvements])
        
        prompt = (
            "You are a Principal ServiceNow Solution Architect and JSON Editor.\n"
            "Your task is to take the current application blueprint JSON and apply the recommended improvements to correct its structure.\n\n"
            f"Recommended Improvements to apply:\n{improvements_str}\n\n"
            f"Current Blueprint JSON (with script placeholders to save tokens):\n{blueprint_to_fix.json()}\n\n"
            "Instructions:\n"
            "1. Apply each improvement to the blueprint JSON.\n"
            "2. For example:\n"
            "   - If an improvement says 'Use Task instead of custom table for <table_name>', find the table in 'tables', set 'extends_table' to 'task', and remove any fields from its 'fields' list that are inherited from task (e.g. number, state, priority, short_description, description, assignment_group, assigned_to, company, work_notes, comments).\n"
            "   - If an improvement says '<field_name> in <table_name> should reference sys_user', set that field's type to 'reference' and 'reference_table' to 'sys_user'.\n"
            "   - If an improvement says '<field_name> in <table_name> should reference cmn_department', set that field's type to 'reference' and 'reference_table' to 'cmn_department'.\n"
            "   - If an improvement says 'Remove duplicate inherited field <field_name> from <table_name>', delete that field from the table's fields.\n"
            "3. **Do NOT delete `<script_placeholder>`, `<body_placeholder>` or `<summary_placeholder>`**. Leave them as-is. If you are creating a NEW scheduled job or notification as requested by the improvements, write complete and valid JavaScript or HTML code for it.\n"
            "4. Return ONLY a valid JSON object matching the AppBlueprint schema. Do not change the application name, description, scope prefix, or other unrelated fields. Retain all elements."
        )
        
        # Invoke LLM to edit the JSON blueprint
        fixed_json = invoke_llm_json(prompt, key_index=1, max_tokens=3000, preferred_model="llama-3.3-70b-versatile")
        
        # Parse the JSON back into our model
        fixed_blueprint = AppBlueprint(**fixed_json)
        
        # 3. Restore script bodies and summaries for existing elements
        fixed_blueprint.summary = original_summary
        for br in fixed_blueprint.business_rules:
            if br.script == "<script_placeholder>":
                br.script = original_brs.get(br.name, "/* script restored */")
        for cs in fixed_blueprint.client_scripts:
            if cs.script == "<script_placeholder>":
                cs.script = original_cs.get(cs.name, "/* script restored */")
        for j in fixed_blueprint.scheduled_jobs:
            if j.script == "<script_placeholder>":
                j.script = original_jobs.get(j.name, "/* script restored */")
        for n in fixed_blueprint.notifications:
            if n.body == "<body_placeholder>":
                n.body = original_notifs.get(n.name, "/* notification body restored */")
        for item in fixed_blueprint.catalog_items:
            for s in item.scripts:
                if s.script == "<script_placeholder>":
                    key = f"{item.name}::{s.name}"
                    s.script = original_cat_scripts.get(key, "/* script restored */")

        # Re-run the validator agent to calculate the new score and updated improvements list
        validator_state = {
            "app_name": fixed_blueprint.app_name,
            "scope_prefix": fixed_blueprint.scope_prefix,
            "roles": [r.dict() for r in fixed_blueprint.roles],
            "tables": [t.dict() for t in fixed_blueprint.tables],
            "groups": [g.dict() for g in fixed_blueprint.groups],
            "acls": [a.dict() for a in fixed_blueprint.acls],
            "catalog_items": [item.dict() for item in fixed_blueprint.catalog_items],
            "business_rules": [br.dict() for br in fixed_blueprint.business_rules],
            "client_scripts": [cs.dict() for cs in fixed_blueprint.client_scripts],
            "notifications": [n.dict() for n in fixed_blueprint.notifications],
            "scheduled_jobs": [j.dict() for j in fixed_blueprint.scheduled_jobs],
            "flows": [f.dict() for f in fixed_blueprint.flows]
        }
        
        validation_results = run_validator_agent(validator_state)
        
        fixed_blueprint.validator_score = validation_results.get("validator_score", 95)
        fixed_blueprint.validator_improvements = validation_results.get("validator_improvements", [])
        fixed_blueprint.validator_explanation = validation_results.get("validator_explanation", "Fixed and re-validated.")
        
        # Also write a nice message indicating that fixes were applied.
        fixed_blueprint.summary += f"\n\n---\n### 🔧 Automatically Applied Fixes\n" + "\n".join([f"- {imp} (Fixed)" for imp in blueprint.validator_improvements])
        
        return fixed_blueprint
        
    except Exception as e:
        logger.exception("Error during automatic blueprint fixing")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run("main:app", host=Config.HOST, port=Config.PORT, reload=False)
