from django.db import models
from django.contrib.auth.models import User


class Hospital(models.Model):
    name           = models.CharField(max_length=200)
    location       = models.CharField(max_length=200)
    beds_available = models.IntegerField(default=0)
    has_icu        = models.BooleanField(default=False)
    has_trauma     = models.BooleanField(default=False)

    def __str__(self):
        return self.name

class UserProfile(models.Model):

    ROLE_CHOICES = [
        ('admin',   'Admin'),
        ('patient', 'Patient'),
        ('hospital', 'Hospital'),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile'
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='patient'
    )

    hospital = models.ForeignKey(
        Hospital,
        null=True,
        blank=True,
        on_delete=models.SET_NULL
    )

    phone = models.CharField(max_length=20, blank=True)
    address = models.CharField(max_length=300, blank=True)

    def __str__(self):
        return f"{self.user.username} ({self.role})"

    def is_admin(self):
        return self.role == 'admin'
    
class Ambulance(models.Model):
    STATUS_CHOICES = [
        ('available', 'Available'),
        ('assigned',  'Assigned'),
        ('offline',   'Offline'),
    ]
    unit_id     = models.CharField(max_length=20, unique=True)
    driver_name = models.CharField(max_length=100)
    location    = models.CharField(max_length=200)
    status      = models.CharField(max_length=20, choices=STATUS_CHOICES, default='available')
    eta_minutes = models.IntegerField(default=0)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    def __str__(self):
        return f"{self.unit_id} — {self.driver_name}"
    

    
class Doctor(models.Model):
    name = models.CharField(max_length=100)
    hospital = models.ForeignKey(Hospital, on_delete=models.CASCADE)
    is_available = models.BooleanField(default=True)
    
class EmergencyRequest(models.Model):
    SEVERITY_CHOICES = [
        ('High',   'High'),
        ('Medium', 'Medium'),
        ('Low',    'Low'),
    ]
    STATUS_CHOICES = [

        ('queued', 'Queued'),
        ('en_route', 'En Route'),
        ('reached_patient', 'Reached Patient'),
        ('patient_picked', 'Patient Picked'),
        ('reached_hospital', 'Reached Hospital'),
        ('resolved', 'Resolved'),
    ]

    case_id      = models.CharField(max_length=20, unique=True, blank=True)
    user         = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    patient_name = models.CharField(max_length=200)
    phone        = models.CharField(max_length=20, blank=True)
    location     = models.CharField(max_length=300)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    symptoms     = models.TextField()
    severity     = models.CharField(max_length=10, choices=SEVERITY_CHOICES, blank=True)
    priority     = models.CharField(max_length=30, blank=True)
    ambulance    = models.ForeignKey(Ambulance, null=True, blank=True, on_delete=models.SET_NULL)
    hospital     = models.ForeignKey(Hospital,  null=True, blank=True, on_delete=models.SET_NULL)
    doctor_name = models.CharField(max_length=100, null=True, blank=True)
    bed_number = models.CharField(max_length=50, null=True, blank=True)
    condition_notes = models.TextField(blank=True)
    explanation  = models.TextField(blank=True)
    status       = models.CharField(max_length=20, choices=STATUS_CHOICES, default='queued')
    created_at   = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.case_id:
            super().save(*args, **kwargs)
            self.case_id = f"#CB-{self.pk:03d}"
            EmergencyRequest.objects.filter(pk=self.pk).update(case_id=self.case_id)
        else:
            super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.case_id} — {self.patient_name} ({self.severity})"

    class Meta:
        ordering = ['-created_at']
        
        
class HospitalPatient(models.Model):
    WARD_CHOICES = [('icu','ICU'),('general','General Ward'),('emergency','Emergency')]
    STATUS_CHOICES = [
        ('admitted',           'Admitted'),
        ('treatment_started',  'Treatment Started'),
        ('under_observation',  'Under Observation'),
        ('discharged',         'Discharged'),
    ]
    hospital        = models.ForeignKey(Hospital, on_delete=models.CASCADE, related_name='patients')
    emergency_request = models.OneToOneField('EmergencyRequest', null=True, blank=True,
                                              on_delete=models.SET_NULL, related_name='hospital_patient')
    patient_name    = models.CharField(max_length=200)
    phone           = models.CharField(max_length=20, blank=True)
    age             = models.IntegerField(null=True, blank=True)
    symptoms        = models.TextField(blank=True)
    diagnosis       = models.TextField(blank=True)
    ward            = models.CharField(max_length=20, choices=WARD_CHOICES, default='general')
    assigned_doctor = models.ForeignKey(Doctor, null=True, blank=True, on_delete=models.SET_NULL, related_name='patients')
    status          = models.CharField(max_length=30, choices=STATUS_CHOICES, default='admitted')
    notes           = models.TextField(blank=True)
    admitted_at     = models.DateTimeField(auto_now_add=True)
    discharged_at   = models.DateTimeField(null=True, blank=True)
    updated_at      = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.patient_name} @ {self.hospital.name} [{self.status}]"

    class Meta:
        ordering = ['-admitted_at']