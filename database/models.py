import uuid
from sqlalchemy import Column, Integer, String, Float, ForeignKey, Boolean, DateTime, Date, Numeric, Text, event
from sqlalchemy.orm import relationship
from datetime import datetime
from .connection import Base
import random
import string

# --- الجداول الأساسية المساعدة ---
class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False)
    password = Column(String(256), nullable=False)
    role = Column(String(20), default="staff")
    full_name = Column(String(100))

class Customer(Base):
    __tablename__ = "customers"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    phone = Column(String(20))

class Supplier(Base):
    __tablename__ = "suppliers"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)

class Category(Base):
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True)
    name = Column(String(100))

class Size(Base):
    __tablename__ = "sizes"
    id = Column(Integer, primary_key=True)
    name = Column(String(50))

class Color(Base):
    __tablename__ = "colors"
    id = Column(Integer, primary_key=True)
    name = Column(String(50))

class Status_order(Base):
    __tablename__ = "order_statuses"
    id = Column(Integer, primary_key=True)
    status = Column(String(50))

class Rental_status_choices(Base):
    __tablename__ = "rental_statuses"
    id = Column(Integer, primary_key=True)
    status = Column(String(50))

# --- جداول المخزون ---
class InventoryItem(Base):
    __tablename__ = "inventory_items"
    id          = Column(Integer, primary_key=True, index=True)
    name        = Column(String(200), nullable=False)
    quantity    = Column(Numeric(10, 2), default=0.0)
    min_limit   = Column(Numeric(10, 2), default=5.0)
    unit_cost   = Column(Numeric(10, 2), default=0.0)
    supply_cost = Column(Numeric(10, 2), default=0.0)
    profit      = Column(Numeric(10, 2), default=0.0)
    updated_at  = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_rental   = Column(Boolean, default=False)
    rental_code = Column(String(20), unique=True, nullable=True)
 
    supplier_id = Column(Integer, ForeignKey("suppliers.id"))
    category_id = Column(Integer, ForeignKey("categories.id"))
    size_id     = Column(Integer, ForeignKey("sizes.id"),  nullable=True)   # ← جديد
    color_id    = Column(Integer, ForeignKey("colors.id"), nullable=True)   # ← جديد
 
    # Relationships
    supplier = relationship("Supplier")
    category = relationship("Category")
    size     = relationship("Size")    # ← جديد
    color    = relationship("Color")   # ← جديد

# --- جداول العمليات (التوريد، الطلبات، الإيجار) ---
class SupplyLog(Base):
    __tablename__ = "supply_logs"
    id = Column(Integer, primary_key=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=False)
    item_id = Column(Integer, ForeignKey("inventory_items.id"), nullable=True)
    quantity_added = Column(Numeric(10, 2), default=0.0)
    cost_at_time = Column(Numeric(10, 2), default=0.0)
    total_amount = Column(Numeric(10, 2), default=0.0)
    paid_amount = Column(Numeric(10, 2), default=0.0)
    remaining_amount = Column(Numeric(10, 2), default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)

    supplier = relationship("Supplier")
    item = relationship("InventoryItem")

@event.listens_for(SupplyLog, 'before_insert')
@event.listens_for(SupplyLog, 'before_update')
def calculate_supply_totals(mapper, connection, target):
    qty = target.quantity_added or 0
    cost = target.cost_at_time or 0
    paid = target.paid_amount or 0
    target.total_amount = qty * cost
    target.remaining_amount = target.total_amount - paid

class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=True)
    payment_method = Column(String(10))
    total_price = Column(Numeric(10, 2), default=0.0)
    status_id = Column(Integer, ForeignKey("order_statuses.id"), default=1)
    created_at = Column(DateTime, default=datetime.utcnow)
    items = relationship("OrderItem", back_populates="order")

class RentalItem(Base):
    __tablename__ = "rental_items"
    id = Column(Integer, primary_key=True)
    uid = Column(String(50), unique=True, nullable=False)
    item_id = Column(Integer, ForeignKey("inventory_items.id"))
    rental_count = Column(Integer, default=0)
    profit = Column(Numeric(10, 2), default=0.0)
    status_id = Column(Integer, ForeignKey("rental_statuses.id"), default=1)
    item = relationship("InventoryItem")

@event.listens_for(RentalItem, 'before_insert')
def generate_uid(mapper, connection, target):
    if not target.uid:
       target.uid = f"{random.choice(string.ascii_uppercase)}{random.randint(100, 999)}"


class RentalOrder(Base):
    __tablename__ = "rental_orders"
    id = Column(Integer, primary_key=True)
    customer_id = Column(Integer, ForeignKey("customers.id"))
    rental_item_id = Column(Integer, ForeignKey("rental_items.id"))
    rental_date = Column(Date, nullable=False)
    return_date = Column(Date, nullable=False)
    actual_return_date = Column(Date, nullable=True)
    size_id = Column(Integer, ForeignKey("sizes.id"))
    color_id = Column(Integer, ForeignKey("colors.id"))
    pants_size = Column(String(50))
    total_price = Column(Numeric(10, 2), default=0.0)
    deposit_amount = Column(Numeric(10, 2), default=0.0)
    late_damage_penalty = Column(Numeric(10, 2), default=0.0)
    status_id = Column(Integer, ForeignKey("rental_statuses.id"))
    notes = Column(Text, nullable=True)

    customer = relationship("Customer")
    rental_item = relationship("RentalItem")

class OrderItem(Base):
    __tablename__ = "order_items"
    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("orders.id"))
    product_id = Column(Integer, ForeignKey("inventory_items.id"))
    rental_order_id = Column(Integer, ForeignKey("rental_orders.id"), nullable=True)
    price = Column(Numeric(10, 2), nullable=False)
    quantity = Column(Numeric(10, 2), nullable=False)

    order = relationship("Order", back_populates="items")
    product = relationship("InventoryItem")
    rental_order = relationship("RentalOrder")

class Expenses(Base):
    __tablename__ = "expenses"
    id = Column(Integer, primary_key=True)
    description = Column(String(200), nullable=False)
    amount = Column(Numeric(10, 2), default=0.0)
    date = Column(Date, default=datetime.utcnow)