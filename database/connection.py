from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
import os
import sys

# تحديد مسار قاعدة البيانات (سيتم إنشاؤها في مجلد المشروع الرئيسي)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "cashier_system.db")

# 1. إنشاء المحرك (Engine)
# check_same_thread=False مطلوب فقط مع SQLite عند استخدامه في تطبيقات الويب أو Flet
DATABASE_URL = f"sqlite:///{DB_PATH}"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

# 2. إنشاء مصنع الجلسات (Session Local)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 3. القاعدة الأساسية للنماذج (Base Model)
# جميع الجداول في models.py يجب أن ترث من هذه القاعدة
Base = declarative_base()

def get_db():
    """وظيفة للحصول على جلسة قاعدة بيانات وإغلاقها بعد الانتهاء"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()