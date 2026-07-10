from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class FieldSchema(BaseModel):
    name: str = Field(..., description="Internal field name (e.g., status)")
    label: str = Field(..., description="Display label (e.g., Status)")
    type: str = Field(..., description="ServiceNow data type: string, integer, boolean, reference, choice, datetime")
    max_length: Optional[int] = Field(40, description="Max length for strings")
    mandatory: bool = Field(False, description="Whether the field is mandatory")
    reference_table: Optional[str] = Field(None, description="Target table for references (e.g., sys_user)")
    choices: Optional[List[str]] = Field(None, description="Choices list for choice fields")
    reason: Optional[str] = Field(None, description="Rationale for choosing this field and its type")
    confidence: Optional[float] = Field(0.95, description="Confidence of this choice (0.0 - 1.0)")
    alternatives_considered: Optional[List[str]] = Field(default_factory=list, description="Alternative field types or tables considered")
    why_decision: Optional[str] = Field(None, description="Detailed explanation of why this choice is correct")

class TableSchema(BaseModel):
    name: str = Field(..., description="Internal table name (e.g., x_snc_ai_dev_request)")
    label: str = Field(..., description="Display label (e.g., Maintenance Request)")
    extends_table: Optional[str] = Field(None, description="Parent table to inherit (e.g., task, cmdb_ci)")
    rationale: Optional[str] = Field(None, description="Rationale for choosing this inheritance model")
    confidence: Optional[float] = Field(0.95, description="Confidence of this choice (0.0 - 1.0)")
    alternatives_considered: Optional[List[str]] = Field(default_factory=list, description="Alternative tables or models considered")
    why_decision: Optional[str] = Field(None, description="Detailed explanation of why this choice is correct")
    fields: List[FieldSchema] = Field(default_factory=list, description="Fields inside this table")

class RoleSchema(BaseModel):
    name: str = Field(..., description="Role name (e.g., x_snc_ai_dev.user)")
    description: str = Field("", description="Description of role permissions")
    permissions: List[str] = Field(default_factory=list, description="Specific permissions granted, e.g. ['Read Compliance Check', 'Write Audit Resolution']")
    rationale: str = Field("", description="Justification/Reason why this role is needed")

class GroupSchema(BaseModel):
    name: str = Field(..., description="Group name (e.g., Facility Managers)")
    roles: List[str] = Field(default_factory=list, description="Roles to grant to this group")
    members: List[str] = Field(default_factory=list, description="Usernames of mock test users to add to this group")

class ACLSchema(BaseModel):
    table: str = Field(..., description="Target table name (e.g. x_snc_ai_dev_hotel)")
    field: str = Field("*", description="Target field name (* for all fields, or specific field name)")
    operation: str = Field("read", description="Operation: read, write, create, delete")
    roles: List[str] = Field(default_factory=list, description="Roles allowed for this operation")
    active: bool = Field(True, description="Whether this ACL is active")

class CatalogVariableSchema(BaseModel):
    name: str = Field(..., description="Variable name (e.g., quantity)")
    label: str = Field(..., description="Variable label (e.g., Quantity)")
    type: str = Field(..., description="Variable type: Select Box, Single Line Text, Reference, Checkbox")
    reference_table: Optional[str] = Field(None, description="For reference variables, the target table (e.g., sys_user)")
    choices: Optional[List[str]] = Field(None, description="For select box, the list of option values")
    mandatory: bool = Field(False, description="Is variable mandatory?")
    order: int = Field(100, description="Order on the catalog form")

class CatalogScriptSchema(BaseModel):
    name: str = Field(..., description="Script name")
    type: str = Field("onChange", description="Type: onLoad, onChange, onSubmit")
    variable: Optional[str] = Field(None, description="For onChange scripts, the variable name")
    script: str = Field(..., description="Client-side Catalog JS code")

class CatalogItemSchema(BaseModel):
    name: str = Field(..., description="Catalog item name")
    description: str = Field("", description="Description of the catalog item")
    variables: List[CatalogVariableSchema] = Field(default_factory=list)
    scripts: List[CatalogScriptSchema] = Field(default_factory=list)

class NotificationSchema(BaseModel):
    name: str = Field(..., description="Notification name")
    event_name: str = Field(..., description="Event name that triggers this notification (e.g., x_snc_ai_dev.dispatch)")
    subject: str = Field("", description="Email subject line")
    body: str = Field("", description="Email body content")
    recipient_groups: List[str] = Field(default_factory=list, description="Group names to receive the email")
    recipient_fields: List[str] = Field(default_factory=list, description="User reference fields on the record to receive the email (e.g. current.requester)")

class BusinessRuleSchema(BaseModel):
    name: str = Field(..., description="Business rule name")
    table: str = Field(..., description="Table name")
    when: str = Field("before", description="When to run: before, after, async")
    insert: bool = Field(True, description="Trigger on insert?")
    update: bool = Field(True, description="Trigger on update?")
    script: str = Field(..., description="Server-side JavaScript code")

class ClientScriptSchema(BaseModel):
    name: str = Field(..., description="Client script name")
    table: str = Field(..., description="Table name")
    type: str = Field("onLoad", description="Type: onLoad, onChange, onSubmit")
    field: Optional[str] = Field(None, description="Field name for onChange scripts")
    script: str = Field(..., description="Client-side JavaScript code")

class ScheduledJobSchema(BaseModel):
    name: str = Field(..., description="Scheduled job name")
    run_type: str = Field("daily", description="Run type: daily, weekly, monthly, periodically")
    script: str = Field(..., description="Server-side JS payload to execute")
    run_time: Optional[str] = Field("23:00:00", description="Execution time (HH:MM:SS format)")

class ModuleSchema(BaseModel):
    title: str = Field(..., description="Menu link text (e.g., All Requests)")
    table: str = Field(..., description="Target table name")
    view_name: Optional[str] = Field(None, description="View name")
    filter: Optional[str] = Field(None, description="Filter condition (e.g. active=true)")
    roles: List[str] = Field(default_factory=list, description="Roles allowed to see this link")

class UIPolicyActionSchema(BaseModel):
    field: str = Field(..., description="Field name")
    visible: str = Field("leave_alone", description="true, false, leave_alone")
    mandatory: str = Field("leave_alone", description="true, false, leave_alone")
    disabled: str = Field("leave_alone", description="true, false, leave_alone")

class UIPolicySchema(BaseModel):
    table: str = Field(..., description="Table name")
    short_description: str = Field(..., description="Description")
    conditions: str = Field(..., description="Query condition string (e.g. state=delivered)")
    actions: List[UIPolicyActionSchema] = Field(default_factory=list)

class FlowActionSchema(BaseModel):
    name: str = Field(..., description="Action name (e.g., Ask for Approval, Create Task, Update Record)")
    config: str = Field(..., description="Configuration description (e.g., Approver: Manager, Assign to: Dispatch)")

class FlowTriggerSchema(BaseModel):
    type: str = Field(..., description="Trigger type: Service Catalog, Created, Updated")
    table: Optional[str] = Field(None, description="Trigger table name if table-based trigger")

class FlowSchema(BaseModel):
    name: str = Field(..., description="Flow name")
    trigger: FlowTriggerSchema = Field(..., description="Flow trigger setup")
    actions: List[FlowActionSchema] = Field(default_factory=list, description="Ordered flow actions/steps")
    sys_id: Optional[str] = Field(None, description="ServiceNow sys_id of the flow")

class FormSectionSchema(BaseModel):
    table: str = Field(..., description="Table name")
    title: str = Field("General", description="Section title")
    fields: List[str] = Field(default_factory=list, description="Ordered list of field names")

class ArchitectureScoreSchema(BaseModel):
    security: int = Field(..., description="Security score (0-100)")
    scalability: int = Field(..., description="Scalability score (0-100)")
    performance: int = Field(..., description="Performance score (0-100)")
    maintainability: int = Field(..., description="Maintainability score (0-100)")
    explanation: str = Field(..., description="Reasoning behind the scores")

class CostEstimationSchema(BaseModel):
    tables_count: int = Field(..., description="Number of tables")
    fields_count: int = Field(..., description="Number of fields")
    flows_count: int = Field(..., description="Number of flows")
    complexity: str = Field(..., description="Complexity level (Low, Medium, High)")
    explanation: str = Field(..., description="Reasoning/breakdown of the estimation")

class RelationshipSchema(BaseModel):
    from_table: str = Field(..., description="Source table name")
    to_table: str = Field(..., description="Target table name")
    field: str = Field("", description="Field creating the relationship")
    type: str = Field("reference", description="Type of relationship (e.g. 1-to-many, reference)")
    description: str = Field("", description="Description of the relationship")

class LoopholeSchema(BaseModel):
    name: str = Field(..., description="Name of the loophole (e.g., Missing Escalation)")
    description: str = Field("", description="Description of the security or logical risk")
    remediation: str = Field("", description="How the application mitigates this risk")

class BestPracticeSchema(BaseModel):
    rule: str = Field(..., description="Best practice rule description")
    benefit: str = Field("", description="Why this rule is beneficial")

class AppBlueprint(BaseModel):
    app_name: str = Field(..., description="The user-facing name of the application")
    scope_prefix: str = Field(..., description="ServiceNow Scope Prefix (e.g., x_snc_ai_dev)")
    description: str = Field(..., description="A short description of what the application does")
    roles: List[RoleSchema] = Field(default_factory=list, description="Roles to create")
    tables: List[TableSchema] = Field(default_factory=list, description="Tables and their fields to create")
    groups: List[GroupSchema] = Field(default_factory=list, description="Groups and memberships to create")
    acls: List[ACLSchema] = Field(default_factory=list, description="Access control lists to create")
    catalog_items: List[CatalogItemSchema] = Field(default_factory=list, description="Catalog items to create")
    notifications: List[NotificationSchema] = Field(default_factory=list, description="Notifications to create")
    business_rules: List[BusinessRuleSchema] = Field(default_factory=list, description="Business rules to create")
    client_scripts: List[ClientScriptSchema] = Field(default_factory=list, description="Client scripts to create")
    scheduled_jobs: List[ScheduledJobSchema] = Field(default_factory=list, description="Scheduled jobs to create")
    modules: List[ModuleSchema] = Field(default_factory=list, description="Modules navigation to create")
    ui_policies: List[UIPolicySchema] = Field(default_factory=list, description="UI policies to create")
    form_sections: List[FormSectionSchema] = Field(default_factory=list, description="Form sections to create")
    flows: List[FlowSchema] = Field(default_factory=list, description="Flows to create")
    summary: str = Field(..., description="Markdown summary of the designed architecture")
    
    # Advanced design advisor features
    architecture_score: Optional[ArchitectureScoreSchema] = Field(None, description="AI-evaluated architecture scores")
    cost_estimation: Optional[CostEstimationSchema] = Field(None, description="AI-evaluated cost and complexity metrics")
    relationships: List[RelationshipSchema] = Field(default_factory=list, description="Relationships between tables")
    loopholes: List[LoopholeSchema] = Field(default_factory=list, description="Identified loopholes and remediation")
    best_practices: List[BestPracticeSchema] = Field(default_factory=list, description="Adhered-to ServiceNow best practices")
    
    # Validator features (AI Review)
    validator_score: Optional[int] = Field(None, description="AI-evaluated validation score (0-100)")
    validator_improvements: List[str] = Field(default_factory=list, description="Recommended architectural improvements")
    validator_explanation: Optional[str] = Field(None, description="Explanation of the validation results")

class GenerateRequest(BaseModel):
    problem_statement: str = Field(..., description="Natural language description of the business problem")
    existing_blueprint: Optional[AppBlueprint] = Field(None, description="Optional existing blueprint to modify")

class DeployRequest(BaseModel):
    blueprint: AppBlueprint = Field(..., description="The generated application design to deploy")

class FixRequest(BaseModel):
    blueprint: AppBlueprint = Field(..., description="The generated application design to fix automatically")
