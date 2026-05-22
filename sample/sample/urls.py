"""
URL configuration for sample project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
"""
URL configuration for sample project.
"""
from django.contrib import admin
from django.urls import path
from doctor import views

urlpatterns = [
    path('admin/', admin.site.urls),

    # ── Auth ─────────────────────────────────────────────────────────────────
    path('',          views.login_page,    name='login_page'),
    path('register/', views.register_page, name='register'),
    path('logout/',   views.logout_view,   name='logout'),

    # ── Admin dashboard pages ─────────────────────────────────────────────────
    path('admin-dash/',           views.admin_home,      name='admin_home'),
    path('admin-dash/cases/',     views.admin_cases,     name='admin_cases'),
    path('admin-dash/ambulance/', views.admin_ambulance, name='admin_ambulance'),
    path('admin-dash/hospital/',  views.admin_hospital,  name='admin_hospital'),
    path('admin-dash/users/',     views.admin_users,     name='admin_users'),
    path('admin-dash/ai/',        views.admin_ai,        name='admin_ai'),

    # ── Admin: emergency actions ──────────────────────────────────────────────
    path('resolve-emergency/<int:pk>/', views.resolve_emergency, name='resolve_emergency'),
    path('delete-emergency/<int:pk>/',  views.delete_emergency,  name='delete_emergency'),

    # ── Admin: ambulance API ──────────────────────────────────────────────────
    path('api/add-ambulance/',                  views.api_add_ambulance,    name='api_add_ambulance'),
    path('api/update-ambulance/<int:amb_id>/',  views.api_update_ambulance, name='api_update_ambulance'),

    # ── Admin: hospital API ───────────────────────────────────────────────────
    path('api/add-hospital/',                   views.api_add_hospital,    name='api_add_hospital'),
    path('api/update-hospital/<int:hosp_id>/',  views.api_update_hospital, name='api_update_hospital'),

    # ── Admin: create hospital login user ────────────────────────────────────
    path('api/create-hospital-user/', views.api_create_hospital_user, name='api_create_hospital_user'),

    # ── Admin: manual assign / status / AI ───────────────────────────────────
    path('api/manual-assign/<str:case_id>/',  views.api_manual_assign,  name='api_manual_assign'),
    path('api/update-status/<str:case_id>/',  views.api_update_status,  name='api_update_status'),
    path('api/ai-auto-assign/',               views.api_ai_auto_assign, name='api_ai_auto_assign'),

    # ── Patient ───────────────────────────────────────────────────────────────
    path('patient/',         views.patient_home,    name='patient_home'),
    path('patient/request/', views.patient_request, name='patient_request'),
    path('patient/ai-chat/', views.patient_ai_chat, name='patient_ai_chat'),
    path('chatbot/',         views.chatbot,          name='chatbot'),

    # ── General API ───────────────────────────────────────────────────────────
    path('api/emergency/', views.api_submit_emergency, name='api_emergency'),
    path('api/status/',    views.api_status,           name='api_status'),

    # ── Profile ───────────────────────────────────────────────────────────────
    path('profile-dashboard/', views.profile_dashboard, name='profile_dashboard'),

    # ── Hospital module pages ─────────────────────────────────────────────────
    path('hospital/',           views.hospital_dashboard, name='hospital_dashboard'),
    path('hospital/beds/',      views.hosp_beds,          name='hosp_beds'),
    path('hospital/doctors/',   views.hosp_doctors,       name='hosp_doctors'),
    path('hospital/patients/',  views.hosp_patients,      name='hosp_patients'),

    # ── Hospital module API ───────────────────────────────────────────────────
    path('api/hosp/beds/',                           views.api_hosp_update_beds,   name='api_hosp_update_beds'),
    path('api/hosp/add-doctor/',                     views.api_hosp_add_doctor,    name='api_hosp_add_doctor'),
    path('api/hosp/update-doctor/<int:doc_id>/',     views.api_hosp_update_doctor, name='api_hosp_update_doctor'),
    path('api/hosp/admit-patient/',                  views.api_hosp_admit_patient, name='api_hosp_admit_patient'),
    path('api/hosp/update-patient/<int:pt_id>/',     views.api_hosp_update_patient,name='api_hosp_update_patient'),
]
