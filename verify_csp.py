import os
import sys
from dotenv import load_dotenv
import httpx

# Add parent path to import correctly
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

load_dotenv(override=True)

url = os.getenv("SN_INSTANCE_URL")
username = os.getenv("SN_USERNAME")
password = os.getenv("SN_PASSWORD")

if not url or not username or not password:
    print("Missing ServiceNow config in .env!")
    sys.exit(1)

scope_prefix = "x_snc_csp"
print(f"=== Auditing Scoped Assets for: {scope_prefix} ===")

def check_table(table_name, query):
    endpoint = f"{url}/api/now/table/{table_name}?sysparm_query={query}&sysparm_fields=name,sys_name,sys_id,label,short_description"
    try:
        r = httpx.get(endpoint, auth=(username, password), timeout=15.0)
        if r.status_code == 200:
            return r.json().get("result", [])
        else:
            print(f"  Error checking {table_name}: {r.status_code}")
            return []
    except Exception as e:
        print(f"  Exception checking {table_name}: {str(e)}")
        return []

# 1. Check Tables
tables = check_table("sys_db_object", f"nameSTARTSWITH{scope_prefix}")
print(f"\n[TABLES DEFINED] ({len(tables)}):")
for t in tables:
    print(f"  - {t.get('label')} ({t.get('name')}) | sys_id: {t.get('sys_id')}")

# 2. Check Roles
roles = check_table("sys_user_role", f"nameSTARTSWITH{scope_prefix}")
print(f"\n[ROLES DEFINED] ({len(roles)}):")
for r in roles:
    print(f"  - {r.get('name')} | sys_id: {r.get('sys_id')}")

# 3. Check Catalog Items
cat_items = check_table("sc_cat_item", f"sys_scope.scope={scope_prefix}")
print(f"\n[CATALOG ITEMS DEFINED] ({len(cat_items)}):")
for c in cat_items:
    print(f"  - {c.get('name')} | sys_id: {c.get('sys_id')}")

# 4. Check UI Policies
ui_policies = check_table("sys_ui_policy", f"sys_scope.scope={scope_prefix}")
print(f"\n[UI POLICIES DEFINED] ({len(ui_policies)}):")
for p in ui_policies:
    print(f"  - {p.get('short_description')} | sys_id: {p.get('sys_id')}")

# 5. Check Client Scripts
client_scripts = check_table("sys_script_client", f"sys_scope.scope={scope_prefix}")
print(f"\n[CLIENT SCRIPTS DEFINED] ({len(client_scripts)}):")
for cs in client_scripts:
    print(f"  - {cs.get('name')} | sys_id: {cs.get('sys_id')}")

# 6. Check Business Rules
business_rules = check_table("sys_script", f"sys_scope.scope={scope_prefix}")
print(f"\n[BUSINESS RULES DEFINED] ({len(business_rules)}):")
for br in business_rules:
    print(f"  - {br.get('name')} | sys_id: {br.get('sys_id')}")

# 7. Check Flow Designer Flows
flows = check_table("sys_hub_flow", f"sys_scope.scope={scope_prefix}")
print(f"\n[FLOW DESIGNER FLOWS DEFINED] ({len(flows)}):")
for fl in flows:
    print(f"  - {fl.get('sys_name')} | sys_id: {fl.get('sys_id')}")
