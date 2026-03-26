from database.connection import SessionLocal, Base, engine
from database.models import Category, Size, Color, Status_order, Rental_status_choices

def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # ========== الفئات ==========
        if db.query(Category).count() == 0:
            categories = [
    "بدل رجالي", 
    "بدل سهرة (توكسيدو)", 
    "بليزر", 
    "قميص كلاسيك", 
    "قميص سهرة", 
    "بنطلون قماش", 
    "صديري ", 
    "بالطو شتوي",
    "بلوفر / هاي كول",
    "احذيه كلاسيك", 
    "حزام جلد", 
    "كرفتة", 
    "بابيون", 
    "منديل جيب", 
    "أزرار أكمام ", 
    "مشد رجالي", 
    "شرابات رسمية",
    "دبوس بدلة (Lapel Pin)",
    "اكسسوارات متنوعة",
    "حقائب حفظ البدل"
]
            for name in categories:
                db.add(Category(name=name))
            print("✅ تم إضافة الفئات")

        # ========== المقاسات ==========
        if db.query(Size).count() == 0:
            sizes = [
    "30", "32", "34", "36", "38", "40", "42", "44", "46", "48", 
    "50", "52", "54", "56", "58", "60", "62", "64", "66",
    "S", "M", "L", "XL", "2XL", "3XL", "4XL", "5XL",
    "39", "40", "41", "42", "43", "44", "45", "46",
    "لايوجد مقاس" # للأربطة (الكرفتات) والإكسسوارات التي ليس لها مقاس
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