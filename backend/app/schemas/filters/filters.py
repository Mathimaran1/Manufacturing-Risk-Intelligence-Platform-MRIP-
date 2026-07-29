from pydantic import BaseModel
from typing import Optional
from datetime import date


class PaginationFilter(BaseModel):
    page: int = 1
    size: int = 20
    sort: Optional[str] = None
    order: str = "desc"

class ProductFilter(PaginationFilter):
    category: Optional[str] = None
    name: Optional[str] = None

class MaterialFilter(PaginationFilter):
    category: Optional[str] = None
    name: Optional[str] = None
    lowStock: Optional[bool] = None
    critical: Optional[bool] = None
    reorder: Optional[bool] = None

class BOMFilter(PaginationFilter):
    productId: Optional[str] = None
    materialId: Optional[str] = None
    productName: Optional[str] = None
    materialName: Optional[str] = None

class InventoryFilter(PaginationFilter):
    materialId: Optional[str] = None
    materialName: Optional[str] = None
    status: Optional[str] = None
    lowStock: Optional[bool] = None
    critical: Optional[bool] = None
    availableLessThan: Optional[int] = None

class SupplierFilter(PaginationFilter):
    name: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    status: Optional[str] = None

class SupplierMaterialFilter(PaginationFilter):
    supplierId: Optional[str] = None
    materialId: Optional[str] = None
    leadTimeLessThan: Optional[int] = None
    priceLessThan: Optional[float] = None

class SalesOrderFilter(PaginationFilter):
    customerName: Optional[str] = None
    customerEmail: Optional[str] = None
    productId: Optional[str] = None
    status: Optional[str] = None
    fromDate: Optional[date] = None
    toDate: Optional[date] = None

class PurchaseOrderFilter(PaginationFilter):
    supplierId: Optional[str] = None
    salesOrderId: Optional[str] = None
    status: Optional[str] = None
    riskLevel: Optional[str] = None
    fromDate: Optional[date] = None
    toDate: Optional[date] = None

class PurchaseOrderItemFilter(PaginationFilter):
    purchaseOrderId: Optional[str] = None
    materialId: Optional[str] = None
    productId: Optional[str] = None

class RiskAssessmentFilter(PaginationFilter):
    purchaseOrderId: Optional[str] = None
    riskLevel: Optional[str] = None
    overallRiskGreaterThan: Optional[float] = None
    recommendation: Optional[str] = None

class NotificationFilter(PaginationFilter):
    status: Optional[str] = None
    riskLevel: Optional[str] = None
    today: Optional[bool] = None
    fromDate: Optional[date] = None
    toDate: Optional[date] = None
