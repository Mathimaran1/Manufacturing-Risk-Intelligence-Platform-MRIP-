# ─────────────────────────────────────────────────────────────────
# MRIP - CSV Data Loader Module
# Purpose: Loads CSV files into the PostgreSQL database with normalized realistic pricing
# ─────────────────────────────────────────────────────────────────

import csv
import os
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.database import SessionLocal
from app.models import (
    Product, Material, BOM, Inventory, Supplier,
    SupplierMaterial, SalesOrder, PurchaseOrder,
    PurchaseOrderItem, RiskAssessment, Notification,
)

DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "data"))

REALISTIC_PRICES = {
    "Rice Cooker": 45.00,
    "Electric Kettle": 25.00,
    "Mixer Grinder": 55.00,
    "Induction Cooktop": 60.00,
    "Microwave Oven": 120.00,
    "Water Purifier": 140.00,
    "Air Conditioner": 450.00,
    "Refrigerator": 480.00,
    "Washing Machine": 380.00,
    "Vacuum Cleaner": 95.00,
    "LED Bulb": 8.00,
    "Tube Light": 12.00,
    "Ceiling Fan": 65.00,
    "Exhaust Fan": 45.00,
    "Extension Board": 18.00,
    "Electric Switch": 5.00,
    "Electric Socket": 6.00,
    "Circuit Breaker": 35.00,
    "Voltage Stabilizer": 50.00,
    "Power Strip": 22.00,
    "LED Monitor": 160.00,
    "Desktop Computer": 650.00,
    "Laptop Battery": 55.00,
    "Wireless Mouse": 25.00,
    "Computer Keyboard": 35.00,
    "SSD Drive": 75.00,
    "RAM Module": 60.00,
    "Graphics Card": 320.00,
    "CPU Cooler": 40.00,
    "Power Supply Unit": 85.00,
    "Wi-Fi Router": 55.00,
    "Network Switch": 120.00,
    "Network Hub": 80.00,
    "Access Point": 95.00,
    "Network Cable": 15.00,
    "Patch Panel": 45.00,
    "Network Rack": 220.00,
    "Modem": 60.00,
    "Firewall Appliance": 350.00,
    "Network Adapter": 30.00,
    "Smart Desk": 250.00,
    "Smart Executive Desk": 280.00,
    "Desk": 150.00,
    "Executive Mesh Chair": 180.00,
    "Industrial Ergonomic Workstation": 450.00,
    "Server Rack": 550.00,
}


def load_csv(filename: str) -> list[dict]:
    """Read a CSV file and return a list of dicts."""
    filepath = os.path.join(DATA_DIR, filename)
    if not os.path.exists(filepath):
        return []
    with open(filepath, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def seed_products(db: Session):
    for row in load_csv("products.csv"):
        if not db.scalar(select(Product).where(Product.product_id == row["ProductID"])):
            pname = row["ProductName"]
            raw_price = float(row["UnitPrice"])
            if pname in REALISTIC_PRICES:
                final_price = REALISTIC_PRICES[pname]
            elif raw_price > 1000 and "Desk" not in pname and "Server" not in pname:
                final_price = round(raw_price / 100.0, 2)
            else:
                final_price = raw_price

            db.add(Product(
                product_id=row["ProductID"],
                product_name=pname,
                category=row["Category"],
                unit_price=final_price,
            ))
    db.commit()
    print("  Products loaded with realistic prices.")


def seed_materials(db: Session):
    for row in load_csv("materials.csv"):
        if not db.scalar(select(Material).where(Material.material_id == row["MaterialID"])):
            raw_cost = float(row["UnitCost"])
            final_cost = round(raw_cost / 100.0, 2) if raw_cost > 500 else raw_cost

            db.add(Material(
                material_id=row["MaterialID"],
                material_name=row["MaterialName"],
                category=row["Category"],
                unit=row["Unit"],
                unit_cost=final_cost,
                reorder_level=int(row["ReorderLevel"]),
                safety_stock=int(row["SafetyStock"]),
            ))
    db.commit()
    print("  Materials loaded.")


def seed_bom(db: Session):
    for row in load_csv("bom.csv"):
        if not db.scalar(select(BOM).where(BOM.bom_id == row["BOMID"])):
            db.add(BOM(
                bom_id=row["BOMID"],
                product_id=row["ProductID"],
                material_id=row["MaterialID"],
                quantity_required=float(row["QuantityRequired"]),
                product_name=row.get("ProductName", ""),
                material_name=row.get("MaterialName", ""),
            ))
    db.commit()
    print("  BOM loaded.")


def seed_inventory(db: Session):
    for row in load_csv("inventory.csv"):
        if not db.scalar(select(Inventory).where(Inventory.inventory_id == row["InventoryID"])):
            db.add(Inventory(
                inventory_id=row["InventoryID"],
                material_id=row["MaterialID"],
                material_name=row["MaterialName"],
                current_stock=int(row["CurrentStock"]),
                reserved_stock=int(row["ReservedStock"]),
                available_stock=int(row["AvailableStock"]),
                inventory_status=row["InventoryStatus"],
            ))
    db.commit()
    print("  Inventory loaded.")


def seed_suppliers(db: Session):
    for row in load_csv("suppliers.csv"):
        if not db.scalar(select(Supplier).where(Supplier.supplier_id == row["SupplierID"])):
            db.add(Supplier(
                supplier_id=row["SupplierID"],
                supplier_name=row["SupplierName"],
                contact_person=row.get("ContactPerson", ""),
                email=row.get("Email", ""),
                phone=row.get("Phone", ""),
                city=row.get("City", ""),
                country=row.get("Country", ""),
                trust_score=float(row.get("TrustScore", 100.0)),
                total_orders=int(row.get("TotalOrders", 0)),
                completed_orders=int(row.get("CompletedOrders", 0)),
                rejected_orders=int(row.get("RejectedOrders", 0)),
                counter_proposals=int(row.get("CounterProposals", 0)),
                status=row.get("Status", "Active"),
            ))
    db.commit()
    print("  Suppliers loaded.")


def seed_supplier_materials(db: Session):
    for row in load_csv("supplier_materials.csv"):
        if not db.scalar(select(SupplierMaterial).where(SupplierMaterial.supplier_material_id == row["SupplierMaterialID"])):
            raw_price = float(row["UnitPrice"])
            final_price = round(raw_price / 100.0, 2) if raw_price > 500 else raw_price

            db.add(SupplierMaterial(
                supplier_material_id=row["SupplierMaterialID"],
                supplier_id=row["SupplierID"],
                material_id=row["MaterialID"],
                supplier_name=row.get("SupplierName", ""),
                material_name=row.get("MaterialName", ""),
                unit_price=final_price,
                lead_time=int(row["LeadTime"]),
                maximum_capacity=int(row.get("MaximumCapacity", 1000)),
            ))
    db.commit()
    print("  Supplier Materials loaded.")


def seed_all():
    db = SessionLocal()
    try:
        print("Seeding database from CSV files...")
        seed_products(db)
        seed_materials(db)
        seed_bom(db)
        seed_inventory(db)
        seed_suppliers(db)
        seed_supplier_materials(db)
        print("All CSV data seeded successfully!")
    finally:
        db.close()


if __name__ == "__main__":
    seed_all()
