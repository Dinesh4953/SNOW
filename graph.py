from typing import TypedDict, List, Dict, Any, Optional
from langgraph.graph import StateGraph, START, END

# Import agent functions
from agents.requirement_agent import run_requirement_agent
from agents.business_analyst_agent import run_business_analyst_agent
from agents.architecture_agent import run_architecture_agent
from agents.table_agent import run_table_agent
from agents.field_agent import run_field_agent
from agents.security_agent import run_security_agent
from agents.catalog_agent import run_catalog_agent
from agents.workflow_agent import run_workflow_agent
from agents.validator_agent import run_validator_agent
from agents.generator_agent import run_generator_agent

class AgentState(TypedDict):
    problem_statement: str
    existing_blueprint: Optional[Dict[str, Any]]
    requirements: Dict[str, Any]
    entities: List[Dict[str, Any]]
    app_name: str
    scope_prefix: str
    description: str
    roles: List[Dict[str, Any]]
    tables: List[Dict[str, Any]]
    groups: List[Dict[str, Any]]
    acls: List[Dict[str, Any]]
    catalog_items: List[Dict[str, Any]]
    notifications: List[Dict[str, Any]]
    business_rules: List[Dict[str, Any]]
    client_scripts: List[Dict[str, Any]]
    scheduled_jobs: List[Dict[str, Any]]
    modules: List[Dict[str, Any]]
    ui_policies: List[Dict[str, Any]]
    form_sections: List[Dict[str, Any]]
    flows: List[Dict[str, Any]]
    summary: str
    
    # Advanced design advisor features
    relationships: List[Dict[str, Any]]
    loopholes: List[Dict[str, Any]]
    best_practices: List[Dict[str, Any]]
    architecture_score: Optional[Dict[str, Any]]
    cost_estimation: Optional[Dict[str, Any]]
    
    # Validator features (AI Review)
    validator_score: Optional[int]
    validator_improvements: List[str]
    validator_explanation: Optional[str]

def create_architect_graph():
    """Builds and compiles the multi-agent design graph."""
    workflow = StateGraph(AgentState)
    
    # Add nodes for each agent
    workflow.add_node("requirements_analyst", run_requirement_agent)
    workflow.add_node("business_analyst", run_business_analyst_agent)
    workflow.add_node("architecture_agent", run_architecture_agent)
    workflow.add_node("table_generator", run_table_agent)
    workflow.add_node("field_generator", run_field_agent)
    workflow.add_node("security_designer", run_security_agent)
    workflow.add_node("catalog_designer", run_catalog_agent)
    workflow.add_node("workflow_designer", run_workflow_agent)
    workflow.add_node("validator_agent", run_validator_agent)
    workflow.add_node("summary_generator", run_generator_agent)
    
    # Establish edges (sequential flow)
    workflow.add_edge(START, "requirements_analyst")
    workflow.add_edge("requirements_analyst", "business_analyst")
    workflow.add_edge("business_analyst", "architecture_agent")
    workflow.add_edge("architecture_agent", "table_generator")
    workflow.add_edge("table_generator", "field_generator")
    workflow.add_edge("field_generator", "security_designer")
    workflow.add_edge("security_designer", "catalog_designer")
    workflow.add_edge("catalog_designer", "workflow_designer")
    workflow.add_edge("workflow_designer", "validator_agent")
    workflow.add_edge("validator_agent", "summary_generator")
    workflow.add_edge("summary_generator", END)
    
    return workflow.compile()
