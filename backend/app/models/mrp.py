"""Bill of Materials (BOM) and Material Requirements Planning (MRP) ORM models."""

from datetime import datetime
from typing import List, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, utcnow


class BillOfMaterials(Base, TimestampMixin):
    """Product recipe defining raw material components per finished unit."""

    __tablename__ = "bills_of_materials"
    __table_args__ = (Index("ix_bom_product_version", "product_id", "version", unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[str] = mapped_column(String(24), default="v1.0", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    yield_pct: Mapped[float] = mapped_column(Float, default=98.0, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    product = relationship("Product")
    items: Mapped[List["BOMItem"]] = relationship(
        "BOMItem", back_populates="bom", cascade="all, delete-orphan"
    )


class BOMItem(Base):
    """Single raw material component line inside a Bill of Materials."""

    __tablename__ = "bom_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    bom_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("bills_of_materials.id", ondelete="CASCADE"), nullable=False, index=True
    )
    raw_material_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("raw_materials.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity_per_unit: Mapped[float] = mapped_column(Float, nullable=False)
    scrap_allowance_pct: Mapped[float] = mapped_column(Float, default=2.0, nullable=False)
    unit: Mapped[str] = mapped_column(String(24), default="kg", nullable=False)

    bom: Mapped[BillOfMaterials] = relationship("BillOfMaterials", back_populates="items")
    raw_material = relationship("RawMaterial")


class MRPRun(Base):
    """Execution snapshot of an MRP net-requirements explosion run."""

    __tablename__ = "mrp_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    run_code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    factory_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("factories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    horizon_days: Mapped[int] = mapped_column(Integer, default=14, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    orders_analyzed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_shortages: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_procurement_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_by: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    recommendations: Mapped[List["MRPRecommendation"]] = relationship(
        "MRPRecommendation", back_populates="mrp_run", cascade="all, delete-orphan"
    )


class MRPRecommendation(Base):
    """Material shortage calculation and procurement recommendation produced by an MRP run."""

    __tablename__ = "mrp_recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    mrp_run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("mrp_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    raw_material_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("raw_materials.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    gross_requirement: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    available_stock: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    on_order_qty: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    net_shortage: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    suggested_order_qty: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    recommended_supplier_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True
    )
    estimated_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)  # open, po_created, covered
    purchase_order_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("purchase_orders.id", ondelete="SET NULL"), nullable=True
    )

    mrp_run: Mapped[MRPRun] = relationship("MRPRun", back_populates="recommendations")
    raw_material = relationship("RawMaterial")
    recommended_supplier = relationship("Supplier")
