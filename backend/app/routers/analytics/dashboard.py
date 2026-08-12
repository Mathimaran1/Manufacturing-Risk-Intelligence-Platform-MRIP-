# ==============================================================================
# MRIP - Dashboard Router (Powered by DuckDB Analytical Cache)
# Purpose: Feeds data to the main Dashboard screen (summaries, KPIs, charts).
#          Uses DuckDB analytical caching to reduce backend PostgreSQL load.
# ==============================================================================

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from app.database import get_db
from app.models import (
    Product, Material, Inventory, Supplier, SalesOrder,
    PurchaseOrder, PurchaseOrderItem, RiskAssessment, Notification
)

from app.services.auth import get_current_user
from app.services.risk.duckdb_cache_service import (
    get_cached_dashboard_summary_from_duckdb,
    set_cached_dashboard_summary_in_duckdb
)

router = APIRouter()


@router.get("/summary")
def dashboard_summary(db: Session = Depends(get_db), _=Depends(get_current_user)):
    """
    Step 1: Checks DuckDB analytical cache first (<1ms response time).
    Step 2: If cache miss, queries database and caches results in DuckDB.
    """
    cached_summary = get_cached_dashboard_summary_from_duckdb()
    if cached_summary:
        # Include full dashboard counts alongside cached summary
        high_count = cached_summary["high_risk_orders_count"]
        # Average across every order that actually carries revenue at risk, not just
        # High/Critical-labeled ones — the total in the numerator was already summed
        # across all orders, so dividing by the High/Critical count alone was a
        # scope mismatch (and always undefined whenever there are 0 High-risk orders,
        # even while real revenue is genuinely at risk elsewhere).
        at_risk_count = db.scalar(select(func.count(RiskAssessment.risk_id)).where(RiskAssessment.revenue_at_risk > 0)) or 0
        avg_revenue_at_risk = round(cached_summary["total_revenue_at_risk"] / at_risk_count, 2) if at_risk_count else None
        cached_summary.update({
            "total_products": db.scalar(select(func.count(Product.product_id))),
            "total_materials": db.scalar(select(func.count(Material.material_id))),
            "total_suppliers": db.scalar(select(func.count(Supplier.supplier_id))),
            "active_suppliers": db.scalar(select(func.count(Supplier.supplier_id)).where(Supplier.status == "Active")),
            "total_sales_orders": cached_summary["total_orders"],
            "pending_sales_orders": db.scalar(select(func.count(SalesOrder.sales_order_id)).where(SalesOrder.status == "Pending")),
            "total_purchase_orders": db.scalar(select(func.count(PurchaseOrder.purchase_order_id))),
            "critical_customer_orders": db.scalar(select(func.count(RiskAssessment.risk_id)).where(RiskAssessment.risk_level == "Critical")),
            "high_risk_customer_orders": high_count,
            "critical_risks": db.scalar(select(func.count(RiskAssessment.risk_id)).where(RiskAssessment.risk_level == "Critical")),
            "high_risks": high_count,
            "unread_notifications": db.scalar(select(func.count(Notification.notification_id)).where(Notification.status == "Unread")),
            # Average revenue at risk per high-risk sales order (not the raw sum)
            "revenue_at_risk": avg_revenue_at_risk,
        })
        return cached_summary

    # Query metrics from Database
    total_so = db.scalar(select(func.count(SalesOrder.sales_order_id))) or 0
    avg_risk = db.scalar(select(func.avg(RiskAssessment.overall_risk))) or 0.0
    high_count = db.scalar(select(func.count(RiskAssessment.risk_id)).where(RiskAssessment.risk_level.in_(["High", "Critical"]))) or 0
    total_rev_risk = db.scalar(select(func.sum(RiskAssessment.revenue_at_risk))) or 0.0
    at_risk_count = db.scalar(select(func.count(RiskAssessment.risk_id)).where(RiskAssessment.revenue_at_risk > 0)) or 0
    avg_revenue_at_risk = round(total_rev_risk / at_risk_count, 2) if at_risk_count else None

    # Save to DuckDB Analytical Cache
    set_cached_dashboard_summary_in_duckdb(total_so, avg_risk, high_count, total_rev_risk)

    return {
        "total_products": db.scalar(select(func.count(Product.product_id))),
        "total_materials": db.scalar(select(func.count(Material.material_id))),
        "total_suppliers": db.scalar(select(func.count(Supplier.supplier_id))),
        "active_suppliers": db.scalar(select(func.count(Supplier.supplier_id)).where(Supplier.status == "Active")),
        "total_sales_orders": total_so,
        "pending_sales_orders": db.scalar(select(func.count(SalesOrder.sales_order_id)).where(SalesOrder.status == "Pending")),
        "total_purchase_orders": db.scalar(select(func.count(PurchaseOrder.purchase_order_id))),
        "critical_customer_orders": db.scalar(select(func.count(RiskAssessment.risk_id)).where(RiskAssessment.risk_level == "Critical")),
        "high_risk_customer_orders": high_count,
        "critical_risks": db.scalar(select(func.count(RiskAssessment.risk_id)).where(RiskAssessment.risk_level == "Critical")),
        "high_risks": high_count,
        "unread_notifications": db.scalar(select(func.count(Notification.notification_id)).where(Notification.status == "Unread")),
        # Average revenue at risk per high-risk sales order (not the raw sum)
        "revenue_at_risk": avg_revenue_at_risk,
    }


@router.get("/kpis")
def dashboard_kpis(db: Session = Depends(get_db), _=Depends(get_current_user)):
    """
    Executive KPI scorecard — merges the OTIF/trust/stockout/risk-distribution engine
    (app.services.analytics.kpi_analytics_engine) with procurement value, lead time,
    inventory health, and supplier reliability counts.
    """
    from app.services.analytics.kpi_analytics_engine import calculate_executive_kpis

    kpis = calculate_executive_kpis(db)

    total_po_value = db.scalar(select(func.sum(PurchaseOrderItem.total_price))) or 0
    # Subtracting two Postgres `date` columns already yields the day-count
    # difference as an integer, so no EXTRACT() is needed (and EXTRACT on an
    # integer is invalid syntax in Postgres — that was throwing a 500 here).
    avg_lead_time = db.scalar(select(func.avg(
        PurchaseOrder.expected_delivery_date - PurchaseOrder.order_date
    ))) or 0

    critical_stock = db.scalar(select(func.count(Inventory.inventory_id)).where(Inventory.inventory_status == "Critical Stock")) or 0
    low_stock = db.scalar(select(func.count(Inventory.inventory_id)).where(Inventory.inventory_status == "Low Stock")) or 0
    total_inventory = db.scalar(select(func.count(Inventory.inventory_id))) or 0

    dist = kpis.get("risk_distribution", {})
    total_assessed = sum(dist.values()) if dist else 0
    avg_risk = db.scalar(select(func.avg(RiskAssessment.overall_risk))) or 0
    # Same fix as /summary: average across every order that actually carries
    # revenue at risk, not just High/Critical-labeled ones — total_revenue_at_risk
    # is already summed across all orders, so dividing by high_risk_count alone
    # was a scope mismatch.
    at_risk_count = db.scalar(select(func.count(RiskAssessment.risk_id)).where(RiskAssessment.revenue_at_risk > 0)) or 0
    avg_revenue_at_risk = round(kpis["total_revenue_at_risk"] / at_risk_count, 2) if at_risk_count else None

    kpis.update({
        # Aliases the Dashboard KPI cards read directly
        "average_risk_score": round(float(avg_risk), 2),
        "avg_revenue_at_risk": avg_revenue_at_risk,
        "total_assessed_orders": total_assessed,

        "total_procurement_value": round(float(total_po_value), 2),
        "average_lead_time_days": round(float(avg_lead_time), 1),
        "inventory_health": {
            "critical": critical_stock,
            "low": low_stock,
            "normal": total_inventory - critical_stock - low_stock,
            "total": total_inventory,
        },
        "supplier_reliability": {
            "active": db.scalar(select(func.count(Supplier.supplier_id)).where(Supplier.status == "Active")),
            "suspended": db.scalar(select(func.count(Supplier.supplier_id)).where(Supplier.status == "Suspended")),
        },
    })
    return kpis


@router.get("/charts")
def dashboard_charts(db: Session = Depends(get_db), _=Depends(get_current_user)):
    risk_dist = db.execute(
        select(RiskAssessment.risk_level, func.count(RiskAssessment.risk_id))
        .group_by(RiskAssessment.risk_level)
    ).all()
    
    inv_status = db.execute(
        select(Inventory.inventory_status, func.count(Inventory.inventory_id))
        .group_by(Inventory.inventory_status)
    ).all()
    
    so_status = db.execute(
        select(SalesOrder.status, func.count(SalesOrder.sales_order_id))
        .group_by(SalesOrder.status)
    ).all()
    
    po_status = db.execute(
        select(PurchaseOrder.status, func.count(PurchaseOrder.purchase_order_id))
        .group_by(PurchaseOrder.status)
    ).all()
    
    prod_cat = db.execute(
        select(Product.category, func.count(Product.product_id))
        .group_by(Product.category)
    ).all()

    return {
        "risk_distribution": {level: count for level, count in risk_dist},
        "inventory_status": {status: count for status, count in inv_status},
        "sales_order_status": {status: count for status, count in so_status},
        "purchase_order_status": {status: count for status, count in po_status},
        "products_by_category": {cat: count for cat, count in prod_cat},
    }


@router.get("/activity")
def dashboard_activity(db: Session = Depends(get_db), _=Depends(get_current_user)):
    recent_notifs = db.scalars(
        select(Notification)
        .order_by(Notification.notification_date.desc())
        .limit(20)
    ).all()
    
    return [
        {
            "notification_id": n.notification_id,
            "message": n.message,
            "date": str(n.notification_date),
            "status": n.status,
            "purchase_order_id": n.purchase_order_id,
        }
        for n in recent_notifs
    ]


@router.get("/recent-orders")
def dashboard_recent_orders(db: Session = Depends(get_db), _=Depends(get_current_user)):
    recent_so = db.scalars(select(SalesOrder).order_by(SalesOrder.order_date.desc()).limit(10)).all()
    recent_po = db.scalars(select(PurchaseOrder).order_by(PurchaseOrder.order_date.desc()).limit(10)).all()
    
    return {
        "recent_sales_orders": [
            {
                "sales_order_id": so.sales_order_id,
                "customer_name": so.customer_name,
                "product_name": so.product_name,
                "quantity": so.order_quantity,
                "status": so.status,
                "date": str(so.order_date),
            }
            for so in recent_so
        ],
        "recent_purchase_orders": [
            {
                "purchase_order_id": po.purchase_order_id,
                "supplier_name": po.supplier_name,
                "status": po.status,
                "date": str(po.order_date),
                "expected_delivery": str(po.expected_delivery_date),
            }
            for po in recent_po
        ],
    }


@router.get("/recent-risks")
def dashboard_recent_risks(db: Session = Depends(get_db), _=Depends(get_current_user)):
    recent = db.scalars(select(RiskAssessment).order_by(RiskAssessment.assessment_date.desc()).limit(10)).all()
    
    return [
        {
            "risk_id": r.risk_id,
            "purchase_order_id": r.purchase_order_id,
            "overall_risk": float(r.overall_risk),
            "risk_level": r.risk_level,
            "recommendation": r.recommendation,
            "date": str(r.assessment_date),
        }
        for r in recent
    ]



