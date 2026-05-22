"""
CareBridge AI — Core AI Engine
Modules: severity prediction, ambulance/hospital selection, decision explainer
"""

# ── Severity Prediction ──────────────────────────────────────────────────────

HIGH_KEYWORDS = [
    'chest pain', 'cardiac', 'heart attack', 'stroke', 'unconscious',
    'not breathing', 'seizure', 'severe bleeding', 'radiating', 'collapse',
    'unresponsive', 'choking', 'drowning', 'electrocution',
]

MEDIUM_KEYWORDS = [
    'breathing', 'fracture', 'broken', 'vomiting', 'dizzy', 'fever',
    'high temperature', 'pain', 'injury', 'bleeding', 'burn', 'allergic',
    'headache', 'weakness', 'numbness',
]


def predict_severity(symptoms: str) -> str:
    """
    Analyse symptom text and return 'High', 'Medium', or 'Low'.
    Checks high-priority keywords first, then medium.
    """
    s = symptoms.lower()
    for keyword in HIGH_KEYWORDS:
        if keyword in s:
            return 'High'
    for keyword in MEDIUM_KEYWORDS:
        if keyword in s:
            return 'Medium'
    return 'Low'


def get_priority_label(severity: str) -> str:
    mapping = {
        'High':   'P1 — Immediate',
        'Medium': 'P2 — Urgent',
        'Low':    'P3 — Standard',
    }
    return mapping.get(severity, 'P3 — Standard')


# ── Ambulance Agent ──────────────────────────────────────────────────────────

def assign_ambulance(ambulances):
    """
    Pick the available ambulance with the lowest ETA.
    Falls back to any ambulance if none are available.
    """
    available = [a for a in ambulances if a.status == 'available']
    pool = available if available else list(ambulances)
    if not pool:
        return None
    return min(pool, key=lambda a: a.eta_minutes)


# ── Hospital Agent ───────────────────────────────────────────────────────────

def allocate_hospital(hospitals, severity: str):
    """
    Select best hospital based on severity:
    - High   → needs ICU + Trauma
    - Medium → needs ICU
    - Low    → any hospital with free beds
    """
    with_beds = [h for h in hospitals if h.beds_available > 0]
    if not with_beds:
        return hospitals[0] if hospitals else None

    if severity == 'High':
        best = next((h for h in with_beds if h.has_icu and h.has_trauma), None)
        return best or next((h for h in with_beds if h.has_icu), None) or with_beds[0]

    if severity == 'Medium':
        best = next((h for h in with_beds if h.has_icu), None)
        return best or with_beds[0]

    return with_beds[0]


# ── Decision Explainer ───────────────────────────────────────────────────────

def explain_decision(severity: str, ambulance, hospital) -> str:
    """
    Generate a human-readable explanation of the AI dispatch decision.
    """
    severity_texts = {
        'High': (
            "Symptoms indicate a critical, life-threatening emergency. "
            "Keywords matched a High-severity pattern (e.g. chest pain, cardiac event, radiating pain). "
            "P1 Immediate response protocol activated."
        ),
        'Medium': (
            "Symptoms indicate a serious but non-immediately-fatal condition. "
            "P2 Urgent response protocol activated."
        ),
        'Low': (
            "Symptoms indicate a non-critical condition. "
            "P3 Standard response protocol applied."
        ),
    }

    ambulance_text = (
        f"{ambulance.driver_name} ({ambulance.unit_id}, currently at {ambulance.location}) "
        f"was selected as the nearest available unit with an ETA of {ambulance.eta_minutes} minutes."
        if ambulance else "No ambulance currently available — queued for next free unit."
    )

    hospital_facilities = []
    if hospital:
        if hospital.has_icu:    hospital_facilities.append("ICU")
        if hospital.has_trauma: hospital_facilities.append("Trauma unit")
        fac_text = ", ".join(hospital_facilities) if hospital_facilities else "general beds"
        hospital_text = (
            f"{hospital.name} ({hospital.location}) was allocated because it has "
            f"{fac_text} and {hospital.beds_available} beds available."
        )
    else:
        hospital_text = "No hospital with adequate capacity found — manual allocation required."

    return f"{severity_texts.get(severity, '')} {ambulance_text} {hospital_text}"


def auto_assign_all_pending(emergency_requests, ambulances, hospitals):
    """
    AI auto-assigns all unassigned queued cases, sorted by priority score (High first).
    Returns list of assignment result dicts.
    """
    results = []
    # Sort by priority: High=1 first
    pending = sorted(
        [e for e in emergency_requests if e.status == 'queued' and not e.ambulance],
        key=lambda e: e.priority_score
    )
    available_ambs  = [a for a in ambulances if a.status == 'available']
    available_hosps = list(hospitals)

    for er in pending:
        ambulance = assign_ambulance(available_ambs)
        hospital  = allocate_hospital(available_hosps, er.severity)
        explanation = explain_decision(er.severity, ambulance, hospital, assigned_by='ai')

        update_fields = {
            'explanation': explanation,
            'assigned_by': 'ai',
            'status': 'en_route' if ambulance else 'queued',
        }
        if ambulance:
            update_fields['ambulance'] = ambulance
            available_ambs = [a for a in available_ambs if a.id != ambulance.id]
            Ambulance_model = ambulance.__class__
            Ambulance_model.objects.filter(pk=ambulance.pk).update(status='assigned')

        if hospital:
            update_fields['hospital'] = hospital
            hospital.beds_available = max(0, hospital.beds_available - 1)
            hospital.__class__.objects.filter(pk=hospital.pk).update(beds_available=hospital.beds_available)

        er.__class__.objects.filter(pk=er.pk).update(**update_fields)

        results.append({
            'case_id':     er.case_id,
            'patient':     er.patient_name,
            'severity':    er.severity,
            'ambulance':   ambulance.unit_id if ambulance else None,
            'hospital':    hospital.name     if hospital  else None,
            'explanation': explanation,
        })

    return results
