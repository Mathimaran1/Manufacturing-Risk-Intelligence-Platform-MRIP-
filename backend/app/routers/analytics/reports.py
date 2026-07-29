# ==============================================================================
# MRIP - Reports Router
# Purpose: Generates summary reports across all business domains.
# ==============================================================================

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from typing import Optional
from datetime import date
from pydantic import BaseModel

from app.database import get_db
from app.models import (
    Product, Material, Inventory, Supplier, SupplierMaterial,
    SalesOrder, PurchaseOrder, PurchaseOrderItem, RiskAssessment, Notification
)

from app.services.auth import get_current_user

router = APIRouter()


@router.get("/sales")
def report_sales(
    fromDate: Optional[date] = Query(None, alias="from"),
    toDate: Optional[date] = Query(None, alias="to"),
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    stmt = select(SalesOrder)
    if fromDate:
        stmt = stmt.where(SalesOrder.order_date >= fromDate)
    if toDate:
        stmt = stmt.where(SalesOrder.order_date <= toDate)

    orders = db.scalars(stmt).all()
    total_orders = len(orders)
    total_quantity = sum(o.order_quantity for o in orders)

    status_breakdown = {}
    product_breakdown = {}
    for o in orders:
        status_breakdown[o.status] = status_breakdown.get(o.status, 0) + 1
        product_breakdown[o.product_name] = product_breakdown.get(o.product_name, 0) + o.order_quantity

    return {
        "report": "Sales Report",
        "period": {"from": str(fromDate) if fromDate else "all", "to": str(toDate) if toDate else "all"},
        "total_orders": total_orders,
        "total_quantity": total_quantity,
        "status_breakdown": status_breakdown,
        "product_breakdown": product_breakdown,
    }


@router.get("/inventory")
def report_inventory(
    status: Optional[str] = Query(None, description="Filter by inventory status"),
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    stmt = select(Inventory)
    if status:
        stmt = stmt.where(Inventory.inventory_status == status)

    items = db.scalars(stmt).all()
    total_current = sum(i.current_stock for i in items)
    total_reserved = sum(i.reserved_stock for i in items)
    total_available = sum(i.available_stock for i in items)

    status_dist = {}
    for i in items:
        status_dist[i.inventory_status] = status_dist.get(i.inventory_status, 0) + 1

    critical_items = [
        {"material_id": i.material_id, "material_name": i.material_name, "available_stock": i.available_stock}
        for i in items if i.inventory_status == "Critical Stock"
    ]

    return {
        "report": "Inventory Report",
        "total_materials": len(items),
        "total_current_stock": total_current,
        "total_reserved_stock": total_reserved,
        "total_available_stock": total_available,
        "status_distribution": status_dist,
        "critical_items": critical_items,
    }


@router.get("/purchase-orders")
def report_purchase_orders(
    status: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    po_stmt = select(PurchaseOrder)
    if status:
        po_stmt = po_stmt.where(PurchaseOrder.status == status)

    pos = db.scalars(po_stmt).all()
    po_ids = [po.purchase_order_id for po in pos]

    total_value = 0
    if po_ids:
        total_value = db.scalar(
            select(func.sum(PurchaseOrderItem.total_price))
            .where(PurchaseOrderItem.purchase_order_id.in_(po_ids))
        ) or 0

    status_dist = {}
    supplier_dist = {}
    for po in pos:
        status_dist[po.status] = status_dist.get(po.status, 0) + 1
        supplier_dist[po.supplier_name] = supplier_dist.get(po.supplier_name, 0) + 1

    return {
        "report": "Purchase Orders Report",
        "total_purchase_orders": len(pos),
        "total_value": round(float(total_value), 2),
        "status_breakdown": status_dist,
        "supplier_breakdown": supplier_dist,
    }


@router.get("/suppliers")
def report_suppliers(db: Session = Depends(get_db), _=Depends(get_current_user)):
    suppliers = db.scalars(select(Supplier)).all()
    report_data = []

    for sup in suppliers:
        mat_count = db.scalar(select(func.count(SupplierMaterial.supplier_material_id)).where(SupplierMaterial.supplier_id == sup.supplier_id))
        po_count = db.scalar(select(func.count(PurchaseOrder.purchase_order_id)).where(PurchaseOrder.supplier_id == sup.supplier_id))

        report_data.append({
            "supplier_id": sup.supplier_id,
            "supplier_name": sup.supplier_name,
            "status": sup.status,
            "city": sup.city,
            "state": sup.state,
            "materials_supplied": mat_count,
            "purchase_orders": po_count,
        })

    return {
        "report": "Supplier Report",
        "total_suppliers": len(suppliers),
        "active": sum(1 for s in suppliers if s.status == "Active"),
        "suspended": sum(1 for s in suppliers if s.status == "Suspended"),
        "suppliers": report_data,
    }


@router.get("/risks")
def report_risks(
    riskLevel: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    stmt = select(RiskAssessment)
    if riskLevel:
        stmt = stmt.where(RiskAssessment.risk_level == riskLevel)

    risks = db.scalars(stmt).all()
    avg_risk = sum(float(r.overall_risk) for r in risks) / len(risks) if risks else 0

    level_dist = {}
    rec_dist = {}
    for r in risks:
        level_dist[r.risk_level] = level_dist.get(r.risk_level, 0) + 1
        rec_dist[r.recommendation] = rec_dist.get(r.recommendation, 0) + 1

    top_risks = sorted(risks, key=lambda r: float(r.overall_risk), reverse=True)[:10]

    return {
        "report": "Risk Assessment Report",
        "total_assessments": len(risks),
        "average_risk_score": round(avg_risk, 2),
        "level_distribution": level_dist,
        "recommendation_distribution": rec_dist,
        "top_risks": [
            {
                "risk_id": r.risk_id,
                "purchase_order_id": r.purchase_order_id,
                "overall_risk": float(r.overall_risk),
                "risk_level": r.risk_level,
                "recommendation": r.recommendation,
            }
            for r in top_risks
        ],
    }


@router.get("/dashboard")
def report_dashboard(db: Session = Depends(get_db), _=Depends(get_current_user)):
    return {
        "report": "Executive Dashboard Report",
        "products": db.scalar(select(func.count(Product.product_id))),
        "materials": db.scalar(select(func.count(Material.material_id))),
        "suppliers": {
            "total": db.scalar(select(func.count(Supplier.supplier_id))),
            "active": db.scalar(select(func.count(Supplier.supplier_id)).where(Supplier.status == "Active")),
        },
        "sales_orders": {
            "total": db.scalar(select(func.count(SalesOrder.sales_order_id))),
            "pending": db.scalar(select(func.count(SalesOrder.sales_order_id)).where(SalesOrder.status == "Pending")),
            "completed": db.scalar(select(func.count(SalesOrder.sales_order_id)).where(SalesOrder.status == "Completed")),
        },
        "purchase_orders": {
            "total": db.scalar(select(func.count(PurchaseOrder.purchase_order_id))),
            "total_value": round(float(db.scalar(select(func.sum(PurchaseOrderItem.total_price))) or 0), 2),
        },
        "risk_overview": {
            "critical": db.scalar(select(func.count(RiskAssessment.risk_id)).where(RiskAssessment.risk_level == "Critical")),
            "high": db.scalar(select(func.count(RiskAssessment.risk_id)).where(RiskAssessment.risk_level == "High")),
            "medium": db.scalar(select(func.count(RiskAssessment.risk_id)).where(RiskAssessment.risk_level == "Medium")),
            "low": db.scalar(select(func.count(RiskAssessment.risk_id)).where(RiskAssessment.risk_level == "Low")),
        },
        "notifications_unread": db.scalar(select(func.count(Notification.notification_id)).where(Notification.status == "Unread")),
    }


class GenerateReportRequest(BaseModel):
    report_type: str
    from_date: Optional[str] = None
    to_date: Optional[str] = None

@router.post("/generate")
def generate_report(payload: GenerateReportRequest, db: Session = Depends(get_db), _=Depends(get_current_user)):
    return {
        "message": f"Report generation initiated: {payload.report_type}",
        "report_type": payload.report_type,
        "from_date": payload.from_date,
        "to_date": payload.to_date,
        "status": "pending",
        "note": "AI-powered report generation will be implemented in a future release.",
    }
