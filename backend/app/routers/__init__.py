# MRIP Routers Package
from app.routers.auth import auth
from app.routers.catalog import products, materials, bom, inventory
from app.routers.supplier import suppliers, supplier_materials, supplier_interaction
from app.routers.orders import sales_orders, purchase_orders, purchase_order_items
from app.routers.risk import risk_assessments, notifications
from app.routers.analytics import dashboard, reports
from app.routers.graph import graph_sync
from app.routers.audit import audit_logs
from app.routers import sap

__all__ = [
    "auth", "products", "materials", "bom", "inventory",
    "suppliers", "supplier_materials", "supplier_interaction",
    "sales_orders", "purchase_orders", "purchase_order_items",
    "risk_assessments", "notifications", "dashboard",
    "reports", "sap", "graph_sync", "audit_logs",
]
