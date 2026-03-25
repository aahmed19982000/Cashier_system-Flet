from database.connection import SessionLocal, Base, engine
from database.models import Category, Size, Color, Status_order, Rental_status_choices

def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # ========== الفئات ==========
        if db.query(Category).count() == 0:
            categories = [
                "بدل رجالي", "فساتين سهرة", "فساتين زفاف",
                "عبايات", "أطفال", "إكسسوارات", "أخرى"
            ]
            for name in categories:
                db.add(Category(name=name))
            print("✅ تم إضافة الفئات")

        # ========== المقاسات ==========
        if db.query(Size).count() == 0:
            sizes = [
                "XS", "S", "M", "L", "XL", "XXL", "XXXL",
                "36", "38", "40", "42", "44", "46", "48", "50",
                "قياس حر"
            ]
            for name in sizes:
                db.add(Size(name=name))
            print("✅ تم إضافة المقاسات")

        # ========== الألوان ==========
        if db.query(Color).count() == 0:
            colors = [
                "أبيض", "أسود", "أحمر", "أزرق", "أخضر",
                "بيج", "ذهبي", "فضي", "وردي", "بنفسجي",
                "بني", "رمادي", "كحلي", "زيتوني", "أخرى"
            ]
            for name in colors:
                db.add(Color(name=name))
            print("✅ تم إضافة الألوان")

        # ========== حالات الطلبات ==========
        if db.query(Status_order).count() == 0:
            statuses = ["معلق", "مكتمل", "ملغي", "مرتجع"]
            for s in statuses:
                db.add(Status_order(status=s))
            print("✅ تم إضافة حالات الطلبات")

        # ========== حالات الإيجار ==========
        if db.query(Rental_status_choices).count() == 0:
            rental_statuses = ["متاح", "محجوز", "مؤجر", "تم الاستلام", "متأخر", "تالف", "مباع"]
            for s in rental_statuses:
                db.add(Rental_status_choices(status=s))
            print("✅ تم إضافة حالات الإيجار")

        db.commit()
        print("\n🎉 تم تهيئة قاعدة البيانات بنجاح!")

    except Exception as ex:
        db.rollback()
        print(f"❌ خطأ: {ex}")
    finally:
        db.close()

if __name__ == "__main__":
    seed()