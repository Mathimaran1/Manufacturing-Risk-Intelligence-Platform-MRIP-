# ─────────────────────────────────────────────────────────────────
# MRIP - FastAPI Application Entry Point
# ─────────────────────────────────────────────────────────────────

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings
from app.database import engine, Base
from app.graph_database import close_driver, verify_connectivity

# Import all models so they are registered with SQLAlchemy
from app.models import (
    User, Product, Material, BOM, Inventory,
    Supplier, SupplierMaterial, SalesOrder,
    PurchaseOrder, PurchaseOrderItem, SalesOrderReservation,
    RiskAssessment, Notification,
)


# Import routers
from app.routers import (
    auth, products, materials, bom as bom_router,
    inventory as inv_router, suppliers, supplier_materials,
    sales_orders, purchase_orders, purchase_order_items,
    risk_assessments, notifications, dashboard,
    reports, sap, supplier_interaction, graph_sync, audit_logs
)

settings = get_settings()

# ── Create FastAPI app ────────────────────────────────────────────
app = FastAPI(
    title="MRIP - Manufacturing Risk Intelligence Platform",
    description="API for managing manufacturing supply chain risks, "
                "purchase orders, inventory, and supplier relationships.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS Middleware ───────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Register Routers ─────────────────────────────────────────────
PREFIX = "/api/v1"

app.include_router(auth.router,                prefix=f"{PREFIX}/auth",                 tags=["Authentication"])
app.include_router(dashboard.router,            prefix=f"{PREFIX}/dashboard",            tags=["Dashboard"])
app.include_router(products.router,             prefix=f"{PREFIX}/products",             tags=["Products"])
app.include_router(materials.router,            prefix=f"{PREFIX}/materials",            tags=["Materials"])
app.include_router(bom_router.router,           prefix=f"{PREFIX}/boms",                 tags=["Bill of Materials"])
app.include_router(inv_router.router,           prefix=f"{PREFIX}/inventory",            tags=["Inventory"])
app.include_router(suppliers.router,            prefix=f"{PREFIX}/suppliers",            tags=["Suppliers"])
app.include_router(supplier_materials.router,   prefix=f"{PREFIX}/supplier-materials",   tags=["Supplier Materials"])
app.include_router(sales_orders.router,         prefix=f"{PREFIX}/sales-orders",         tags=["Sales Orders"])
app.include_router(purchase_orders.router,      prefix=f"{PREFIX}/purchase-orders",      tags=["Purchase Orders"])
app.include_router(purchase_order_items.router, prefix=f"{PREFIX}/purchase-order-items", tags=["Purchase Order Items"])
app.include_router(supplier_interaction.router, prefix=f"{PREFIX}/supplier-interaction", tags=["Supplier Interaction"])
app.include_router(risk_assessments.router,     prefix=f"{PREFIX}/risks",                tags=["Risk Assessments"])
app.include_router(notifications.router,        prefix=f"{PREFIX}/notifications",        tags=["Notifications"])
app.include_router(reports.router,              prefix=f"{PREFIX}/reports",              tags=["Reports"])
app.include_router(sap.router,                  prefix=f"{PREFIX}/sap",                  tags=["SAP Integration"])
app.include_router(graph_sync.router,           prefix=f"{PREFIX}/graph",                tags=["Graph Sync"])
app.include_router(audit_logs.router,           prefix=f"{PREFIX}/audit-logs",           tags=["Audit Logs"])


from sqlalchemy.orm import Session
from sqlalchemy import select, text
from app.database import SessionLocal
from app.models.user import User
from app.models.supplier import Supplier
from app.services.auth import hash_password
from app.services.business.business_process import backfill_order_reservations


# ── Startup Event ─────────────────────────────────────────────────
@app.on_event("startup")
async def on_startup():
    """Create all tables and seed default admin + supplier login accounts on startup."""
    Base.metadata.create_all(bind=engine)

    # create_all only creates brand-new tables — it never ALTERs an existing
    # one, so the supplier_id FK added to the users table has to be applied
    # by hand here. Safe to run on every startup: Postgres no-ops when the
    # column already exists.
    try:
        with engine.connect() as conn:
            conn.execute(text(
                "ALTER TABLE users ADD COLUMN IF NOT EXISTS supplier_id VARCHAR(10) REFERENCES suppliers(supplier_id)"
            ))
            # purchase_order_item_id was VARCHAR(10), but IDs are generated as
            # "{purchase_order_id}-ITM1" (e.g. "PO0971-ITM1" = 11 chars), which
            # always overflowed the column. Widen it to fit the real ID format.
            conn.execute(text(
                "ALTER TABLE purchase_order_items ALTER COLUMN purchase_order_item_id TYPE VARCHAR(20)"
            ))
            conn.commit()
    except Exception as e:
        print(f"Startup schema notice: {e}")

    # Auto-seed default admin user if missing
    db: Session = SessionLocal()
    try:
        admin_user = db.scalar(select(User).where(User.email == "admin@mrip.com"))
        if not admin_user:
            admin_user = User(
                username="admin@mrip.com",
                email="admin@mrip.com",
                password_hash=hash_password("admin123"),
                full_name="System Admin",
                role="admin",
                is_active=True
            )
            db.add(admin_user)
            db.commit()
            print("Default admin user (admin@mrip.com / admin123) created!")

        # Auto-seed one login account per Supplier (username = supplier_id,
        # password = supplier123) so each supplier can log in as themselves
        # instead of the app resolving identity client-side with no auth.
        suppliers_missing_login = db.scalars(
            select(Supplier).where(~Supplier.supplier_id.in_(select(User.supplier_id).where(User.supplier_id.is_not(None))))
        ).all()
        if suppliers_missing_login:
            for supplier in suppliers_missing_login:
                db.add(User(
                    username=supplier.supplier_id,
                    email=f"{supplier.supplier_id.lower()}@suppliers.mrip.local",
                    password_hash=hash_password("supplier123"),
                    full_name=supplier.supplier_name,
                    role="supplier",
                    is_active=True,
                    supplier_id=supplier.supplier_id
                ))
            db.commit()
            print(f"Seeded {len(suppliers_missing_login)} supplier login account(s) (password: supplier123).")

        # One-time reconciliation for orders reserved before the per-order
        # reservation ledger existed — see backfill_order_reservations docstring.
        backfill_order_reservations(db)
    except Exception as e:
        print(f"Startup seed notice: {e}")
    finally:
        db.close()

    # ── Neo4j connectivity check (optional secondary database) ────
    neo4j_ok, neo4j_message = verify_connectivity()
    if neo4j_ok:
        print(f"Neo4j: {neo4j_message}")
    else:
        print(f"Neo4j unavailable: {neo4j_message}")
        print("Neo4j warning: degrading to the existing graph analysis path. "
              "Core MRIP functionality is unaffected.")

    print("MRIP Backend started successfully!")


# ── Shutdown Event ────────────────────────────────────────────────
@app.on_event("shutdown")
async def on_shutdown():
    """Release the Neo4j driver and its connection pool."""
    close_driver()


# ── Health Check ──────────────────────────────────────────────────
@app.get("/health", tags=["Health"])
async def health_check():
    neo4j_ok, neo4j_message = verify_connectivity()
    return {
        "status": "healthy",
        "service": "MRIP Backend",
        "version": "1.0.0",
        "neo4j": {
            "enabled": settings.NEO4J_ENABLED,
            "status": "connected" if neo4j_ok else "unavailable",
            "detail": neo4j_message,
        },
    }


@app.get("/health/neo4j", tags=["Health"])
async def neo4j_health_check():
    """Detailed Neo4j connectivity state. Credentials are never returned."""
    neo4j_ok, neo4j_message = verify_connectivity()
    return {
        "enabled": settings.NEO4J_ENABLED,
        "connected": neo4j_ok,
        "status": "connected" if neo4j_ok else "unavailable",
        "detail": neo4j_message,
        "database": settings.NEO4J_DATABASE,
        "degraded_mode": not neo4j_ok,
    }
