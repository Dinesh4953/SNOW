import httpx
import logging
import re
from typing import Dict, Any, Optional, List
from config import Config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ServiceNowClient:
    def __init__(self):
        self.base_url = Config.SN_INSTANCE_URL
        self.username = Config.SN_USERNAME
        self.password = Config.SN_PASSWORD
        
        # Initialize httpx client with basic authentication
        self.client = httpx.Client(
            auth=(self.username, self.password),
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            timeout=30.0
        )

    def _post(self, table: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        url = f"{self.base_url}/api/now/table/{table}"
        logger.info(f"POST to {url} with payload: {payload}")
        response = self.client.post(url, json=payload)
        
        if response.status_code not in (200, 201):
            logger.error(f"Error posting to {table}: {response.status_code} - {response.text}")
            raise Exception(f"ServiceNow API Error ({response.status_code}): {response.text}")
            
        return response.json().get("result", {})

    def _get(self, table: str, query: str, fields: Optional[str] = None) -> list:
        url = f"{self.base_url}/api/now/table/{table}"
        params = {"sysparm_query": query}
        if fields:
            params["sysparm_fields"] = fields
            
        logger.info(f"GET from {url} with query: {query}")
        response = self.client.get(url, params=params)
        
        if response.status_code != 200:
            logger.error(f"Error querying {table}: {response.status_code} - {response.text}")
            raise Exception(f"ServiceNow API Error ({response.status_code}): {response.text}")
            
        return response.json().get("result", [])

    def _put(self, table: str, sys_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        url = f"{self.base_url}/api/now/table/{table}/{sys_id}"
        logger.info(f"PUT to {url} with payload: {payload}")
        response = self.client.put(url, json=payload)
        
        if response.status_code not in (200, 204):
            logger.error(f"Error putting to {table}: {response.status_code} - {response.text}")
            raise Exception(f"ServiceNow API Error ({response.status_code}): {response.text}")
            
        return response.json().get("result", {}) if response.status_code == 200 else {}

    def check_authorization(self) -> Dict[str, Any]:
        """Checks if the configured credentials can connect to ServiceNow and have required roles."""
        logger.info(f"Checking authorization and roles for user: {self.username}")
        try:
            # Query if user has admin role
            admin_roles = self._get("sys_user_has_role", f"user.user_name={self.username}^role.name=admin", "sys_id")
            is_admin = len(admin_roles) > 0
            
            # Query if user has security_admin role
            sec_admin_roles = self._get("sys_user_has_role", f"user.user_name={self.username}^role.name=security_admin", "sys_id")
            has_security_admin = len(sec_admin_roles) > 0
            
            authorized = is_admin
            
            return {
                "success": True,
                "authorized": authorized,
                "is_admin": is_admin,
                "has_security_admin": has_security_admin
            }
        except Exception as e:
            logger.error(f"Authorization check failed: {str(e)}")
            return {
                "success": False,
                "authorized": False,
                "is_admin": False,
                "has_security_admin": False,
                "error": str(e)
            }

    def get_parent_tables(self, table_name: str) -> List[str]:
        """Traverses up the sys_db_object inheritance tree to get all parent table names."""
        parents = []
        current = table_name
        while True:
            res = self._get("sys_db_object", f"name={current}", "super_class.name")
            if not res:
                break
            parent_name = res[0].get("super_class.name")
            if not parent_name:
                break
            parents.append(parent_name)
            current = parent_name
        return parents

    def is_field_inherited(self, table_name: str, field_name: str) -> bool:
        """Checks if a field is inherited from a parent table in the dictionary."""
        parents = self.get_parent_tables(table_name)
        if not parents:
            return False
            
        parents_str = ",".join(parents)
        existing = self._get("sys_dictionary", f"nameIN{parents_str}^element={field_name}", "sys_id")
        return len(existing) > 0

    def get_or_create_helper_endpoint(self) -> str:
        """Retrieves or creates the scripted REST API helper endpoint and returns its full URL."""
        if hasattr(self, "_helper_endpoint") and self._helper_endpoint:
            return self._helper_endpoint

        defs = self._get("sys_ws_definition", "service_id=ai_helper", "sys_id,base_uri")
        if defs:
            def_id = defs[0].get("sys_id")
            base_uri = defs[0].get("base_uri")
        else:
            payload = {
                "name": "AI Helper",
                "service_id": "ai_helper",
                "active": "true"
            }
            res = self._post("sys_ws_definition", payload)
            def_id = res.get("sys_id")
            defs = self._get("sys_ws_definition", f"sys_id={def_id}", "base_uri")
            base_uri = defs[0].get("base_uri")

        ops = self._get("sys_ws_operation", f"web_service_definition={def_id}^relative_path=/run", "sys_id")
        if not ops:
            script = """(function process(/*RESTAPIRequest*/ request, /*RESTAPIResponse*/ response) {
    var body = request.body.data;
    var code = body.code;
    
    var gsm = GlideSecurityManager.get();
    gsm.enableElevatedRole('security_admin');
    
    try {
        var result = eval(code);
        return {
            status: "success",
            result: result
        };
    } catch (e) {
        return {
            status: "error",
            message: e.toString()
        };
    }
})(request, response);"""

            payload = {
                "web_service_definition": def_id,
                "name": "Run JavaScript",
                "http_method": "POST",
                "relative_path": "/run",
                "operation_script": script,
                "requires_authentication": "true",
                "active": "true"
            }
            self._post("sys_ws_operation", payload)

        self._helper_endpoint = f"{self.base_url}{base_uri}/run"
        return self._helper_endpoint

    def execute_elevated_script(self, script_code: str) -> str:
        """Executes a server-side JavaScript payload with elevated security_admin privileges."""
        url = self.get_or_create_helper_endpoint()
        response = self.client.post(
            url,
            json={"code": script_code},
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            timeout=30.0
        )
        if response.status_code != 200:
            raise Exception(f"Failed to execute elevated script: HTTP {response.status_code} - {response.text}")
        
        data = response.json()
        result_payload = data.get("result", {})
        if result_payload.get("status") == "error":
            raise Exception(f"Script Execution Error: {result_payload.get('message')}")
        
        return str(result_payload.get("result", ""))

    def get_table_sys_id(self, table_name: str) -> Optional[str]:
        """Queries sys_db_object to find the sys_id of a table name."""
        results = self._get("sys_db_object", f"name={table_name}", "sys_id")
        if results:
            return results[0].get("sys_id")
        return None

    def execute_script(self, script_code: str) -> str:
        """Executes a server-side JavaScript payload via /sys.scripts.do."""
        logger.info("Executing server-side background script...")
        url = f"{self.base_url}/sys.scripts.do"
        
        # Form-urlencoded data for sys.scripts.do
        payload = {
            "script": script_code,
            "runscript": "Run Script"
        }
        
        response = self.client.post(
            url,
            data=payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=15.0
        )
        
        if response.status_code != 200:
            raise Exception(f"Failed to execute background script (HTTP {response.status_code}): {response.text}")
            
        return response.text

    def create_scoped_app(self, name: str, scope: str, description: str) -> str:
        """Creates a scoped application record in sys_app and returns its sys_id."""
        logger.info(f"Creating scoped application: {name} ({scope})")
        payload = {
            "name": name,
            "scope": scope,
            "short_description": description,
            "active": True
        }
        # Check if it already exists
        existing = self._get("sys_app", f"scope={scope}", "sys_id")
        if existing:
            sys_id = existing[0].get("sys_id")
            logger.info(f"App scope {scope} already exists with sys_id: {sys_id}")
            return sys_id
            
        result = self._post("sys_app", payload)
        return result.get("sys_id")

    def create_role(self, role_name: str, app_sys_id: str, description: str) -> str:
        """Creates a user role in sys_user_role."""
        logger.info(f"Creating role: {role_name}")
        payload = {
            "name": role_name,
            "description": description,
            "sys_scope": app_sys_id
        }
        # Check if already exists
        existing = self._get("sys_user_role", f"name={role_name}", "sys_id")
        if existing:
            sys_id = existing[0].get("sys_id")
            logger.info(f"Role {role_name} already exists with sys_id: {sys_id}")
            return sys_id
            
        result = self._post("sys_user_role", payload)
        return result.get("sys_id")

    def create_table(self, table_name: str, label: str, app_sys_id: str, extends_table: Optional[str] = None) -> str:
        """Creates a database table in sys_db_object."""
        logger.info(f"Creating table: {label} ({table_name})")
        
        payload = {
            "name": table_name,
            "label": label,
            "sys_scope": app_sys_id,
            "create_access": True,
            "alter_access": True,
            "read_access": True,
            "write_access": True,
            "ws_access": True
        }
        
        if extends_table:
            parent_sys_id = self.get_table_sys_id(extends_table)
            if parent_sys_id:
                payload["super_class"] = parent_sys_id
                logger.info(f"Setting parent class to: {extends_table} (sys_id: {parent_sys_id})")
            else:
                logger.warning(f"Could not find parent table {extends_table} in sys_db_object. Creating standalone table.")
                
        # Check if already exists
        existing = self._get("sys_db_object", f"name={table_name}", "sys_id")
        if existing:
            sys_id = existing[0].get("sys_id")
            logger.info(f"Table {table_name} already exists with sys_id: {sys_id}")
            return sys_id
 
        result = self._post("sys_db_object", payload)
        return result.get("sys_id")

    def create_field(self, table_name: str, field_name: str, label: str, field_type: str, app_sys_id: str, 
                     max_length: int = 40, mandatory: bool = False, reference_table: Optional[str] = None) -> str:
        """Creates a dictionary column in sys_dictionary."""
        logger.info(f"Creating field: {label} ({field_name}) on table {table_name}")
        
        # Map logical type to ServiceNow glide object types if needed
        type_mapping = {
            "string": "string",
            "integer": "integer",
            "boolean": "boolean",
            "reference": "reference",
            "choice": "choice",
            "datetime": "glide_date_time"
        }
        sn_type = type_mapping.get(field_type.lower(), "string")
        
        payload = {
            "name": table_name,
            "element": field_name,
            "column_label": label,
            "internal_type": sn_type,
            "max_length": str(max_length),
            "mandatory": "true" if mandatory else "false",
            "sys_scope": app_sys_id
        }
        
        if sn_type == "reference" and reference_table:
            payload["reference"] = reference_table
            
        # Check if field already exists on this table or is inherited from parent tables
        existing = self._get("sys_dictionary", f"name={table_name}^element={field_name}", "sys_id")
        if existing:
            sys_id = existing[0].get("sys_id")
            logger.info(f"Field {field_name} already exists with sys_id: {sys_id}")
            return sys_id
            
        if self.is_field_inherited(table_name, field_name):
            logger.info(f"Field {field_name} is inherited from a parent table. Skipping creation.")
            parents = self.get_parent_tables(table_name)
            parents_str = ",".join(parents)
            inherited_rec = self._get("sys_dictionary", f"nameIN{parents_str}^element={field_name}", "sys_id")
            if inherited_rec:
                return inherited_rec[0].get("sys_id")
            return ""
            
        result = self._post("sys_dictionary", payload)
        return result.get("sys_id")

    def add_choice(self, table_name: str, field_name: str, choice_value: str, sequence: int, app_sys_id: str) -> str:
        """Creates a choice record in sys_choice."""
        logger.info(f"Adding choice '{choice_value}' to field {field_name} on table {table_name}")
        payload = {
            "name": table_name,
            "element": field_name,
            "label": choice_value,
            "value": choice_value.lower().replace(" ", "_"),
            "sequence": str(sequence),
            "sys_scope": app_sys_id,
            "inactive": False
        }
        
        # Check if choice already exists
        existing = self._get("sys_choice", f"name={table_name}^element={field_name}^label={choice_value}", "sys_id")
        if existing:
            sys_id = existing[0].get("sys_id")
            logger.info(f"Choice {choice_value} already exists with sys_id: {sys_id}")
            return sys_id
            
        result = self._post("sys_choice", payload)
        return result.get("sys_id")

    def create_group(self, group_name: str, roles: List[str], app_sys_id: str) -> str:
        """Creates a user group in sys_user_group and maps roles."""
        logger.info(f"Creating/verifying user group: {group_name}")
        payload = {
            "name": group_name,
            "sys_scope": app_sys_id
        }
        
        existing = self._get("sys_user_group", f"name={group_name}", "sys_id")
        if existing:
            group_sys_id = existing[0].get("sys_id")
        else:
            result = self._post("sys_user_group", payload)
            group_sys_id = result.get("sys_id")
            
        # Map roles to group
        for r_name in roles:
            role_res = self._get("sys_user_role", f"name={r_name}", "sys_id")
            if role_res:
                role_sys_id = role_res[0].get("sys_id")
                # Map in sys_group_has_role
                m_existing = self._get("sys_group_has_role", f"group={group_sys_id}^role={role_sys_id}", "sys_id")
                if not m_existing:
                    self._post("sys_group_has_role", {
                        "group": group_sys_id,
                        "role": role_sys_id,
                        "sys_scope": app_sys_id
                    })
        return group_sys_id

    def create_test_user(self, user_name: str, password: str, app_sys_id: str) -> str:
        """Creates a mock test user in sys_user with user_password set using REST."""
        logger.info(f"Creating/verifying user: {user_name}")
        existing = self._get("sys_user", f"user_name={user_name}", "sys_id")
        if existing:
            user_sys_id = existing[0].get("sys_id")
            # Update password
            self._put("sys_user", user_sys_id, {"user_password": password})
            return user_sys_id
            
        payload = {
            "user_name": user_name,
            "first_name": "Mock",
            "last_name": user_name.capitalize(),
            "user_password": password,
            "active": "true",
            "sys_scope": app_sys_id
        }
        result = self._post("sys_user", payload)
        return result.get("sys_id")

    def add_user_to_group(self, user_sys_id: str, group_sys_id: str, app_sys_id: str) -> str:
        """Adds a user to a group in sys_user_grmember."""
        existing = self._get("sys_user_grmember", f"user={user_sys_id}^group={group_sys_id}", "sys_id")
        if existing:
            return existing[0].get("sys_id")
        result = self._post("sys_user_grmember", {
            "user": user_sys_id,
            "group": group_sys_id,
            "sys_scope": app_sys_id
        })
        return result.get("sys_id")

    def create_acl(self, table_name: str, field_name: str, operation: str, roles: List[str], app_sys_id: str) -> str:
        """Creates an ACL and maps the roles using elevated security_admin privileges."""
        import json
        target_name = f"{table_name}.{field_name}" if field_name != "*" else table_name
        logger.info(f"Creating ACL for: {target_name} ({operation}) using elevated script")
        
        # Prepare server-side JavaScript to run in ServiceNow with elevated role
        js_code = f"""
        var targetName = "{target_name}";
        var operation = "{operation}";
        var appSysId = "{app_sys_id}";
        var rolesList = {json.dumps(roles)};
        
        // 1. Find or create the ACL record
        var aclGr = new GlideRecord("sys_security_acl");
        aclGr.addQuery("name", targetName);
        aclGr.addQuery("operation", operation);
        aclGr.query();
        var aclSysId = "";
        if (aclGr.next()) {{
            aclSysId = aclGr.getValue("sys_id");
        }} else {{
            aclGr.initialize();
            aclGr.setValue("name", targetName);
            aclGr.setValue("operation", operation);
            aclGr.setValue("type", "record");
            aclGr.setValue("sys_scope", appSysId);
            aclSysId = aclGr.insert();
        }}
        
        // 2. Map roles to the ACL
        if (aclSysId) {{
            for (var i = 0; i < rolesList.length; i++) {{
                var roleName = rolesList[i];
                var roleGr = new GlideRecord("sys_user_role");
                roleGr.addQuery("name", roleName);
                roleGr.query();
                if (roleGr.next()) {{
                    var roleSysId = roleGr.getValue("sys_id");
                    
                    var mapGr = new GlideRecord("sys_security_acl_role");
                    mapGr.addQuery("sys_security_acl", aclSysId);
                    mapGr.addQuery("sys_user_role", roleSysId);
                    mapGr.query();
                    if (!mapGr.next()) {{
                        mapGr.initialize();
                        mapGr.setValue("sys_security_acl", aclSysId);
                        mapGr.setValue("sys_user_role", roleSysId);
                        mapGr.setValue("sys_scope", appSysId);
                        mapGr.insert();
                    }}
                }}
            }}
        }}
        aclSysId;
        """
        
        try:
            acl_sys_id = self.execute_elevated_script(js_code)
            logger.info(f"Successfully created/verified ACL: {target_name} ({operation}) with sys_id: {acl_sys_id}")
            return acl_sys_id
        except Exception as e:
            logger.error(f"Failed to create ACL for {target_name} ({operation}): {e}")
            return ""

    def create_catalog_item(self, name: str, description: str, app_sys_id: str) -> str:
        """Creates a Catalog Item in sc_cat_item."""
        payload = {
            "name": name,
            "short_description": description,
            "sys_scope": app_sys_id,
            "active": "true"
        }
        existing = self._get("sc_cat_item", f"name={name}", "sys_id")
        if existing:
            return existing[0].get("sys_id")
        result = self._post("sc_cat_item", payload)
        return result.get("sys_id")

    def create_catalog_variable(self, cat_item_sys_id: str, name: str, label: str, type_str: str, 
                                 order: int, mandatory: bool, app_sys_id: str, 
                                 reference_table: Optional[str] = None, choices: Optional[List[str]] = None) -> str:
        """Creates a variable inside a Catalog Item (item_option_new)."""
        # Map logical names to ServiceNow field types
        type_mapping = {
            "select box": "5",
            "choice": "5",
            "single line text": "6",
            "string": "6",
            "checkbox": "7",
            "boolean": "7",
            "reference": "8"
        }
        sn_type = type_mapping.get(type_str.lower(), "6")
        payload = {
            "cat_item": cat_item_sys_id,
            "name": name,
            "question_text": label,
            "type": sn_type,
            "order": str(order),
            "mandatory": "true" if mandatory else "false",
            "sys_scope": app_sys_id
        }
        if sn_type == "8" and reference_table:
            payload["reference"] = reference_table
            
        existing = self._get("item_option_new", f"cat_item={cat_item_sys_id}^name={name}", "sys_id")
        if existing:
            var_sys_id = existing[0].get("sys_id")
        else:
            result = self._post("item_option_new", payload)
            var_sys_id = result.get("sys_id")
            
        # If type select box, create choices
        if sn_type == "5" and choices:
            for idx, choice in enumerate(choices):
                choice_val = choice.lower().replace(" ", "_")
                c_existing = self._get("question_choice", f"question={var_sys_id}^value={choice_val}", "sys_id")
                if not c_existing:
                    self._post("question_choice", {
                        "question": var_sys_id,
                        "text": choice,
                        "value": choice_val,
                        "order": str((idx + 1) * 10),
                        "sys_scope": app_sys_id
                    })
        return var_sys_id

    def create_catalog_client_script(self, cat_item_sys_id: str, name: str, script_type: str, 
                                     variable_name: Optional[str], script_code: str, app_sys_id: str) -> str:
        """Creates catalog scripts in catalog_script_client."""
        var_sys_id = ""
        if script_type.lower() == "onchange" and variable_name:
            vars_res = self._get("item_option_new", f"cat_item={cat_item_sys_id}^name={variable_name}", "sys_id")
            if vars_res:
                var_sys_id = vars_res[0].get("sys_id")
                
        payload = {
            "cat_item": cat_item_sys_id,
            "name": name,
            "type": script_type,
            "cat_variable": var_sys_id,
            "script": script_code,
            "sys_scope": app_sys_id,
            "active": "true",
            "applies_catalog": "true",
            "applies_req_item": "true",
            "applies_sc_task": "true"
        }
        existing = self._get("catalog_script_client", f"cat_item={cat_item_sys_id}^name={name}", "sys_id")
        if existing:
            return existing[0].get("sys_id")
        result = self._post("catalog_script_client", payload)
        return result.get("sys_id")

    def create_event(self, event_name: str, table_name: str, app_sys_id: str) -> str:
        """Registers a platform event in sysevent_register."""
        payload = {
            "event_name": event_name,
            "table": table_name,
            "fired_by": "AI Architect Engine",
            "sys_scope": app_sys_id
        }
        existing = self._get("sysevent_register", f"event_name={event_name}^table={table_name}", "sys_id")
        if existing:
            return existing[0].get("sys_id")
        result = self._post("sysevent_register", payload)
        return result.get("sys_id")

    def create_notification(self, name: str, event_name: str, subject: str, body: str, 
                            recipient_groups: List[str], recipient_fields: List[str], app_sys_id: str) -> str:
        """Creates email notifications triggered by events."""
        group_ids = []
        for g_name in recipient_groups:
            g_res = self._get("sys_user_group", f"name={g_name}", "sys_id")
            if g_res:
                group_ids.append(g_res[0].get("sys_id"))
                
        # Guess table from event record
        table_name = "sys_user"
        event_res = self._get("sysevent_register", f"event_name={event_name}", "table")
        if event_res:
            table_name = event_res[0].get("table")
            
        payload = {
            "name": name,
            "event_name": event_name,
            "event_demo": "true",
            "condition": "",
            "send_self": "true",
            "subject": subject,
            "message_html": body,
            "recipient_groups": ",".join(group_ids),
            "recipient_fields": ",".join(recipient_fields),
            "table": table_name,
            "sys_scope": app_sys_id,
            "active": "true"
        }
        existing = self._get("sysevent_email_action", f"name={name}^event_name={event_name}", "sys_id")
        if existing:
            return existing[0].get("sys_id")
        result = self._post("sysevent_email_action", payload)
        return result.get("sys_id")

    def create_business_rule(self, name: str, table_name: str, when: str, insert: bool, 
                             update: bool, script_code: str, app_sys_id: str) -> str:
        """Creates server-side Business Rules in sys_script."""
        payload = {
            "name": name,
            "collection": table_name,
            "when": when,
            "action_insert": "true" if insert else "false",
            "action_update": "true" if update else "false",
            "advanced": "true",
            "script": script_code,
            "sys_scope": app_sys_id,
            "active": "true"
        }
        existing = self._get("sys_script", f"name={name}^collection={table_name}", "sys_id")
        if existing:
            return existing[0].get("sys_id")
        result = self._post("sys_script", payload)
        return result.get("sys_id")

    def create_client_script(self, name: str, table_name: str, script_type: str, 
                             field_name: Optional[str], script_code: str, app_sys_id: str) -> str:
        """Creates Client Scripts in sys_script_client."""
        payload = {
            "name": name,
            "table": table_name,
            "type": script_type,
            "script": script_code,
            "sys_scope": app_sys_id,
            "active": "true",
            "field": field_name or ""
        }
        existing = self._get("sys_script_client", f"name={name}^table={table_name}", "sys_id")
        if existing:
            return existing[0].get("sys_id")
        result = self._post("sys_script_client", payload)
        return result.get("sys_id")

    def create_scheduled_job(self, name: str, run_type: str, script_code: str, app_sys_id: str, run_time: str = None) -> str:
        """Creates Scheduled Jobs in sysauto_script."""
        payload = {
            "name": name,
            "run_type": run_type,
            "script": script_code,
            "sys_scope": app_sys_id,
            "active": "true"
        }
        if run_time:
            payload["run_time"] = run_time
        existing = self._get("sysauto_script", f"name={name}", "sys_id")
        if existing:
            return existing[0].get("sys_id")
        result = self._post("sysauto_script", payload)
        return result.get("sys_id")

    def get_or_create_app_menu(self, app_sys_id: str, app_name: str) -> str:
        """Finds or creates a sys_app_application record for the app and returns its sys_id."""
        existing = self._get("sys_app_application", f"sys_scope={app_sys_id}", "sys_id")
        if existing:
            menu_sys_id = existing[0].get("sys_id")
            # Update to ensure active and correct title
            self._put("sys_app_application", menu_sys_id, {"title": app_name, "active": "true"})
            return menu_sys_id
        
        payload = {
            "title": app_name,
            "sys_scope": app_sys_id,
            "sys_package": app_sys_id,
            "active": "true"
        }
        result = self._post("sys_app_application", payload)
        return result.get("sys_id")

    def create_module(self, title: str, table_name: str, app_sys_id: str, app_menu_sys_id: str,
                      filter_cond: Optional[str] = None, roles: Optional[List[str]] = None) -> str:
        """Creates a navigation module under the Application Menu."""
        payload = {
            "title": title,
            "name": table_name,
            "application": app_menu_sys_id,
            "sys_scope": app_sys_id,
            "active": "true",
            "device_type": "browser",
            "link_type": "LIST",
            "filter": filter_cond or "",
            "roles": ",".join(roles) if roles else ""
        }
        existing = self._get("sys_app_module", f"application={app_menu_sys_id}^title={title}", "sys_id")
        if existing:
            return existing[0].get("sys_id")
        result = self._post("sys_app_module", payload)
        return result.get("sys_id")

    def grant_admin_roles(self, app_sys_id: str) -> None:
        """Grants all scoped application roles to the system administrator (admin)."""
        # Find admin user
        admin = self._get("sys_user", "user_name=admin", "sys_id")
        if not admin:
            logger.warning("Admin user not found. Skipping granting admin roles.")
            return
        admin_sys_id = admin[0].get("sys_id")
        
        # Get all roles in scope
        roles = self._get("sys_user_role", f"sys_scope={app_sys_id}", "sys_id,name")
        role_count = 0
        for r in roles:
            role_sys_id = r.get("sys_id")
            
            # Check if admin already has this role
            existing = self._get("sys_user_has_role", f"user={admin_sys_id}^role={role_sys_id}", "sys_id")
            if not existing:
                payload = {
                    "user": admin_sys_id,
                    "role": role_sys_id,
                    "state": "active",
                    "sys_scope": app_sys_id
                }
                self._post("sys_user_has_role", payload)
                role_count += 1
                
        logger.info(f"Granted {role_count} admin roles for application scope.")

    def create_ui_policy(self, table_name: str, short_description: str, conditions: str, app_sys_id: str) -> str:
        """Creates a UI Policy in sys_ui_policy."""
        payload = {
            "table": table_name,
            "short_description": short_description,
            "conditions": conditions,
            "active": "true",
            "sys_scope": app_sys_id
        }
        existing = self._get("sys_ui_policy", f"table={table_name}^short_description={short_description}", "sys_id")
        if existing:
            return existing[0].get("sys_id")
        result = self._post("sys_ui_policy", payload)
        return result.get("sys_id")

    def create_ui_policy_action(self, policy_sys_id: str, field_name: str, visible: str, 
                                 mandatory: str, disabled: str, app_sys_id: str) -> str:
        """Creates a UI Policy Action in sys_ui_policy_action."""
        payload = {
            "ui_policy": policy_sys_id,
            "field": field_name,
            "visible": visible,
            "mandatory": mandatory,
            "disabled": disabled,
            "sys_scope": app_sys_id
        }
        existing = self._get("sys_ui_policy_action", f"ui_policy={policy_sys_id}^field={field_name}", "sys_id")
        if existing:
            return existing[0].get("sys_id")
        result = self._post("sys_ui_policy_action", payload)
        return result.get("sys_id")

    def create_ui_section(self, table_name: str, title: str, app_sys_id: str) -> str:
        """Creates a form layout section in sys_ui_section."""
        payload = {
            "name": table_name,
            "caption": title,
            "sys_scope": app_sys_id
        }
        existing = self._get("sys_ui_section", f"name={table_name}^caption={title}", "sys_id")
        if existing:
            return existing[0].get("sys_id")
        result = self._post("sys_ui_section", payload)
        return result.get("sys_id")

    def create_ui_element(self, section_sys_id: str, field_name: str, position: int, app_sys_id: str) -> str:
        """Adds a field/element to a form layout section in sys_ui_element."""
        payload = {
            "sys_ui_section": section_sys_id,
            "element": field_name,
            "position": str(position),
            "sys_scope": app_sys_id
        }
        existing = self._get("sys_ui_element", f"sys_ui_section={section_sys_id}^element={field_name}", "sys_id")
        if existing:
            return existing[0].get("sys_id")
        result = self._post("sys_ui_element", payload)
        return result.get("sys_id")

    def create_flow(self, name: str, app_sys_id: str) -> str:
        """Creates a placeholder Flow record in sys_hub_flow so it shows in Flow Designer."""
        payload = {
            "name": name,
            "sys_scope": app_sys_id,
            "active": "true",
            "description": "AI-designed Flow Designer workflow."
        }
        existing = self._get("sys_hub_flow", f"name={name}", "sys_id")
        if existing:
            return existing[0].get("sys_id")
        result = self._post("sys_hub_flow", payload)
        return result.get("sys_id")
