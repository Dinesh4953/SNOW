# ServiceNow AI Solution Architect Backend

This application is an AI-powered Solution Architect Swarm that translates natural language requirements into production-ready, highly compliant ServiceNow scoped applications.

---

## 🌟 Key Features

### 1. Decision Trace & Explainability (Judges' Choice)
Every database schema choice (table inheritance, reference field targets) is backed by a **Decision Trace** containing:
* **Rationale**: Architectural explanation of the inheritance model or field choice.
* **Confidence**: AI confidence score (e.g., 94%) for the decision.
* **Alternatives Considered**: Other architectural structures or tables evaluated and rejected (e.g., "custom standalone table", "incident").
* **Why Decision (Explainability)**: A detailed rationale explaining the selection and why the alternatives were rejected. This directly supports the **"Why?" explainability button** on your Service Portal frontend widget.

### 2. ServiceNow Knowledge Base (Local RAG)
The swarm utilizes a local database dictionary ([knowledge_base.json](agents/knowledge_base.json)) storing best practices, inheritance rules, reference standards, and common mistakes for standard ServiceNow tables (`task`, `incident`, `cmdb_ci`, `sys_user`, `cmn_department`, `core_company`). This context is retrieved at runtime to guide the agents and prevent hallucinations (like extending CMDB for request processes).

### 3. Automated Review and Interactive Refactoring
An **AI Validator Agent** audits the completed blueprint for flaws (e.g. duplicate columns on inherited task tables, text inputs instead of sys_user references, missing SLAs) and issues an **Architecture score**. You can click **YES, FIX AUTOMATICALLY** in the UI to trigger the `/api/fix` refactoring engine which updates the schema and raises the compliance score.

---

## 🚀 How to Set Up and Run

### Step 1: Configure Environment Variables
Create or update the `.env` file in the root directory:
```env
# ServiceNow PDI Instance Credentials
SN_INSTANCE_URL=https://<your-instance-id>.service-now.com/
SN_USERNAME=admin
SN_PASSWORD=<your-pdi-password>

# Groq API Keys (Supports key rotation for rate limits)
GROQ_API_KEY=gsk_your_primary_api_key
GROQ_API_1=gsk_optional_key_1
GROQ_API_2=gsk_optional_key_2

# Model configuration
GROQ_MODEL=llama-3.3-70b-versatile
PORT=8000
```

### Step 2: Start the FastAPI Server
Launch the backend server locally:
```bash
python main.py
```
Uvicorn will spin up the server on `http://127.0.0.1:8000`.

### Step 3: Expose Server via Ngrok (For ServiceNow Integration)
To connect the backend to your ServiceNow Service Portal Widget (as shown in your 3rd screenshot), expose the local port using ngrok:
```bash
ngrok http 8000
```
Copy the generated public URL (e.g. `https://xxxx-xx-xx-xx.ngrok-free.app`).

### Step 4: Link ServiceNow Service Portal Widget
1. Open the ServiceNow Service Portal Widget Editor for **AI Architect Chat**.
2. In the **Client Script** section of the widget (line 10 as shown in your screenshot), paste the ngrok URL:
   ```javascript
   c.backendUrl = "https://xxxx-xx-xx-xx.ngrok-free.app";
   ```
3. Save the widget configuration.

---

## 🎮 How to Use and Test the Application

### 1. Define your Business Problem
Open your ServiceNow Service Portal chat widget page, type a problem statement in the input field, and click **Send**:
* *Sample Prompt*: `"We need a custom application for municipal service requests. Citizens should submit permit requests and report noise complaints. Officers should approve permits and schedule inspections. We need automated assignment notifications and daily SLA check runs."`

### 2. Review the Generated Architecture
The backend will run the LangGraph swarm. Once completed, your chat widget will render the blueprint:
- **Circular Gauge**: Displays the Architecture Score (e.g., `85/100`).
- **Review Card**: Recommends improvements (e.g. "Requester field should reference sys_user", "Remove duplicate inherited fields").
- **Interactive Refactoring Card**: Asks "Would you like me to fix these automatically? YES / NO".
- **Schema Explorer**: Expands tables to show field lists, reference tables, and a **"Why?" explainability link** containing the decision trace.

### 3. Apply Automated Fixes
Click **YES** on the refactoring card. The widget calls `/api/fix` on the backend. The backend refactors the JSON blueprint (e.g. setting `extends_table` to `task`, removing duplicate fields, changing text fields to standard references), and recalculates the validation score. The score will rise (e.g. to `98/100`), showing real-time self-review!

### 4. Deploy and Verify on ServiceNow
Click **Deploy** in the portal widget:
1. The backend makes REST calls to your ServiceNow PDI.
2. It registers the scoped app, creates the tables, fields, roles, catalog variables, client scripts, notifications, and Flow Designer placeholders.
3. Open **Studio** or **Workflow Studio** in your ServiceNow PDI to see the newly generated tables and your active **Flow Designer Flow**!
