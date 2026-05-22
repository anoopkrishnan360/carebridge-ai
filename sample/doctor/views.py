import json
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_GET
from django.contrib import messages
from doctor.models import UserProfile,EmergencyRequest,Ambulance,Hospital,Doctor
import threading
from django.shortcuts import redirect, get_object_or_404
from doctor.models import EmergencyRequest
import time
from django.db.models import F
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import json
import random
from .ai import (
    predict_severity, get_priority_label,
    assign_ambulance, allocate_hospital, explain_decision,auto_assign_all_pending
)

# helper

def get_role(user):
    try:
        return user.profile.role
    except Exception:
        return 'patient'


def admin_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login_page')

        if not request.user.is_superuser:
            return redirect('patient_home')

        return view_func(request, *args, **kwargs)

    wrapper.__name__ = view_func.__name__
    return wrapper


def patient_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login_page')
        return view_func(request, *args, **kwargs)
    wrapper.__name__ = view_func.__name__
    return wrapper


def require_admin(view_fn):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login_page')
        if get_user_role(request.user) != 'admin':
            return redirect('patient_home')
        return view_fn(request, *args, **kwargs)
    wrapper.__name__ = view_fn.__name__
    return wrapper

def get_user_role(user):
    if user.is_staff or user.is_superuser:
        profile, _ = UserProfile.objects.get_or_create(user=user, defaults={'role': 'admin'})
        if profile.role != 'admin':
            profile.role = 'admin'
            profile.save()
        return 'admin'
    try:
        return user.profile.role  # 'admin', 'patient', or 'hospital'
    except UserProfile.DoesNotExist:
        UserProfile.objects.create(user=user, role='patient')
        return 'patient'


@login_required
def profile_dashboard(request):

    if request.method == "POST":

        request.user.username =request.POST.get("username")

        request.user.email =request.POST.get("email")

        request.user.profile.phone =request.POST.get("phone")

        request.user.profile.address =request.POST.get("address")

        request.user.save()
        request.user.profile.save()

        messages.success(
            request,
            "Profile updated successfully"
        )

        return redirect("profile_dashboard")

    return render(
        request,
        "profile_dashboard.html"
    )
    
    
    
# @login_required
# def hospital_dashboard(request):

#     hospital = request.user.profile.hospital

#     cases = EmergencyRequest.objects.filter(
#         hospital=hospital
#     ).order_by('-created_at')

#     return render(
#         request,
#         'hospital_dashboard.html',
#         {
#             'hospital': hospital,
#             'cases': cases
#         }
#     )

def login_page(request):
    if request.user.is_authenticated:
        return redirect('admin_home' if request.user.is_superuser else 'patient_home')
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '').strip()
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            if user.is_superuser:
                return redirect('admin_home')

            elif user.profile.role == "hospital":
                return redirect('hospital_dashboard')

            else:
                return redirect('patient_home')
    messages.error(request, 'Invalid username or password.')
    return render(request, 'login.html')

# @login_required
# def hospital_doctors(request):
#     return render(request, 'hospital_doctors.html')


# @login_required
# def hospital_beds(request):
#     return render(request, 'hospital_beds.html')


# @login_required
# def hospital_monitoring(request):
#     return render(request, 'hospital_monitoring.html')


# @login_required
# def hospital_arrivals(request):
#     return render(request, 'hospital_arrivals.html')


# @login_required
# def hospital_history(request):
#     return render(request, 'hospital_history.html')


# @login_required
# def hospital_analytics(request):
#     return render(request, 'hospital_analytics.html')

def register_page(request):
    if request.user.is_authenticated:
        return redirect('patient_home')
    if request.method == 'POST':
        username  = request.POST.get('username', '').strip()
        email     = request.POST.get('email', '').strip()
        password  = request.POST.get('password', '').strip()
        password2 = request.POST.get('password2', '').strip()
        phone     = request.POST.get('phone', '').strip()
        address   = request.POST.get('address', '').strip()

        if password != password2:
            messages.error(request, 'Passwords do not match.')
        elif User.objects.filter(username=username).exists():
            messages.error(request, 'Username already taken.')
        else:
            user = User.objects.create_user(username=username, email=email, password=password)
            UserProfile.objects.create(user=user, role='patient', phone=phone, address=address)
            login(request, user)
            return redirect('patient_home')
    return render(request, 'register.html')




# ── Admin Dashboard ───────────────────────────────────────────────────────────

@require_admin
def admin_home(request):
    emergencies   = EmergencyRequest.objects.select_related('ambulance','hospital','user').all()
    ambulances    = Ambulance.objects.all()
    hospitals     = Hospital.objects.all()
    unassigned    = emergencies.filter(status='queued', ambulance__isnull=True)
    return render(request, 'admin_home.html', {
        'emergencies':    emergencies,
        'ambulances':     ambulances,
        'hospitals':      hospitals,
        'active_count':   emergencies.filter(status__in=['queued','assigned','en_route']).count(),
        'unassigned_count': unassigned.count(),
        'assigned_ambs':  ambulances.filter(status='assigned').count(),
        'total_ambs':     ambulances.count(),
        'total_beds':     sum(h.beds_available for h in hospitals),
        'total_users':    User.objects.count(),
        'high_count':     emergencies.filter(severity='High', status__in=['queued','assigned','en_route']).count(),
    })


# ── Admin Cases ───────────────────────────────────────────────────────────────

@require_admin
def admin_cases(request):
    emergencies = EmergencyRequest.objects.select_related('ambulance','hospital','user').all()
    ambulances  = Ambulance.objects.filter(status='available')
    hospitals   = Hospital.objects.filter(beds_available__gt=0)
    return render(request, 'admin_cases.html', {
        'emergencies': emergencies,
        'ambulances':  ambulances,
        'hospitals':   hospitals,
    })


@require_admin
def admin_ambulance(request):
    ambulances = Ambulance.objects.all()
    return render(request, 'admin_ambulance.html', {
        'ambulances': ambulances,
        'available':  ambulances.filter(status='available').count(),
        'assigned':   ambulances.filter(status='assigned').count(),
        'total':      ambulances.count(),
    })


@require_admin
def admin_hospital(request):
    hospitals = Hospital.objects.all()
    return render(request, 'admin_hospital.html', {
        'hospitals':    hospitals,
        'total_beds':   sum(h.beds_available for h in hospitals),
        'icu_count':    hospitals.filter(has_icu=True).count(),
        'trauma_count': hospitals.filter(has_trauma=True).count(),
        'total':        hospitals.count(),
    })


@require_admin
def admin_users(request):
    users = User.objects.select_related('profile').order_by('-date_joined')
    return render(request, 'admin_users.html', {'users': users})


@require_admin
def admin_ai(request):
    total  = EmergencyRequest.objects.count()
    high   = EmergencyRequest.objects.filter(severity='High').count()
    medium = EmergencyRequest.objects.filter(severity='Medium').count()
    low    = EmergencyRequest.objects.filter(severity='Low').count()
    ai_assigned    = EmergencyRequest.objects.filter(assigned_by='ai').count()
    admin_assigned = EmergencyRequest.objects.filter(assigned_by='admin').count()
    return render(request, 'admin_ai.html', {
        'total': total, 'high': high, 'medium': medium, 'low': low,
        'ai_assigned': ai_assigned, 'admin_assigned': admin_assigned,
    })


# ── Admin Actions (AJAX) ──────────────────────────────────────────────────────

@require_admin
@csrf_exempt
def api_manual_assign(request, case_id):
    """Admin manually assigns ambulance + hospital to a case."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    try:
        er   = get_object_or_404(EmergencyRequest, case_id=case_id)
        data = json.loads(request.body)
        amb_id  = data.get('ambulance_id')
        hosp_id = data.get('hospital_id')
        status  = data.get('status', er.status)

        if amb_id:
            amb = get_object_or_404(Ambulance, pk=amb_id)
            # Free previously assigned ambulance
            if er.ambulance and er.ambulance.pk != amb.pk:
                Ambulance.objects.filter(pk=er.ambulance.pk).update(status='available')
            er.ambulance = amb
            Ambulance.objects.filter(pk=amb.pk).update(status='assigned')

        if hosp_id:
            hosp = get_object_or_404(Hospital, pk=hosp_id)
            if er.hospital and er.hospital.pk != hosp.pk:
                Hospital.objects.filter(pk=er.hospital.pk).update(
                    beds_available=er.hospital.beds_available + 1)
            er.hospital = hosp
            Hospital.objects.filter(pk=hosp.pk).update(
                beds_available=max(0, hosp.beds_available - 1))

        er.status      = status
        er.assigned_by = 'admin'
        er.explanation = explain_decision(er.severity, er.ambulance, er.hospital, 'admin')
        er.save()

        return JsonResponse({
            'ok':        True,
            'case_id':   er.case_id,
            'ambulance': er.ambulance.unit_id if er.ambulance else None,
            'hospital':  er.hospital.name     if er.hospital  else None,
            'status':    er.get_status_display(),
            'explanation': er.explanation,
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

#admin_____________________________________________________________

@require_admin
@csrf_exempt
def api_update_status(request, case_id):
    """Admin updates status of a case."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    try:
        er     = get_object_or_404(EmergencyRequest, case_id=case_id)
        data   = json.loads(request.body)
        status = data.get('status')
        if status not in dict(EmergencyRequest.STATUS_CHOICES):
            return JsonResponse({'error': 'Invalid status'}, status=400)
        er.status = status
        er.save()
        # Free ambulance if resolved
        if status == 'resolved' and er.ambulance:
            Ambulance.objects.filter(pk=er.ambulance.pk).update(status='available')
            Hospital.objects.filter(pk=er.hospital.pk).update(
                beds_available=er.hospital.beds_available + 1) if er.hospital else None
        return JsonResponse({'ok': True, 'status': er.get_status_display()})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@require_admin
@csrf_exempt
def api_ai_auto_assign(request):
    """AI auto-assigns ALL unassigned queued cases by priority."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    try:
        pending    = list(EmergencyRequest.objects.filter(status='queued', ambulance__isnull=True))
        ambulances = list(Ambulance.objects.all())
        hospitals  = list(Hospital.objects.all())
        results    = auto_assign_all_pending(pending, ambulances, hospitals)
        return JsonResponse({'ok': True, 'assigned': len(results), 'results': results})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@require_admin
@csrf_exempt
def api_add_ambulance(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    try:
        data = json.loads(request.body)
        amb  = Ambulance.objects.create(
            unit_id=data['unit_id'], driver_name=data['driver_name'],
            location=data['location'], eta_minutes=int(data.get('eta_minutes', 5)),
            status='available',
        )
        return JsonResponse({'ok': True, 'id': amb.pk, 'unit_id': amb.unit_id})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@require_admin
@csrf_exempt
def api_add_hospital(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    try:
        data = json.loads(request.body)
        hosp = Hospital.objects.create(
            name=data['name'], location=data['location'],
            beds_available=int(data.get('beds_available', 0)),
            has_icu=bool(data.get('has_icu', False)),
            has_trauma=bool(data.get('has_trauma', False)),
        )
        return JsonResponse({'ok': True, 'id': hosp.pk, 'name': hosp.name})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@require_admin
@csrf_exempt
def api_update_ambulance(request, amb_id):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    try:
        amb  = get_object_or_404(Ambulance, pk=amb_id)
        data = json.loads(request.body)
        for field in ['driver_name', 'location', 'status', 'eta_minutes']:
            if field in data:
                setattr(amb, field, data[field])
        amb.save()
        return JsonResponse({'ok': True})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@require_admin
@csrf_exempt
def api_update_hospital(request, hosp_id):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    try:
        hosp = get_object_or_404(Hospital, pk=hosp_id)
        data = json.loads(request.body)
        for field in ['name', 'location', 'beds_available', 'has_icu', 'has_trauma']:
            if field in data:
                setattr(hosp, field, data[field])
        hosp.save()
        return JsonResponse({'ok': True})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)






@patient_required
def patient_ai_chat(request):
    return render(request, 'patient_ai_chat.html')


@csrf_exempt
def chatbot(request):

    if request.method == "POST":

        data = json.loads(request.body)

        user_message = data.get("message", "").lower()

        # --------------------------------
        # EMERGENCY RESPONSES
        # --------------------------------

        if (
            "chest pain" in user_message or
            "breathing" in user_message or
            "breathing difficulty" in user_message or
            "heart attack" in user_message
        ):

            reply = (
                "Chest pain and breathing difficulty may be serious. "
                "Please call emergency services immediately or submit an SOS request."
            )

        elif (
            "fever" in user_message or
            "cold" in user_message or
            "cough" in user_message
        ):

            reply = (
                "You may have a viral infection. Drink water, rest well, "
                "and consult a doctor if symptoms continue."
            )

        elif (
            "headache" in user_message or
            "migraine" in user_message
        ):

            reply = (
                "Headaches can occur due to stress, dehydration, or lack of sleep."
            )

        elif "ambulance" in user_message:

            reply = (
                "Ambulances are assigned automatically based on availability and severity."
            )

        elif "hospital" in user_message:

            reply = (
                "Hospitals are allocated based on available beds and patient condition."
            )

        elif "sos" in user_message:

            reply = (
                "SOS triggers high-priority emergency dispatch immediately."
            )

        else:

            reply = (
                "I am your AI medical assistant. "
                "Tell me your symptoms for guidance."
            )

        return JsonResponse({"reply": reply})

    return JsonResponse({"error": "POST only"})


@patient_required
def patient_home(request):

    my_cases = EmergencyRequest.objects.filter(
        user=request.user
    ).select_related('ambulance', 'hospital')

    active_cases = my_cases.exclude(status='resolved').count()

    resolved_cases = my_cases.filter(status='resolved').count()

    context = {
        'my_cases': my_cases,
        'active_cases': active_cases,
        'resolved_cases': resolved_cases,
    }

    return render(request, 'patient_home.html', context)

@patient_required
def patient_request(request):
    return render(request, 'patient_request.html')

def logout_view(request):
    logout(request)
    return redirect('login_page')





def update_emergency_status(emergency_id):

    try:

        import time
        import random

        time.sleep(15)

        EmergencyRequest.objects.filter(
            id=emergency_id
        ).update(
            status="reached_patient"
        )

        time.sleep(10)

        EmergencyRequest.objects.filter(
            id=emergency_id
        ).update(
            status="patient_picked"
        )

        time.sleep(15)

        emergency = EmergencyRequest.objects.get(
            id=emergency_id
        )

        hospital = emergency.hospital

        doctor = Doctor.objects.filter(
            hospital=hospital,
            is_available=True
        ).first()

        if doctor:

            doctor.is_available = False
            doctor.save()

        bed_number = f"B-{random.randint(1,200)}"

        EmergencyRequest.objects.filter(
            id=emergency_id
        ).update(

            status="reached_hospital",

            doctor_name=str(doctor.id) if doctor else "Not Assigned",

            bed_number=bed_number,

            condition_notes="Patient under monitoring"

        )

    except Exception as e:

        print("THREAD ERROR:", e)
        
   


# @login_required
# def hospital_home(request):

#     if request.user.profile.role != "hospital":
#         return redirect("login_page")

#     hospital = request.user.profile.hospital

#     emergencies = EmergencyRequest.objects.filter(
#         hospital=hospital
#     ).order_by("-created_at")

#     doctors = Doctor.objects.filter(hospital=hospital)

#     context = {
#         "hospital": hospital,
#         "emergencies": emergencies,
#         "doctors": doctors,
#     }

#     return render(
#         request,
#         "hospital_home.html",
#         context
#     )

 
        


@csrf_exempt
@require_POST
def api_submit_emergency(request):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Login required.'}, status=401)

    try:
        data = json.loads(request.body)

        name     = data.get('name', '').strip()
        phone    = data.get('phone', '').strip()
        location = data.get('location', '').strip()
        symptoms = data.get('symptoms', '').strip()

        if not name or not symptoms or not location:
            return JsonResponse({'error': 'Name, location and symptoms are required.'}, status=400)

        sym_lower = symptoms.lower()

        emergency_keywords = [
            "sos", "help", "emergency",
            "chest pain", "breathing",
            "unconscious", "accident"
        ]

        # --------------------------
        # 1. SEVERITY FIX
        # --------------------------
        if any(word in sym_lower for word in emergency_keywords):
            severity = "High"
        else:
            severity = predict_severity(symptoms)

        # --------------------------
        # 2. PRIORITY FIX
        # --------------------------
        if severity == "High":
            priority = "Critical"
        else:
            priority = get_priority_label(severity)

        # --------------------------
        # 3. ALWAYS ASSIGN RESOURCES
        # --------------------------
        ambulance = assign_ambulance(
    list(Ambulance.objects.filter(status="available"))
)
        hospital  = allocate_hospital(list(Hospital.objects.all()), severity)
        explanation = explain_decision(severity, ambulance, hospital)

        # --------------------------
        # 4. CREATE EMERGENCY
        # --------------------------
        er = EmergencyRequest.objects.create(
            user=request.user,
            patient_name=name,
            phone=phone,
            location=location,
            symptoms=symptoms,
            severity=severity,
            priority=priority,
            ambulance=ambulance,
            hospital=hospital,
            explanation=explanation,
            doctor_name="",
            bed_number="",
            condition_notes=f"{severity} priority patient",
            status='en_route' if ambulance else 'queued',
        )

        # --------------------------
        # 5. BACKGROUND THREAD
        # --------------------------
        if ambulance:
            thread = threading.Thread(
                target=update_emergency_status,
                args=(er.id,),
                daemon=True
            )
            thread.start()

            Ambulance.objects.filter(pk=ambulance.pk).update(status='assigned')

        # --------------------------
        # 6. BED UPDATE (FIXED LOGIC)
        # --------------------------
        if hospital:
            Hospital.objects.filter(pk=hospital.pk).update(
                beds_available=F('beds_available') - 1
            )

        return JsonResponse({
            'case_id': er.case_id,
            'severity': severity,
            'priority': priority,
            'ambulance': {
                'id': ambulance.unit_id if ambulance else None,
                'driver': ambulance.driver_name if ambulance else None,
                'eta': ambulance.eta_minutes if ambulance else None
            },
            'hospital': {
                'name': hospital.name if hospital else None,
                'location': hospital.location if hospital else None
            },
            'explanation': explanation,
        })

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
    
@require_GET
def api_status(request):
    return JsonResponse({
        'status': 'running',
        'message': 'CareBridge API working'
    })

    
# hospital 
from .models import Doctor, HospitalPatient
from django.utils import timezone


def require_hospital(view_fn):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login_page')
        role = get_user_role(request.user)
        if role not in ('admin', 'hospital'):
            return redirect('patient_home')
        return view_fn(request, *args, **kwargs)
    wrapper.__name__ = view_fn.__name__
    return wrapper


def get_staff_hospital(user):
    """Return the hospital linked to a hospital staff user."""
    try:
        return user.profile.hospital
    except Exception:
        return None


# from django.shortcuts import render
# from django.contrib.auth.decorators import login_required
# from .models import Hospital, HospitalPatient, Doctor

@login_required
def hospital_dashboard(request):

    hosp = get_staff_hospital(request.user)

    if not hosp and get_user_role(request.user) == 'admin':
        hospitals = Hospital.objects.all()
        hosp = hospitals.first()

    if not hosp:
        return render(request, 'hosp_no_access.html')

    patients = HospitalPatient.objects.filter(
        hospital=hosp
    ).select_related('assigned_doctor')

    doctors = Doctor.objects.filter(hospital=hosp)

    active = patients.exclude(status='discharged')

    discharged = patients.filter(
        status='discharged'
    ).count()

    return render(request, 'hosp_dashboard.html', {
        'hosp': hosp,
        'patients': active,
        'doctors': doctors,
        'total_pts': patients.count(),
        'active_pts': active.count(),
        'discharged': discharged,
        'available_docs': doctors.filter(status='available').count(),
        'busy_docs': doctors.filter(status='busy').count(),
    })


@require_hospital
def hosp_beds(request):
    hosp = get_staff_hospital(request.user)
    if not hosp and get_user_role(request.user) == 'admin':
        hosp = Hospital.objects.first()
    return render(request, 'hosp_beds.html', {'hosp': hosp})


@require_hospital
def hosp_doctors(request):
    hosp = get_staff_hospital(request.user)
    if not hosp and get_user_role(request.user) == 'admin':
        hosp = Hospital.objects.first()
    doctors = Doctor.objects.filter(hospital=hosp)
    return render(request, 'hosp_doctors.html', {
        'hosp': hosp, 'doctors': doctors,
        'available': doctors.filter(status='available').count(),
        'busy':      doctors.filter(status='busy').count(),
        'off_duty':  doctors.filter(status='off_duty').count(),
    })


@require_hospital
def hosp_patients(request):
    hosp = get_staff_hospital(request.user)
    if not hosp and get_user_role(request.user) == 'admin':
        hosp = Hospital.objects.first()
    patients = HospitalPatient.objects.filter(hospital=hosp).select_related('assigned_doctor', 'emergency_request')
    doctors  = Doctor.objects.filter(hospital=hosp, status='available')
    return render(request, 'hosp_patients.html', {
        'hosp': hosp, 'patients': patients, 'doctors': doctors,
        'active':    patients.exclude(status='discharged').count(),
        'discharged':patients.filter(status='discharged').count(),
    })


# ── Hospital API actions ──────────────────────────────────────────────────────

@require_hospital
@csrf_exempt
def api_hosp_update_beds(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    try:
        data = json.loads(request.body)
        hosp = get_object_or_404(Hospital, pk=data['hospital_id'])
        if 'icu_beds_total'        in data: hosp.icu_beds_total        = int(data['icu_beds_total'])
        if 'icu_beds_available'    in data: hosp.icu_beds_available     = int(data['icu_beds_available'])
        if 'normal_beds_total'     in data: hosp.normal_beds_total      = int(data['normal_beds_total'])
        if 'normal_beds_available' in data: hosp.normal_beds_available  = int(data['normal_beds_available'])
        hosp.beds_available = hosp.icu_beds_available + hosp.normal_beds_available
        hosp.has_icu = hosp.icu_beds_total > 0
        hosp.save()
        return JsonResponse({'ok': True,
            'icu_beds_available': hosp.icu_beds_available,
            'normal_beds_available': hosp.normal_beds_available,
            'total_available': hosp.beds_available})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@require_hospital
@csrf_exempt
def api_hosp_add_doctor(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    try:
        data = json.loads(request.body)
        hosp = get_object_or_404(Hospital, pk=data['hospital_id'])
        doc  = Doctor.objects.create(
            hospital=hosp,
            name=data['name'],
            specialization=data.get('specialization', 'general'),
            status=data.get('status', 'available'),
            phone=data.get('phone', ''),
        )
        return JsonResponse({'ok': True, 'id': doc.pk, 'name': doc.name, 'spec': doc.get_specialization_display()})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@require_hospital
@csrf_exempt
def api_hosp_update_doctor(request, doc_id):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    try:
        doc  = get_object_or_404(Doctor, pk=doc_id)
        data = json.loads(request.body)
        for f in ['name', 'specialization', 'status', 'phone']:
            if f in data:
                setattr(doc, f, data[f])
        doc.save()
        return JsonResponse({'ok': True, 'status': doc.get_status_display()})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@require_hospital
@csrf_exempt
def api_hosp_admit_patient(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    try:
        data = json.loads(request.body)
        hosp = get_object_or_404(Hospital, pk=data['hospital_id'])
        doc  = None
        if data.get('doctor_id'):
            doc = get_object_or_404(Doctor, pk=data['doctor_id'])
            Doctor.objects.filter(pk=doc.pk).update(status='busy')

        er = None
        if data.get('emergency_request_id'):
            er = EmergencyRequest.objects.filter(case_id=data['emergency_request_id']).first()

        ward = data.get('ward', 'general')
        pt = HospitalPatient.objects.create(
            hospital=hosp,
            emergency_request=er,
            patient_name=data['patient_name'],
            phone=data.get('phone', ''),
            age=data.get('age') or None,
            symptoms=data.get('symptoms', ''),
            ward=ward,
            assigned_doctor=doc,
            status='admitted',
            notes=data.get('notes', ''),
        )
        # Reduce beds
        if ward == 'icu':
            hosp.icu_beds_available = max(0, hosp.icu_beds_available - 1)
        else:
            hosp.normal_beds_available = max(0, hosp.normal_beds_available - 1)
        hosp.beds_available = hosp.icu_beds_available + hosp.normal_beds_available
        hosp.save()
        if er:
            EmergencyRequest.objects.filter(pk=er.pk).update(status='arrived')
        return JsonResponse({'ok': True, 'id': pt.pk, 'patient_name': pt.patient_name})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@require_hospital
@csrf_exempt
def api_hosp_update_patient(request, pt_id):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    try:
        pt   = get_object_or_404(HospitalPatient, pk=pt_id)
        data = json.loads(request.body)
        old_status = pt.status

        for f in ['status', 'diagnosis', 'notes', 'ward']:
            if f in data:
                setattr(pt, f, data[f])

        if data.get('doctor_id'):
            doc = get_object_or_404(Doctor, pk=data['doctor_id'])
            if data.get('status') == 'treatment_started':
                Doctor.objects.filter(pk=doc.pk).update(status='busy')
            pt.assigned_doctor = doc

        if data.get('status') == 'discharged' and old_status != 'discharged':
            pt.discharged_at = timezone.now()
            # Free the bed
            hosp = pt.hospital
            if pt.ward == 'icu':
                hosp.icu_beds_available = min(hosp.icu_beds_total, hosp.icu_beds_available + 1)
            else:
                hosp.normal_beds_available = min(hosp.normal_beds_total, hosp.normal_beds_available + 1)
            hosp.beds_available = hosp.icu_beds_available + hosp.normal_beds_available
            hosp.save()
            # Free the doctor
            if pt.assigned_doctor:
                Doctor.objects.filter(pk=pt.assigned_doctor.pk).update(status='available')

        pt.save()
        return JsonResponse({'ok': True, 'status': pt.get_status_display()})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


# ─────────────────────────────────────────────────────────────────────────────
# Admin: Create a hospital login user and link it to a Hospital record
# ─────────────────────────────────────────────────────────────────────────────
@require_admin
@csrf_exempt
def api_create_hospital_user(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)
    try:
        data     = json.loads(request.body)
        hospital = get_object_or_404(Hospital, pk=data['hospital_id'])
        username = data.get('username', '').strip()
        password = data.get('password', '').strip()
        email    = data.get('email', '').strip()
        phone    = data.get('phone', '').strip()

        if not username or not password:
            return JsonResponse({'error': 'Username and password are required.'}, status=400)

        if User.objects.filter(username=username).exists():
            return JsonResponse({'error': f'Username "{username}" is already taken.'}, status=400)

        user = User.objects.create_user(username=username, password=password, email=email)
        UserProfile.objects.create(
            user=user,
            role='hospital',
            hospital=hospital,
            phone=phone,
            address=hospital.location,
        )
        return JsonResponse({
            'ok': True,
            'username': username,
            'hospital': hospital.name,
            'message': f'Login created for {hospital.name}. Username: {username}',
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
