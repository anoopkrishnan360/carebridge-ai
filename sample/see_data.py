"""
Run this ONCE after migrations to seed the database with:
  - 1 admin user   (username: admin  / password: admin123)
  - 3 ambulances
  - 3 hospitals
Usage:
  python manage.py shell < seed_data.py
"""
import os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'carebridge_project.settings')
django.setup()

from django.contrib.auth.models import User
from doctor.models import UserProfile, Ambulance, Hospital

# Admin user
if not User.objects.filter(username='admin').exists():
    u = User.objects.create_superuser('admin', 'admin@carebridge.ai', 'admin123')
    UserProfile.objects.create(user=u, role='admin')
    print("Admin user created  →  username: admin  /  password: admin123")
else:
    print("Admin user already exists")

# Ambulances
Ambulance.objects.all().delete()
Ambulance.objects.bulk_create([
    Ambulance(unit_id='AMB-01', driver_name='Ravi Kumar',  location='MG Road',        status='available', eta_minutes=6),
    Ambulance(unit_id='AMB-02', driver_name='Suresh Nair', location='Pattom',          status='available', eta_minutes=4),
    Ambulance(unit_id='AMB-03', driver_name='Anil Thomas', location='Kazhakkoottam',   status='available', eta_minutes=11),
])
print("3 ambulances seeded")

# Hospitals
Hospital.objects.all().delete()
Hospital.objects.bulk_create([
    Hospital(name='KIMS Hospital',    location='Anayara', beds_available=12, has_icu=True,  has_trauma=True),
    Hospital(name='Govt Medical',     location='Ulloor',  beds_available=8,  has_icu=True,  has_trauma=False),
    Hospital(name='Sunrise Hospital', location='Pattom',  beds_available=5,  has_icu=False, has_trauma=False),
])
print("3 hospitals seeded")
print("\nDone! Run: python manage.py runserver")
