import os
import sys
from dotenv import load_dotenv

# Ensure we can import from project root
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from graph import create_architect_graph

def main():
    load_dotenv(override=True)
    print("=== Testing LangGraph Orchestration Flow Locally ===")
    
    problem = (
        "We need a municipal service request application where citizens can submit building permit requests and noise complaints. "
        "Permit officers need to review, approve, and schedule inspections. "
        "We need automated assignment notifications and daily SLA check runs."
    )
    
    print(f"Problem statement: {problem}\n")
    print("Compiling graph...")
    graph = create_architect_graph()
    
    initial_state = {
        "problem_statement": problem,
        "existing_blueprint": None,
        "requirements": {},
        "entities": [],
        "app_name": "",
        "scope_prefix": "",
        "description": "Local validation test run",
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
        "cost_estimation": None,
        "validator_score": None,
        "validator_improvements": [],
        "validator_explanation": ""
    }
    
    print("Invoking graph Swarm...")
    try:
        final_state = graph.invoke(initial_state)
        print("\n=== Swarm Flow Complete ===")
        print(f"App Name: {final_state.get('app_name')}")
        print(f"Scope: {final_state.get('scope_prefix')}")
        
        print("\n--- Designed Roles (Max 6) ---")
        for r in final_state.get('roles', []):
            print(f" - {r.get('name')}: {r.get('description')}")
            
        print("\n--- Designed Tables & Explainability Trace ---")
        for t in final_state.get('tables', []):
            print(f" - {t.get('name')} (Extends: {t.get('extends_table')})")
            print(f"   Rationale: {t.get('rationale')}")
            print(f"   Confidence: {t.get('confidence') * 100:.1f}%" if t.get('confidence') else "   Confidence: N/A")
            print(f"   Alternatives Considered: {t.get('alternatives_considered')}")
            print(f"   Why Decision (Explainability): {t.get('why_decision')}")
            for f in t.get('fields', []):
                print(f"    * {f.get('name')} ({f.get('type')}) - Reason: {f.get('reason')}")
                if f.get('confidence'):
                    print(f"      [Explainability] Conf: {f.get('confidence')*100:.1f}% | Alts: {f.get('alternatives_considered')} | Why: {f.get('why_decision')}")
                
        print("\n--- Service Catalog Variables ---")
        for item in final_state.get('catalog_items', []):
            print(f" - {item.get('name')}: {item.get('description')}")
            for v in item.get('variables', []):
                print(f"    * Variable: {v.get('name')} ({v.get('type')})")
                
        print("\n--- Validation Score (AI Review) ---")
        print(f"Validator Score: {final_state.get('validator_score')}/100")
        print("Validator Explanation:")
        print(final_state.get('validator_explanation'))
        print("Recommended Improvements:")
        for imp in final_state.get('validator_improvements', []):
            print(f" - {imp}")
            
    except Exception as e:
        print(f"\n[ERROR] Execution Error: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()
