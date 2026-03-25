"""
خدمة تتبع حالة وكميات الأصناف
تربط بين المخزن والإيجار والبيع
"""
from database.connection import SessionLocal
from database.models import InventoryItem, RentalItem, RentalOrder, OrderItem, Order, Rental_status_choices
from datetime import date
from decimal import Decimal

class InventoryTracker:
    """تتبع الكميات والحالات بين الإيجار والبيع"""
    
    @staticmethod
    def get_quantity_breakdown(item_id: int, db=None):
        """
        احسب توزيع الكميات:
        - الكمية الكلية
        - الكمية المحجوزة للإيجار
        - الكمية المباعة
        - الكمية المتاحة للبيع
        - الكمية المتاحة للإيجار
        """
        should_close = False
        if db is None:
            db = SessionLocal()
            should_close = True
        
        try:
            item = db.query(InventoryItem).filter(InventoryItem.id == item_id).first()
            if not item:
                return None
            
            total_qty = float(item.quantity or 0)
            
            # الكميات المحجوزة للإيجار (حالات: محجوز أو مؤجر)
            reserved_for_rental = InventoryTracker._get_reserved_for_rental(item_id, db)
            
            # الكميات المباعة (من OrderItem)
            sold_qty = InventoryTracker._get_sold_quantity(item_id, db)
            
            # الكمية المتاحة للبيع = المخزون الكلي - المحجوز للمستأجرين
            available_for_sale = max(0, total_qty - reserved_for_rental)
            
            # الكمية المتاحة للإيجار تعتمد على RentalItem بحالة متاح
            available_for_rental = InventoryTracker._get_available_for_rental(item_id, db)
            
            return {
                "total": total_qty,
                "reserved_for_rental": reserved_for_rental,
                "sold": sold_qty,
                "available_for_sale": available_for_sale,
                "available_for_rental": available_for_rental,
                "is_rental_item": item.is_rental,
            }
        finally:
            if should_close:
                db.close()
    
    @staticmethod
    def _get_reserved_for_rental(item_id: int, db) -> float:
        """احسب الكمية المحجوزة للإيجار"""
        try:
            # جلب حالات الإيجار النشطة والمحجوزة
            active_statuses = db.query(Rental_status_choices).filter(
                Rental_status_choices.status.in_(["محجوز", "مؤجر"])
            ).all()
            
            active_status_ids = [s.id for s in active_statuses]
            
            reserved = db.query(RentalItem).filter(
                RentalItem.item_id == item_id,
                RentalItem.status_id.in_(active_status_ids)
            ).count()
            
            return float(reserved)
        except:
            return 0.0

    @staticmethod
    def _get_available_for_rental(item_id: int, db) -> float:
        """احسب عدد بدلات الإيجار المتاحة للحجز أو التأجير"""
        try:
            available_status = db.query(Rental_status_choices).filter(
                Rental_status_choices.status == "متاح"
            ).first()
            if not available_status:
                return 0.0

            available_count = db.query(RentalItem).filter(
                RentalItem.item_id == item_id,
                RentalItem.status_id == available_status.id
            ).count()
            return float(available_count)
        except:
            return 0.0
    
    @staticmethod
    def _get_sold_quantity(item_id: int, db) -> float:
        """احسب الكمية المباعة"""
        try:
            sold = db.query(OrderItem).filter(
                OrderItem.product_id == item_id,
                OrderItem.rental_order_id == None  # عمليات بيع فقط
            ).all()
            
            return float(sum(float(item.quantity or 0) for item in sold))
        except:
            return 0.0
    
    @staticmethod
    def can_sell(item_id: int, qty: float, db=None) -> tuple[bool, str]:
        """
        تحقق إن كان يمكن بيع كمية من المنتج
        return: (can_sell: bool, message: str)
        """
        should_close = False
        if db is None:
            db = SessionLocal()
            should_close = True
        
        try:
            breakdown = InventoryTracker.get_quantity_breakdown(item_id, db)
            
            if not breakdown:
                return False, "❌ المنتج غير موجود"
            
            if breakdown["available_for_sale"] < qty:
                return False, (
                    f"❌ الكمية المتاحة للبيع: {breakdown['available_for_sale']:.0f}\n"
                    f"محجوز للإيجار: {breakdown['reserved_for_rental']:.0f}"
                )
            
            return True, "✅ يمكن البيع"
        finally:
            if should_close:
                db.close()
    
    @staticmethod
    def can_rent(item_id: int, db=None) -> tuple[bool, str]:
        """
        تحقق إن كان يمكن تأجير المنتج
        return: (can_rent: bool, message: str)
        """
        should_close = False
        if db is None:
            db = SessionLocal()
            should_close = True
        
        try:
            item = db.query(InventoryItem).filter(InventoryItem.id == item_id).first()
            
            if not item:
                return False, "❌ المنتج غير موجود"
            
            # تحقق فقط من is_rental flag
            if not item.is_rental:
                return False, "❌ هذا المنتج ليس مخصص للإيجار"

            available_for_rental = InventoryTracker._get_available_for_rental(item_id, db)
            if available_for_rental <= 0:
                return False, "❌ لا توجد وحدات متاحة للإيجار حالياً"
            
            return True, "✅ يمكن التأجير"
        finally:
            if should_close:
                db.close()
    
    @staticmethod
    def get_item_status(item_id: int, db=None) -> str:
        """احصل على حالة العنصر النصية"""
        should_close = False
        if db is None:
            db = SessionLocal()
            should_close = True
        
        try:
            breakdown = InventoryTracker.get_quantity_breakdown(item_id, db)
            
            if not breakdown:
                return "❌ غير موجود"
            
            if breakdown["available_for_sale"] <= 0:
                return "🚫 محجوز للإيجار"
            
            if breakdown["sold"] > 0:
                return "✅ مباع جزئياً"
            
            if breakdown["is_rental_item"]:
                return "📦 للإيجار"
            
            return "✅ متاح"
        finally:
            if should_close:
                db.close()


def get_item_availability(item_id: int) -> dict:
    """واجهة مساعدة للحصول على توفر المنتج"""
    return InventoryTracker.get_quantity_breakdown(item_id)
