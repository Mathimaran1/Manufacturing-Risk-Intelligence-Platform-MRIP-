# MRIP — Manufacturing Risk Intelligence Platform

**Project Code:** CP06  
**Owner:** Srimathi Maran  
**Program:** PACE26  

A full-stack platform for managing and monitoring manufacturing supply chain risks, purchase orders, inventory, supplier counter-proposals, and audit logging.

## Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | React 18 + Vite |
| **Backend** | FastAPI (Python 3.12) |
| **Database** | PostgreSQL 15, DuckDB & Neo4j |
| **Auth** | JWT (python-jose + passlib/bcrypt) |
| **ORM** | SQLAlchemy 2.0 |
| **Containerization** | Docker Compose |

## Project Structure

```
MRIP/
├── backend/
│   ├── app/
│   │   ├── main.py           # FastAPI entry point
│   │   ├── config.py         # Settings from .env
│   │   ├── database.py       # SQLAlchemy engine & session
│   │   ├── models/           # SQLAlchemy models
│   │   ├── schemas/          # Pydantic request/response models
│   │   ├── routers/          # API route handlers
│   │   └── services/         # Risk engine, ML & auth services
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/                 # Vite + React Dashboard UI
├── docs/                     # Documentation & formulas
├── .env                      # Environment variables
└── docker-compose.yml
```

## Quick Start

### 1. Create & activate virtual environment
```bash
python -m venv venv
# Windows
.\venv\Scripts\activate
# Linux/Mac
source venv/bin/activate
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
cd frontend && npm install
```

### 3. Run Backend & Frontend
```bash
# Backend
cd backend && uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend && npm run dev
```

### 4. Access API docs
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
