from database.connection import SessionLocal
from database.models import RentalItem, Rental_status_choices
from sqlalchemy import func

db = SessionLocal()
try:
    statuses = {s.id: s.status for s in db.query(Rental_status_choices).all()}
    counts = db.query(RentalItem.status_id, func.count(RentalItem.id)).group_by(RentalItem.status_id).all()
    print('statuses', statuses)
    print('counts', counts)
finally:
    db.close()
