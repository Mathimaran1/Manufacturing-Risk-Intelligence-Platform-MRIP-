# 🏭 MRIP - Manufacturing Risk Intelligence Platform
## System Architecture & Project Documentation

### 📌 Overview
MRIP (Manufacturing Risk Intelligence Platform) is an enterprise-grade manufacturing intelligence system featuring a **Supplier Input Portal**, **Automated Risk Detection & Scoring Engine**, **Multi-Model ML Delay Classifier**, **Neo4j Graph Database Dependency Traversal**, **Financial Revenue at Risk & Factory Profit Calculator**, and an **Actionable Recommendation Engine**.

---

### 📂 Repository Structure
```text
/
├── backend/                  # API, Services, ML Models & Database Layer
│   ├── app/
│   │   ├── models/           # SQLAlchemy ORM Models (12 Normalized Tables)
│   │   ├── routers/          # FastAPI REST API Endpoints
│   │   ├── schemas/          # Pydantic Data Validation Schemas
│   │   └── services/         # Risk Engine, Graph Engine, Neo4j & Groq LLM
│   ├── interactive_test_cli.py # Interactive CLI Terminal System (Options 1-8)
│   └── test_full_terminal_flow.py # Master 7-Stage Automated Verification Suite
│
├── frontend/                 # UI Application (React / Vite Web Application)
│
└── docs/                     # Design Documents, Architecture Notes & Diagrams
    ├── ARCHITECTURE_OVERVIEW.md
    ├── SUPPLIER_PORTAL_AND_RISK_DESIGN.md
    └── NEO4J_GRAPH_AND_LLM_ADVISOR.md
```

---

### 🌿 Git & Azure DevOps Workflow
1. **Repository Setup**: Clone repository to local environment.
2. **Branching Strategy**: Create feature branches off `main` for all work:
   ```bash
   git checkout -b feature/us-101-supplier-portal
   ```
3. **Commit Convention**: Include Azure DevOps User Story ID in commit messages:
   ```bash
   git commit -m "US #101: Add supplier counter-proposal review and risk scoring"
   ```
4. **Pull Requests**: Open Pull Requests (PRs) against `main` for code review and automated verification.

---

### ⚙️ Core Technical Components

#### 1. Relational Database Layer (PostgreSQL)
- **12 Fully Normalized Tables**: `users`, `sales_orders`, `products`, `boms`, `materials`, `inventory`, `suppliers`, `supplier_materials`, `purchase_orders`, `purchase_order_items`, `risk_assessments`, `notifications`.

#### 2. Graph Dependency & Root Cause Traversal (Neo4j & Python)
- Maps supply chain networks into graph nodes:
  `(:SalesOrder)-[:HAS_PRODUCT]->(:Product)-[:REQUIRES_MATERIAL]->(:Material)-[:SUPPLIED_BY]->(:Supplier)`
- Calculates critical path lead-time bottlenecks and distinguishes between **unissued PO shortages** and **issued PO supplier delays**.

#### 3. Multi-Model ML Risk Intelligence
- Ensemble model combining:
  - **Supply Risk Score** (0–100)
  - **Production Risk Score** (0–100)
  - **Business Impact Score** (0–100)
- Unified Risk Score formula calibrated to rounded integer scale.

#### 4. Financial Profit & Revenue at Risk Engine
- Evaluates total financial exposure per order:
  - `Total Customer Payment (Money In)`: Total order revenue at risk.
  - `Raw Material Bills (Money Out)`: Total procurement component purchasing cost.
  - `Net Factory Profit (Money Kept)`: `[Formula: Net Profit = Money In - Money Out]`

#### 5. AI Executive Advisor (Groq Qwen 27B LLM)
- Synthesizes complex graph facts into 1 natural, unambiguous executive sentence identifying customer, product, missing materials count, and primary bottleneck vendor.

---

### 🚀 Getting Started & Local Execution
```bash
# 1. Navigate to backend directory
cd backend

# 2. Activate virtual environment and run Interactive CLI
..\venv\Scripts\python.exe interactive_test_cli.py

# 3. Run Master Automated 7-Stage Verification Suite
..\venv\Scripts\python.exe test_full_terminal_flow.py
```
