from datetime import datetime, timezone
from sqlalchemy import String, Text, Integer, Float, Boolean, ForeignKey, DateTime, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base


def utcnow():
    return datetime.now(timezone.utc)


class Tenant(Base):
    __tablename__ = 'tenants'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class User(Base):
    __tablename__ = 'users'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str | None] = mapped_column(String(36), ForeignKey('tenants.id'), index=True)
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(24))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LoginSession(Base):
    __tablename__ = 'login_sessions'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey('users.id'), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)


class Audit(Base):
    __tablename__ = 'audit_logs'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str | None] = mapped_column(String(36), index=True)
    actor_id: Mapped[str] = mapped_column(String(36))
    action: Mapped[str] = mapped_column(String(100))
    detail: Mapped[str] = mapped_column(Text, default='')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Ingredient(Base):
    __tablename__ = 'ingredients'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    name: Mapped[str] = mapped_column(String(120))
    unit: Mapped[str] = mapped_column(String(16))
    stock: Mapped[float] = mapped_column(Float, default=0)
    min_stock: Mapped[float] = mapped_column(Float, default=0)
    cost_per_unit: Mapped[int] = mapped_column(Integer, default=0)
    __table_args__ = (UniqueConstraint('tenant_id', 'name', name='uq_ingredient_name_per_tenant'),)


class Product(Base):
    __tablename__ = 'products'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    name: Mapped[str] = mapped_column(String(120))
    sku: Mapped[str] = mapped_column(String(60))
    price: Mapped[int] = mapped_column(Integer, default=0)
    stock: Mapped[float] = mapped_column(Float, default=0)
    shelf_life_days: Mapped[int] = mapped_column(Integer, default=3)
    __table_args__ = (UniqueConstraint('tenant_id', 'sku', name='uq_product_sku_per_tenant'),)


class RecipeLine(Base):
    __tablename__ = 'recipe_lines'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    product_id: Mapped[str] = mapped_column(String(36), ForeignKey('products.id'))
    ingredient_id: Mapped[str] = mapped_column(String(36), ForeignKey('ingredients.id'))
    qty_per_product: Mapped[float] = mapped_column(Float)
    __table_args__ = (UniqueConstraint('tenant_id', 'product_id', 'ingredient_id', name='uq_recipe_ingredient'),)


class StockMovement(Base):
    __tablename__ = 'stock_movements'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    item_id: Mapped[str] = mapped_column(String(36))
    delta: Mapped[float] = mapped_column(Float)
    reason: Mapped[str] = mapped_column(String(100))
    actor_id: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Batch(Base):
    __tablename__ = 'batches'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    product_id: Mapped[str] = mapped_column(String(36), ForeignKey('products.id'))
    qty: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default='planned')
    lot_code: Mapped[str] = mapped_column(String(80))
    cost_total: Mapped[int] = mapped_column(Integer, default=0)
    expiry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint('tenant_id', 'lot_code', name='uq_batch_lot_per_tenant'),)


class Customer(Base):
    __tablename__ = 'customers'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(30), default='')
    address: Mapped[str] = mapped_column(String(220), default='')
    customer_type: Mapped[str] = mapped_column(String(20), default='person')


class Order(Base):
    __tablename__ = 'orders'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    customer_id: Mapped[str] = mapped_column(String(36), ForeignKey('customers.id'))
    product_id: Mapped[str] = mapped_column(String(36), ForeignKey('products.id'))
    qty: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default='new')
    requested_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Delivery(Base):
    __tablename__ = 'deliveries'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    order_id: Mapped[str] = mapped_column(String(36), ForeignKey('orders.id'))
    driver_name: Mapped[str] = mapped_column(String(100), default='')
    address: Mapped[str] = mapped_column(String(220))
    status: Mapped[str] = mapped_column(String(20), default='planned')
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint('tenant_id', 'order_id', name='uq_delivery_order'),)


class Payment(Base):
    __tablename__ = 'payments'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    order_id: Mapped[str] = mapped_column(String(36), ForeignKey('orders.id'))
    amount: Mapped[int] = mapped_column(Integer)
    method: Mapped[str] = mapped_column(String(20))
    actor_id: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ReturnRecord(Base):
    __tablename__ = 'returns'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    order_id: Mapped[str] = mapped_column(String(36), ForeignKey('orders.id'))
    qty: Mapped[int] = mapped_column(Integer)
    amount: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Attendance(Base):
    __tablename__ = 'attendance'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey('users.id'))
    work_date: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20))
    __table_args__ = (UniqueConstraint('tenant_id', 'user_id', 'work_date', name='uq_attendance'),)


class QualityCheck(Base):
    __tablename__ = 'quality_checks'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    batch_id: Mapped[str] = mapped_column(String(36), ForeignKey('batches.id'))
    status: Mapped[str] = mapped_column(String(20))
    note: Mapped[str] = mapped_column(String(220), default='')
    actor_id: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Expense(Base):
    __tablename__ = 'expenses'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    category: Mapped[str] = mapped_column(String(32))
    amount: Mapped[int] = mapped_column(Integer)
    method: Mapped[str] = mapped_column(String(20), default='cash')
    note: Mapped[str] = mapped_column(String(240), default='')
    spent_on: Mapped[str] = mapped_column(String(10))
    actor_id: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class StaffTask(Base):
    __tablename__ = 'staff_tasks'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    assignee_id: Mapped[str] = mapped_column(String(36), ForeignKey('users.id'))
    title: Mapped[str] = mapped_column(String(180))
    note: Mapped[str] = mapped_column(String(320), default='')
    status: Mapped[str] = mapped_column(String(20), default='open')
    due_on: Mapped[str | None] = mapped_column(String(10))
    created_by: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SalarySetting(Base):
    __tablename__ = 'salary_settings'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey('users.id'))
    monthly_amount: Mapped[int] = mapped_column(Integer, default=0)
    __table_args__ = (UniqueConstraint('tenant_id','user_id',name='uq_salary_by_employee'),)


class SalaryPayment(Base):
    __tablename__ = 'salary_payments'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey('users.id'))
    period: Mapped[str] = mapped_column(String(7))
    amount: Mapped[int] = mapped_column(Integer)
    method: Mapped[str] = mapped_column(String(20), default='cash')
    note: Mapped[str] = mapped_column(String(200), default='')
    created_by: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Camera(Base):
    """Camera inventory only; no credentials or footage stored in QANDOLAT PRO."""
    __tablename__ = 'cameras'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    name: Mapped[str] = mapped_column(String(100))
    brand: Mapped[str] = mapped_column(String(60), default='other')
    model: Mapped[str] = mapped_column(String(100), default='')
    location: Mapped[str] = mapped_column(String(150), default='')
    protocol: Mapped[str] = mapped_column(String(20), default='onvif')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Refund(Base):
    """Cash/card/transfer paid back to customer against an accepted return."""
    __tablename__ = 'refunds'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    order_id: Mapped[str] = mapped_column(String(36), ForeignKey('orders.id'))
    amount: Mapped[int] = mapped_column(Integer)
    method: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str] = mapped_column(String(200))
    actor_id: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

# 1.3: additive tables; no existing table is dropped or rewritten.
class ShopDispatch(Base):
    __tablename__='shop_dispatches'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    customer_id:Mapped[str]=mapped_column(String(36),ForeignKey('customers.id'))
    product_id:Mapped[str]=mapped_column(String(36),ForeignKey('products.id'))
    driver_id:Mapped[str|None]=mapped_column(String(36),ForeignKey('users.id'),nullable=True)
    qty:Mapped[int]=mapped_column(Integer)
    unit_price:Mapped[int]=mapped_column(Integer)
    sold_qty:Mapped[int]=mapped_column(Integer,default=0)
    returned_qty:Mapped[int]=mapped_column(Integer,default=0)
    paid:Mapped[int]=mapped_column(Integer,default=0)
    due_on:Mapped[str|None]=mapped_column(String(10))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)

class DispatchEvent(Base):
    __tablename__='dispatch_events'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    dispatch_id:Mapped[str]=mapped_column(String(36),ForeignKey('shop_dispatches.id'))
    kind:Mapped[str]=mapped_column(String(20))
    qty:Mapped[int]=mapped_column(Integer,default=0)
    amount:Mapped[int]=mapped_column(Integer,default=0)
    note:Mapped[str]=mapped_column(String(200),default='')
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)

class CashShift(Base):
    __tablename__='cash_shifts'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    cashier_id:Mapped[str]=mapped_column(String(36),ForeignKey('users.id'))
    opened_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)
    closed_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
    opening_cash:Mapped[int]=mapped_column(Integer,default=0)
    closing_cash:Mapped[int|None]=mapped_column(Integer)
    expected_cash:Mapped[int|None]=mapped_column(Integer)
    note:Mapped[str]=mapped_column(String(200),default='')

class ShiftCashEvent(Base):
    __tablename__='shift_cash_events'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    shift_id:Mapped[str]=mapped_column(String(36),ForeignKey('cash_shifts.id'))
    amount:Mapped[int]=mapped_column(Integer)
    source:Mapped[str]=mapped_column(String(24))
    source_id:Mapped[str]=mapped_column(String(36),default='')
    actor_id:Mapped[str]=mapped_column(String(36))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)

class DebtSchedule(Base):
    __tablename__='debt_schedules'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    order_id:Mapped[str]=mapped_column(String(36),ForeignKey('orders.id'))
    due_on:Mapped[str]=mapped_column(String(10))
    amount:Mapped[int]=mapped_column(Integer)
    note:Mapped[str]=mapped_column(String(200),default='')

class Waste(Base):
    __tablename__='waste_records'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    product_id:Mapped[str]=mapped_column(String(36),ForeignKey('products.id'))
    qty:Mapped[int]=mapped_column(Integer)
    estimated_loss:Mapped[int]=mapped_column(Integer,default=0)
    reason:Mapped[str]=mapped_column(String(180))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)

class Supplier(Base):
    __tablename__='suppliers'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    name:Mapped[str]=mapped_column(String(120))
    phone:Mapped[str]=mapped_column(String(40),default='')

class SupplierTransaction(Base):
    __tablename__='supplier_transactions'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    supplier_id:Mapped[str]=mapped_column(String(36),ForeignKey('suppliers.id'))
    kind:Mapped[str]=mapped_column(String(10))
    amount:Mapped[int]=mapped_column(Integer)
    note:Mapped[str]=mapped_column(String(180),default='')
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)

class Piecework(Base):
    __tablename__='piecework'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    staff_id:Mapped[str]=mapped_column(String(36),ForeignKey('users.id'))
    product_id:Mapped[str]=mapped_column(String(36),ForeignKey('products.id'))
    qty:Mapped[int]=mapped_column(Integer)
    rate:Mapped[int]=mapped_column(Integer)
    work_date:Mapped[str]=mapped_column(String(10))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)

# 1.4 additive operational data; no changes to historic 1.3 tables.
class ProductionStage(Base):
    __tablename__='production_stages14'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    batch_id:Mapped[str]=mapped_column(String(36),ForeignKey('batches.id'),index=True)
    stage:Mapped[str]=mapped_column(String(24))
    note:Mapped[str]=mapped_column(String(220),default='')
    actor_id:Mapped[str]=mapped_column(String(36),ForeignKey('users.id'))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)

class RecipeVersion(Base):
    __tablename__='recipe_versions14'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    product_id:Mapped[str]=mapped_column(String(36),ForeignKey('products.id'),index=True)
    version:Mapped[int]=mapped_column(Integer)
    snapshot:Mapped[str]=mapped_column(Text)
    actor_id:Mapped[str]=mapped_column(String(36),ForeignKey('users.id'))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)
    __table_args__=(UniqueConstraint('tenant_id','product_id','version',name='uq_recipe_version14'),)

class InventoryCount(Base):
    __tablename__='inventory_counts14'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    ingredient_id:Mapped[str]=mapped_column(String(36),ForeignKey('ingredients.id'))
    expected:Mapped[float]=mapped_column(Float)
    counted:Mapped[float]=mapped_column(Float)
    status:Mapped[str]=mapped_column(String(20),default='pending')
    reason:Mapped[str]=mapped_column(String(220),default='')
    actor_id:Mapped[str]=mapped_column(String(36),ForeignKey('users.id'))
    approved_by:Mapped[str|None]=mapped_column(String(36),ForeignKey('users.id'))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)

class PackagingCost(Base):
    __tablename__='packaging_costs14'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    product_id:Mapped[str]=mapped_column(String(36),ForeignKey('products.id'),index=True)
    label:Mapped[str]=mapped_column(String(100))
    cost_per_unit:Mapped[int]=mapped_column(Integer)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)

class HygieneLog(Base):
    __tablename__='hygiene_logs14'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    area:Mapped[str]=mapped_column(String(120))
    check_type:Mapped[str]=mapped_column(String(40))
    result:Mapped[str]=mapped_column(String(20))
    note:Mapped[str]=mapped_column(String(240),default='')
    actor_id:Mapped[str]=mapped_column(String(36),ForeignKey('users.id'))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)

class LotHold(Base):
    __tablename__='lot_holds14'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    batch_id:Mapped[str]=mapped_column(String(36),ForeignKey('batches.id'),index=True)
    reason:Mapped[str]=mapped_column(String(220))
    active:Mapped[bool]=mapped_column(Boolean,default=True)
    actor_id:Mapped[str]=mapped_column(String(36),ForeignKey('users.id'))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)

class PortalGrant(Base):
    __tablename__='shop_portal_grants14'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    customer_id:Mapped[str]=mapped_column(String(36),ForeignKey('customers.id'),index=True)
    token_hash:Mapped[str]=mapped_column(String(64),unique=True)
    active:Mapped[bool]=mapped_column(Boolean,default=True)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)

class DriverEvent(Base):
    __tablename__='driver_events14'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    dispatch_id:Mapped[str]=mapped_column(String(36),ForeignKey('shop_dispatches.id'),index=True)
    courier_id:Mapped[str]=mapped_column(String(36),ForeignKey('users.id'))
    kind:Mapped[str]=mapped_column(String(20))
    note:Mapped[str]=mapped_column(String(220),default='')
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)

class BackupVerification(Base):
    __tablename__='backup_checks14'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    timestamp:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)
    backup_label:Mapped[str]=mapped_column(String(200))
    restored_to_test:Mapped[bool]=mapped_column(Boolean,default=False)
    result:Mapped[str]=mapped_column(String(30))
    detail:Mapped[str]=mapped_column(String(200),default='')

# 1.5 additive schema, no alteration of financial history.
class CakeStudioOrder(Base):
    __tablename__='cake_studio_orders15'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    order_id:Mapped[str]=mapped_column(String(36),ForeignKey('orders.id'),unique=True)
    cake_weight_kg:Mapped[float]=mapped_column(Float)
    design_note:Mapped[str]=mapped_column(String(500),default='')
    inscription:Mapped[str]=mapped_column(String(120),default='')
    design_reference:Mapped[str]=mapped_column(String(300),default='')
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)

class ManufacturingTask(Base):
    __tablename__='manufacturing_tasks15'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    batch_id:Mapped[str]=mapped_column(String(36),ForeignKey('batches.id'))
    assignee_id:Mapped[str|None]=mapped_column(String(36),ForeignKey('users.id'))
    note:Mapped[str]=mapped_column(String(240),default='')
    due_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
    status:Mapped[str]=mapped_column(String(24),default='open')
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)

class PartnerOrderRequest(Base):
    __tablename__='partner_requests15'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    customer_id:Mapped[str]=mapped_column(String(36),ForeignKey('customers.id'))
    product_id:Mapped[str]=mapped_column(String(36),ForeignKey('products.id'))
    qty:Mapped[int]=mapped_column(Integer)
    requested_for:Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
    note:Mapped[str]=mapped_column(String(240),default='')
    status:Mapped[str]=mapped_column(String(20),default='pending')
    order_id:Mapped[str|None]=mapped_column(String(36),ForeignKey('orders.id'))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)

class DriverRoute(Base):
    __tablename__='driver_routes15'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    driver_id:Mapped[str]=mapped_column(String(36),ForeignKey('users.id'))
    dispatch_id:Mapped[str]=mapped_column(String(36),ForeignKey('shop_dispatches.id'))
    sequence:Mapped[int]=mapped_column(Integer)
    note:Mapped[str]=mapped_column(String(240),default='')
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)
    __table_args__=(UniqueConstraint('tenant_id','dispatch_id',name='uq_route_dispatch15'),)

class QualityGate(Base):
    __tablename__='quality_gates15'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    batch_id:Mapped[str]=mapped_column(String(36),ForeignKey('batches.id'))
    result:Mapped[str]=mapped_column(String(24))
    reason:Mapped[str]=mapped_column(String(240),default='')
    actor_id:Mapped[str]=mapped_column(String(36),ForeignKey('users.id'))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)

class BillingPlan(Base):
    __tablename__='billing_plans15'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    code:Mapped[str]=mapped_column(String(40),unique=True)
    monthly_price:Mapped[int]=mapped_column(Integer)
    max_users:Mapped[int]=mapped_column(Integer)
    active:Mapped[bool]=mapped_column(Boolean,default=True)

class TenantSubscription(Base):
    __tablename__='tenant_subscriptions15'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),ForeignKey('tenants.id'),unique=True)
    plan_id:Mapped[str]=mapped_column(String(36),ForeignKey('billing_plans15.id'))
    expires_on:Mapped[str]=mapped_column(String(10))
    status:Mapped[str]=mapped_column(String(20),default='trial')
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utcnow)
