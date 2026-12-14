"""Pydantic schemas for Bill of Materials (BOM) and MRP planning."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.common import ORMBaseModel


class BOMItemCreate(BaseModel):
    raw_material_id: int
    quantity_per_unit: float = Field(gt=0)
    scrap_allowance_pct: float = Field(default=2.0, ge=0.0, le=50.0)
    unit: str = "kg"


class BOMItemOut(ORMBaseModel):
    id: int
    raw_material_id: int
    quantity_per_unit: float
    scrap_allowance_pct: float
    unit: str
    material_sku: Optional[str] = None
    material_name: Optional[str] = None
    unit_cost: Optional[float] = None


class BOMCreate(BaseModel):
    product_id: int
    version: str = Field(default="v1.0", min_length=1, max_length=24)
    is_active: bool = True
    yield_pct: float = Field(default=98.0, gt=0.0, le=100.0)
    notes: Optional[str] = None
    items: List[BOMItemCreate] = Field(min_length=1)


class BOMUpdate(BaseModel):
    is_active: Optional[bool] = None
    yield_pct: Optional[float] = Field(default=None, gt=0.0, le=100.0)
    notes: Optional[str] = None


class BOMOut(ORMBaseModel):
    id: int
    product_id: int
    product_sku: Optional[str] = None
    product_name: Optional[str] = None
    version: str
    is_active: bool
    yield_pct: float
    notes: Optional[str] = None
    created_at: datetime
    items: List[BOMItemOut] = []


class MRPRunRequest(BaseModel):
    factory_id: Optional[int] = None
    horizon_days: int = Field(default=14, ge=1, le=180)


class MRPRecommendationOut(ORMBaseModel):
    id: int
    mrp_run_id: int
    raw_material_id: int
    material_sku: Optional[str] = None
    material_name: Optional[str] = None
    unit: Optional[str] = None
    gross_requirement: float
    available_stock: float
    on_order_qty: float
    net_shortage: float
    suggested_order_qty: float
    recommended_supplier_id: Optional[int] = None
    supplier_name: Optional[str] = None
    estimated_cost: float
    status: str
    purchase_order_id: Optional[int] = None


class MRPRunOut(ORMBaseModel):
    id: int
    run_code: str
    factory_id: Optional[int] = None
    horizon_days: int
    status: str
    orders_analyzed: int
    total_shortages: int
    estimated_procurement_cost: float
    created_by: str
    created_at: datetime
    recommendations: List[MRPRecommendationOut] = []


class ConvertMRPToPORequest(BaseModel):
    warehouse_id: int
    supplier_id: Optional[int] = None
    notes: Optional[str] = None
