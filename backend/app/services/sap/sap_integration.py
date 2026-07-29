# ==============================================================================
# MRIP - SAP Integration Service
# Purpose: Takes raw JSON data (like what your LLM extracts from SAP)
#          and safely saves it into our database.
# ==============================================================================

from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import List, Dict, Any

from app.models import Product, Material, Supplier, SalesOrder, PurchaseOrder


def sync_materials_from_json(db: Session, data_list: List[Dict[str, Any]]):
    """
    Takes a list of dictionaries (raw data) and saves them as Materials in the database.
    It checks if the material exists first so it doesn't create duplicates.
    """
    number_of_items_saved = 0
    for item in data_list:
        material_id = item.get("material_id")
        if material_id is None:
            continue
        
        existing_material = db.scalar(select(Material).where(Material.material_id == material_id))
        if existing_material:
            for key, value in item.items():
                if hasattr(existing_material, key) and value is not None:
                    setattr(existing_material, key, value)
        else:
            new_material = Material(
                material_id=material_id,
                material_name=item.get("material_name", "Unknown"),
                category=item.get("category", "Uncategorized"),
                unit=item.get("unit", "EA"),
                unit_cost=item.get("unit_cost", 0.0),
                reorder_level=item.get("reorder_level", 0),
                safety_stock=item.get("safety_stock", 0),
            )
            db.add(new_material)
        number_of_items_saved += 1
    db.commit()
    return number_of_items_saved


def sync_suppliers_from_json(db: Session, data_list: List[Dict[str, Any]]):
    """
    Takes a list of dictionaries (raw data) and saves them as Suppliers in the database.
    Updates existing ones and inserts new ones.
    """
    number_of_items_saved = 0
    for item in data_list:
        supplier_id = item.get("supplier_id")
        if supplier_id is None:
            continue
        
        existing_supplier = db.scalar(select(Supplier).where(Supplier.supplier_id == supplier_id))
        if existing_supplier:
            for key, value in item.items():
                if hasattr(existing_supplier, key) and value is not None:
                    setattr(existing_supplier, key, value)
        else:
            new_supplier = Supplier(
                supplier_id=supplier_id,
                supplier_name=item.get("supplier_name", "Unknown"),
                email=item.get("email"),
                phone_number=item.get("phone_number"),
                city=item.get("city"),
                state=item.get("state"),
                country=item.get("country", "India"),
                status=item.get("status", "Active"),
            )
            db.add(new_supplier)
        number_of_items_saved += 1
    db.commit()
    return number_of_items_saved
