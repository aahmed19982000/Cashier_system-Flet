from database.connection import engine
from database.models import Base
# ملاحظة مهمة: يجب استيراد جميع الموديلات هنا ليتعرف عليها SQLAlchemy
from database.models import InventoryItem, Order, OrderItem, RentalOrder, Customer, Expenses, RentalItem

def reset_now():
    print("⚠️  جاري تصفير قاعدة البيانات...")
    
    # 1. حذف جميع الجداول
    Base.metadata.drop_all(bind=engine)
    print("✅ تم حذف جميع الجداول بنجاح.")
    
    # 2. إنشاء الجداول من جديد
    Base.metadata.create_all(bind=engine)
    print("✅ تم إعادة إنشاء الجداول بنجاح.. قاعدة البيانات الآن فارغة تماماً.")

if __name__ == "__main__":
    confirm = input("هل أنت متأكد من رغبتك في مسح كل البيانات؟ (yes/no): ")
    if confirm.lower() == 'yes':
        reset_now()
    else:
        print("تم إلغاء العملية.")