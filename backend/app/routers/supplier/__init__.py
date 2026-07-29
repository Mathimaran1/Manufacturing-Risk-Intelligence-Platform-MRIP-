from app.routers.supplier.suppliers import router as suppliers_router
from app.routers.supplier.supplier_materials import router as supplier_materials_router
from app.routers.supplier.supplier_interaction import router as supplier_interaction_router

__all__ = ["suppliers_router", "supplier_materials_router", "supplier_interaction_router"]
