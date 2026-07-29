# ==============================================================================
# MRIP - Notifications Router
# Purpose: System Alerts and Notifications.
# ==============================================================================

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from typing import Optional
from datetime import date, datetime, timedelta
from pydantic import BaseModel

from app.database import get_db
from app.models import Notification, RiskAssessment
from app.schemas.data import NotificationCreate, NotificationUpdate, NotificationResponse, NotificationFilter
from app.services.auth import get_current_user

router = APIRouter()


@router.post("/search", response_model=list[NotificationResponse])
def search_notifications(
    filters: NotificationFilter,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    stmt = select(Notification)

    if filters.status:
        stmt = stmt.where(Notification.status == filters.status)
        
    if filters.today:
        today_start = datetime.combine(date.today(), datetime.min.time())
        today_end = today_start + timedelta(days=1)
        stmt = stmt.where(
            Notification.notification_date >= today_start,
            Notification.notification_date < today_end,
        )
        
    if filters.fromDate:
        stmt = stmt.where(Notification.notification_date >= datetime.combine(filters.fromDate, datetime.min.time()))
    if filters.toDate:
        stmt = stmt.where(Notification.notification_date <= datetime.combine(filters.toDate, datetime.max.time()))
        
    if filters.riskLevel:
        risk_stmt = select(RiskAssessment.risk_id).where(RiskAssessment.risk_level == filters.riskLevel)
        stmt = stmt.where(Notification.risk_id.in_(risk_stmt))

    stmt = stmt.order_by(Notification.notification_date.desc())
    skip = (filters.page - 1) * filters.size
    return db.scalars(stmt.offset(skip).limit(filters.size)).all()


@router.get("/{notificationId}", response_model=NotificationResponse)
def get_notification(notificationId: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    notif = db.scalar(select(Notification).where(Notification.notification_id == notificationId))
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    return notif


@router.post("/", response_model=NotificationResponse, status_code=201)
def create_notification(payload: NotificationCreate, db: Session = Depends(get_db), _=Depends(get_current_user)):
    if db.scalar(select(Notification).where(Notification.notification_id == payload.notification_id)):
        raise HTTPException(status_code=400, detail="Notification ID already exists")
        
    notif = Notification(**payload.model_dump())
    db.add(notif)
    db.commit()
    db.refresh(notif)
    return notif


@router.put("/{notificationId}", response_model=NotificationResponse)
def update_notification(notificationId: str, payload: NotificationUpdate, db: Session = Depends(get_db), _=Depends(get_current_user)):
    notif = db.scalar(select(Notification).where(Notification.notification_id == notificationId))
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
        
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(notif, field, value)
        
    db.commit()
    db.refresh(notif)
    return notif


@router.delete("/{notificationId}", status_code=204)
def delete_notification(notificationId: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    notif = db.scalar(select(Notification).where(Notification.notification_id == notificationId))
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
        
    db.delete(notif)
    db.commit()
    return None
