from app.routers.catalog.products import router as products_router
from app.routers.catalog.materials import router as materials_router
from app.routers.catalog.bom import router as bom_router
from app.routers.catalog.inventory import router as inventory_router

__all__ = ["products_router", "materials_router", "bom_router", "inventory_router"]
