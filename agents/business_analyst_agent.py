from typing import List, Dict, Any
from agents import invoke_llm_json

def run_business_analyst_agent(state: Dict[str, Any]) -> Dict[str, Any]:
    """Business Analyst Agent: Analyzes the problem statement and current requirements, 
    identifying and adding missing enterprise features (e.g., payment, GIS, logins) to enrich the requirements.
    """
    problem = state.get("problem_statement", "")
    requirements = state.get("requirements", {})
    actors = requirements.get("actors", [])
    frs = requirements.get("functional_requirements", [])
    constraints = requirements.get("constraints", [])
    
    print("[Business Analyst Agent] Finding missing requirements and enenriching requirements...")
    
    prompt = (
        "You are an expert ServiceNow Business Analyst.\n"
        "Your task is to review the current application requirements and find missing, production-grade enterprise requirements that are standard for this type of application, but were left out of the initial problem statement.\n\n"
        f"Problem Statement:\n{problem}\n\n"
        f"Current Actors: {actors}\n"
        f"Current Functional Requirements:\n" + "\n".join([f"- {f}" for f in frs]) + "\n\n"
        "Instructions:\n"
        "1. Identify critical features that are typically missing from basic requests but are mandatory for an enterprise-level, premium implementation. "
        "For example, if the application is for a Municipality (public service), you MUST suggest/include: Citizen Login, Payment Gateway integration, Document Upload, GIS Location mapping, Inspection Scheduling, Appeals, and Public Feedback.\n"
        "2. For other domains, suggest equivalent standard requirements (e.g., technician scheduling, satisfaction surveys, escalations, audit trails, multi-language support, compliance checking).\n"
        "3. Enrich the list of actors and functional requirements by merging the new ones. Do not lose the original requirements.\n\n"
        "You must return a JSON object with this exact schema:\n"
        "{\n"
        "  \"enriched_actors\": [\"actor name\"],\n"
        "  \"enriched_functional_requirements\": [\"description of requirement\"]\n"
        "}"
    )
    
    result = invoke_llm_json(prompt, key_index=2, max_tokens=1024, preferred_model="llama-3.1-8b-instant")
    
    new_actors = result.get("enriched_actors", [])
    new_frs = result.get("enriched_functional_requirements", [])
    
    # Merge, preserving unique entries
    merged_actors = list(set(actors + new_actors))
    merged_frs = list(set(frs + new_frs))
    
    return {
        "requirements": {
            "actors": merged_actors,
            "functional_requirements": merged_frs,
            "constraints": constraints
        }
    }
