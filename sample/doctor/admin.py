from django.contrib import admin
from .models import EmergencyRequest, Ambulance, Hospital

# Register your models here.
@admin.register(EmergencyRequest)
class EmergencyRequestAdmin(admin.ModelAdmin):
    list_display  = ('case_id', 'patient_name', 'severity', 'status', 'ambulance', 'hospital', 'created_at')
    list_filter   = ('severity', 'status')
    search_fields = ('patient_name', 'case_id', 'symptoms')
    readonly_fields = ('case_id', 'created_at')


@admin.register(Ambulance)
class AmbulanceAdmin(admin.ModelAdmin):
    list_display = ('unit_id', 'driver_name', 'location', 'status', 'eta_minutes')
    list_filter  = ('status',)


@admin.register(Hospital)
class HospitalAdmin(admin.ModelAdmin):
    list_display = ('name', 'location', 'beds_available', 'has_icu', 'has_trauma')