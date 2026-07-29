# ─────────────────────────────────────────────────────────────────
# MRIP - Data Schemas Forwarding Shim
# Re-exports all domain schemas from subpackages for backwards compatibility
# ─────────────────────────────────────────────────────────────────

from app.schemas.catalog.product import ProductCreate, ProductUpdate, ProductResponse
from app.schemas.catalog.material import MaterialCreate, MaterialUpdate, MaterialResponse
from app.schemas.catalog.bom import BOMCreate, BOMUpdate, BOMResponse
from app.schemas.catalog.inventory import InventoryCreate, InventoryUpdate, InventoryResponse

from app.schemas.supplier.supplier import SupplierCreate, SupplierUpdate, SupplierResponse
from app.schemas.supplier.supplier_material import SupplierMaterialCreate, SupplierMaterialUpdate, SupplierMaterialResponse

from app.schemas.orders.sales_order import SalesOrderCreate, SalesOrderUpdate, SalesOrderResponse
from app.schemas.orders.purchase_order import (
    PurchaseOrderCreate, PurchaseOrderUpdate, PurchaseOrderResponse,
    CounterProposalRequest, PORejectionRequest
)
from app.schemas.orders.purchase_order_item import PurchaseOrderItemCreate, PurchaseOrderItemUpdate, PurchaseOrderItemResponse

from app.schemas.risk.risk_assessment import RiskAssessmentCreate, RiskAssessmentUpdate, RiskAssessmentResponse
from app.schemas.risk.notification import NotificationCreate, NotificationUpdate, NotificationResponse
from app.schemas.risk.llm import LLMQueryRequest, LLMQueryResponse

from app.schemas.graph.graph_sync import (
    GraphWriteStat, GraphConstraintSummary, GraphSyncResponse, GraphCountsResponse
)

from app.schemas.filters.filters import (
    PaginationFilter, ProductFilter, MaterialFilter, BOMFilter,
    InventoryFilter, SupplierFilter, SupplierMaterialFilter,
    SalesOrderFilter, PurchaseOrderFilter, PurchaseOrderItemFilter,
    RiskAssessmentFilter, NotificationFilter
)

__all__ = [
    "ProductCreate", "ProductUpdate", "ProductResponse",
    "MaterialCreate", "MaterialUpdate", "MaterialResponse",
    "BOMCreate", "BOMUpdate", "BOMResponse",
    "InventoryCreate", "InventoryUpdate", "InventoryResponse",
    "SupplierCreate", "SupplierUpdate", "SupplierResponse",
    "SupplierMaterialCreate", "SupplierMaterialUpdate", "SupplierMaterialResponse",
    "SalesOrderCreate", "SalesOrderUpdate", "SalesOrderResponse",
    "PurchaseOrderCreate", "PurchaseOrderUpdate", "PurchaseOrderResponse",
    "CounterProposalRequest", "PORejectionRequest",
    "PurchaseOrderItemCreate", "PurchaseOrderItemUpdate", "PurchaseOrderItemResponse",
    "RiskAssessmentCreate", "RiskAssessmentUpdate", "RiskAssessmentResponse",
    "NotificationCreate", "NotificationUpdate", "NotificationResponse",
    "LLMQueryRequest", "LLMQueryResponse",
    "GraphWriteStat", "GraphConstraintSummary", "GraphSyncResponse", "GraphCountsResponse",
    "PaginationFilter", "ProductFilter", "MaterialFilter", "BOMFilter",
    "InventoryFilter", "SupplierFilter", "SupplierMaterialFilter",
    "SalesOrderFilter", "PurchaseOrderFilter", "PurchaseOrderItemFilter",
    "RiskAssessmentFilter", "NotificationFilter"
]
