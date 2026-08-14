# 🏭 Manufacturing Risk Intelligence Platform (MRIP)

[![Python](https://img.shields.io/badge/Python-3.12%2B-blue.svg?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-19.0-61DAFB.svg?logo=react&logoColor=black)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-8.0-646CFF.svg?logo=vite&logoColor=white)](https://vitejs.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15%2B-4169E1.svg?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Neo4j](https://img.shields.io/badge/Neo4j-Graph_DB-008CC1.svg?logo=neo4j&logoColor=white)](https://neo4j.com/)
[![Groq AI](https://img.shields.io/badge/Groq-LLM_Advisor-F55036.svg)](https://groq.com/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

An enterprise-grade supply chain and manufacturing risk intelligence platform. MRIP delivers real-time visibility across multi-tier supplier networks, automated multi-factor risk scoring, Bill of Materials (BOM) bottleneck traversal via graph database, revenue-at-risk financial calculations, interactive supplier counter-proposals, and AI-powered executive advice.

---

## 📑 Table of Contents

- [Overview](#-overview)
- [Key Features](#-key-features)
- [System Architecture](#-system-architecture)
- [Tech Stack](#-tech-stack)
- [Repository Structure](#-repository-structure)
- [Quick Start Guide](#-quick-start-guide)
  - [Prerequisites](#prerequisites)
  - [1. Clone Repository](#1-clone-repository)
  - [2. Configure Environment Variables](#2-configure-environment-variables)
  - [3. Backend Setup](#3-backend-setup)
  - [4. Frontend Setup](#4-frontend-setup)
- [Default Login Credentials](#-default-login-credentials)
- [API Reference](#-api-reference)
- [Testing & Verification](#-testing--verification)
- [CI/CD Pipeline](#-cicd-pipeline)
- [Program & Contact Info](#-program--contact-info)

---

## 🌟 Overview

Modern manufacturing supply chains face disruptions from delayed purchase orders, single-source dependencies, and fluctuating supplier lead times. **MRIP** bridges the gap between ERP systems, procurement managers, and suppliers by providing:

1. **Active Supplier Collaboration**: Direct portal for suppliers to acknowledge purchase orders, submit counter-proposals, and update delivery commitments.
2. **Deterministic & ML-Driven Risk Scoring**: Multi-factor scoring across Supply Risk, Production Risk, and Business Impact (0–100 scale).
3. **Graph Dependency Traversal**: Neo4j-powered root-cause analysis tracking dependencies from customer sales orders down to raw component suppliers.
4. **Financial Revenue-at-Risk Engine**: Instant calculation of Money In (Customer Payment), Money Out (BOM Purchasing Bills), and Net Factory Profit per sales order.
5. **AI Executive Advisor**: LLM-generated natural language risk briefs highlighting critical path blockers and actionable mitigation strategies.

---

## ✨ Key Features

| Feature | Description |
|---|---|
| **📊 Operational & Executive Dashboard** | High-level metrics, inventory levels, critical order alerts, and dynamic risk distribution charts. |
| **🤝 Supplier Collaboration Portal** | Dedicated view for vendors to view purchase orders, submit schedule revisions, and track trust scores. |
| **📈 Multi-Factor Risk Assessment** | Comprehensive risk formulas combining supplier delivery reliability, inventory buffer health, and order value. |
| **🕸️ Neo4j Graph Dependency Mapping** | Maps `(:SalesOrder) ➔ (:Product) ➔ (:Material) ➔ (:Supplier)` to find single-point-of-failure bottlenecks. |
| **💵 Financial Exposure Engine** | Computes factory gross margins, revenue at risk, and delay penalties across all active product lines. |
| **🤖 AI Executive Advisor** | Powered by Groq LLM (DeepSeek / Qwen) to generate concise, human-readable executive summaries. |
| **🔄 SAP S/4HANA Integration** | Enterprise-ready connector supporting both live OData connections and sandbox mock modes. |
| **📋 Audit Log & History** | Comprehensive audit trail logging all order modifications, proposal approvals, and status transitions. |
| **🔐 Role-Based Access Control (RBAC)** | Secure JWT authentication separating Procurement Managers, Factory Executives, and Suppliers. |

---

## 🏗️ System Architecture

```text
┌───────────────────────────────────────────────────────────┐
│              Frontend Layer (React 19 + Vite)             │
│   • Operations Dashboard         • Supplier Portal        │
│   • Risk & Inventory Center      • AI Advisor Chat        │
└─────────────────────────────┬─────────────────────────────┘
                              │ REST API / JWT
┌─────────────────────────────▼─────────────────────────────┐
│                 Backend Layer (FastAPI)                   │
│   • Auth & RBAC               • Risk Scoring Engine       │
│   • Order & BOM Services      • Financial Profit Calc     │
│   • SAP Integration (Mock/Live)                           │
└──────────────┬──────────────┬──────────────┬──────────────┘
               │              │              │
       SQLAlchemy 2.0     Neo4j Driver   Groq API Client
               │              │              │
┌──────────────▼─────┐ ┌──────▼──────┐ ┌─────▼──────────────┐
│  PostgreSQL 15     │ │ Neo4j Graph │ │ AI Executive       │
│  (Relational Data) │ │ (Lineage &  │ │ Advisor (LLM)      │
│  12 Core Tables    │ │  Bottlenecks│ └────────────────────┘
└────────────────────┘ └─────────────┘
```

---

## 🛠️ Tech Stack

### Frontend
- **Framework**: React 19 (JavaScript / JSX)
- **Bundler & Dev Server**: Vite 8
- **Styling**: Modern Vanilla CSS with responsive design system
- **HTTP Client**: Axios
- **Linter**: Oxlint

### Backend
- **Framework**: FastAPI (Python 3.12)
- **ASGI Server**: Uvicorn
- **ORM & Database**: SQLAlchemy 2.0 + PostgreSQL 15
- **Graph Database**: Neo4j 5+ (Official Python Driver)
- **Authentication**: JWT (`python-jose` + `passlib` bcrypt)
- **AI & LLM**: Groq Cloud API (`deepseek-r1-distill-qwen-32b`)
- **Data Validation**: Pydantic v2

---

## 📂 Repository Structure

```text
MRIP/
├── backend/
│   ├── app/
│   │   ├── config.py                 # Central environment & application settings
│   │   ├── database.py               # SQLAlchemy database engine and session
│   │   ├── graph_database.py         # Neo4j connection pool and cypher queries
│   │   ├── main.py                   # FastAPI application initialization & routing
│   │   ├── models/                   # 12 SQLAlchemy ORM data models
│   │   ├── routers/                  # Modular REST API route handlers
│   │   ├── schemas/                  # Pydantic request/response schemas
│   │   └── services/                 # Business logic, Risk Engine, AI & SAP services
│   ├── interactive_test_cli.py       # Interactive terminal testing system
│   ├── test_full_terminal_flow.py    # Master 7-stage automated validation suite
│   ├── Dockerfile                    # Backend containerization
│   └── requirements.txt              # Python package dependencies
├── frontend/
│   ├── src/
│   │   ├── components/               # Reusable UI widgets, navigation & modals
│   │   ├── pages/                    # Main views (Dashboard, Risk, Supplier Portal, etc.)
│   │   ├── services/                 # Axios API integration clients
│   │   ├── App.jsx                   # React root component with routing
│   │   └── index.css                 # Core CSS design system
│   ├── package.json                  # Node.js dependencies and scripts
│   └── vite.config.js                # Vite build configuration
├── docs/                             # Deep-dive architecture and design specifications
├── data/                             # Initial seed CSV datasets
├── .env.example                      # Reference configuration file
├── azure-pipelines.yml               # CI verification and safety checks
└── README.md                         # Project documentation
```

---

## 🚀 Quick Start Guide

### Prerequisites
Make sure you have installed:
- **Python 3.12+** ([Download](https://www.python.org/downloads/))
- **Node.js 18+ & npm** ([Download](https://nodejs.org/))
- **PostgreSQL 15+** or **Docker Desktop**

---

### 1. Clone Repository

```bash
git clone https://github.com/your-username/manufacturing-risk-intelligence-core.git
cd manufacturing-risk-intelligence-core
```

---

### 2. Configure Environment Variables

Create your local `.env` configuration file in the project root by copying the template:

```bash
# Windows (PowerShell)
Copy-Item .env.example .env

# Linux / macOS
cp .env.example .env
```

Open `.env` and fill in your database credentials:

```ini
# Database Configuration
DB_HOST=localhost
DB_PORT=5432
DB_NAME=mrip_db
DB_USER=postgres
DB_PASSWORD=your_password_here

# Backend
BACKEND_HOST=0.0.0.0
BACKEND_PORT=8000
DEBUG=True

# JWT Secret Key (provide a secure random string)
SECRET_KEY=your_super_secret_jwt_key_here

# Groq LLM (Optional - for AI Advisor features)
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=deepseek-r1-distill-qwen-32b

# Neo4j Graph Database (Optional - defaults to lazy connection)
NEO4J_ENABLED=True
NEO4J_URI=neo4j+s://your-instance.databases.neo4j.io
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your_neo4j_password
```

> **Note**: Database and external services connect lazily. You can run the backend and explore basic features even while configuring external graph databases or LLM APIs.

---

### 3. Backend Setup

#### A. Set up Python Virtual Environment

```bash
# Windows
python -m venv venv
.\venv\Scripts\activate

# Linux / macOS
python3 -m venv venv
source venv/bin/activate
```

#### B. Install Dependencies

```bash
pip install -r backend/requirements.txt
```

#### C. Start the Backend API Server

```bash
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API will start at `http://localhost:8000`. On startup, tables are automatically initialized.

---

### 4. Frontend Setup

Open a new terminal window:

```bash
cd frontend

# Install dependencies
npm install

# Start Vite development server
npm run dev
```

Visit `http://localhost:5173` in your browser to access the web application.

---

## 🔑 Default Login Credentials

| Role | Username | Password | Access Scope |
|---|---|---|---|
| **Admin / Manager** | `admin` | `admin123` | Full access to Dashboard, Risk, Orders, Financials, and Settings |
| **Supplier User** | `supplier_apex` | `supplier123` | Supplier Portal: view assigned POs & submit counter-proposals |

---

## 📖 API Reference

Once the backend is running, explore the interactive documentation:
- **Swagger UI**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **ReDoc**: [http://localhost:8000/redoc](http://localhost:8000/redoc)

### Primary API Routes

| HTTP Method | Route | Description |
|---|---|---|
| `POST` | `/api/v1/auth/login` | Authenticate user and receive JWT access token |
| `GET` | `/api/v1/dashboard/summary` | Retrieve operational stats, revenue metrics & risk counts |
| `GET` | `/api/v1/risks` | List all calculated risk assessments |
| `GET` | `/api/v1/sales-orders` | Fetch customer sales orders with profit analysis |
| `GET` | `/api/v1/purchase-orders` | Fetch purchase orders with supplier commitments |
| `POST` | `/api/v1/supplier-interaction/counter-proposal` | Submit a supplier lead-time / quantity counter-proposal |
| `POST` | `/api/v1/supplier-interaction/review` | Approve or reject a supplier's proposal |
| `GET` | `/api/v1/graph/bottlenecks` | Neo4j graph traversal for critical supply chain delays |
| `GET` | `/api/v1/audit-logs` | Retrieve chronological system audit events |

---

## 🧪 Testing & Verification

MRIP includes automated test suites and interactive testing utilities:

### 1. Pure-Function Unit Tests
```bash
# Run unit tests (FMEA formula & trust score logic)
pytest backend/tests
```

### 2. Master 7-Stage End-to-End Test
```bash
cd backend
python test_full_terminal_flow.py
```

### 3. Interactive CLI Testing Tool
```bash
cd backend
python interactive_test_cli.py
```

### 4. Frontend Lint & Build Check
```bash
cd frontend
npm run lint
npm run build
```

---

## 🔄 CI/CD Pipeline

This project includes automated checks via **Azure Pipelines** (`azure-pipelines.yml`):
1. **Repository Guardrails**: Prevents secret leaks (ensures `.env` files are never tracked).
2. **Backend Integrity**: Validates Python dependencies, imports, and runs unit tests.
3. **Frontend Quality**: Runs `oxlint` static code analysis and executes `vite build` production compilation.

---

## 👥 Program & Contact Info

- **Project Code**: CP06
- **Program**: PACE26
- **Lead / Owner**: Srimathi Maran

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
