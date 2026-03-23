from database.connection import SessionLocal
from database.models import User

def authenticate_user(username, password):
    db = SessionLocal()
    # للتبسيط الآن سنقارن النص المباشر، لاحقاً سنستخدم مكتبة تشفير مثل bcrypt
    user = db.query(User).filter(User.username == username, User.password == password).first()
    db.close()
    return user