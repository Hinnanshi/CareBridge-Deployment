"""
Configurable adaptive symptom questionnaire configuration (English & Hindi).
Uses a structured, clinician-reviewable schema rather than unrestricted LLM question generation.
"""

QUESTIONNAIRE_CONFIG = {
    "disclaimer": {
        "en": "CareBridge collects pre-consultation history to assist your doctor. It does not diagnose conditions or prescribe medicines.",
        "hi": "CareBridge आपके डॉक्टर की सहायता के लिए परामर्श-पूर्व स्वास्थ्य जानकारी एकत्र करता है। यह किसी बीमारी का निदान नहीं करता और न ही दवाइयाँ लिखता है।",
    },
    "complaints": [
        {
            "key": "chest_discomfort",
            "label": {"en": "Chest discomfort / chest pain", "hi": "सीने में बेचैनी / सीने में दर्द"},
            "associated_symptoms": [
                {"key": "shortness_of_breath", "label": {"en": "Shortness of breath", "hi": "सांस फूलना"}},
                {"key": "sweating", "label": {"en": "Profuse sweating", "hi": "अत्यधिक पसीना आना"}},
                {"key": "left_arm_jaw_pain", "label": {"en": "Pain spreading to left arm or jaw", "hi": "बाएं हाथ या जबड़े में दर्द फैलना"}},
                {"key": "dizziness", "label": {"en": "Dizziness or lightheadedness", "hi": "चक्कर आना"}},
                {"key": "palpitations", "label": {"en": "Fast or irregular heartbeat", "hi": "दिल की धड़कन तेज होना"}},
                {"key": "nausea", "label": {"en": "Nausea or vomiting", "hi": "मतली या उल्टी"}},
            ],
            "followups": [
                {
                    "id": "pain_character",
                    "question": {"en": "How does the discomfort feel?", "hi": "सीने में बेचैनी कैसी महसूस हो रही है?"},
                    "type": "select",
                    "options": [
                        {"value": "pressure_tightness", "label": {"en": "Pressure, heaviness, or tightness", "hi": "दबाव या भारीपन"}},
                        {"value": "sharp_stabbing", "label": {"en": "Sharp or stabbing", "hi": "तेज या चुभने जैसा दर्द"}},
                        {"value": "burning", "label": {"en": "Burning sensation", "hi": "जलन जैसा महसूस होना"}},
                    ],
                },
                {
                    "id": "worse_on_exertion",
                    "question": {"en": "Does it worsen on walking or exertion?", "hi": "क्या चलने या मेहनत करने पर यह बढ़ता है?"},
                    "type": "select",
                    "options": [
                        {"value": "yes", "label": {"en": "Yes", "hi": "हाँ"}},
                        {"value": "no", "label": {"en": "No", "hi": "नहीं"}},
                        {"value": "unsure", "label": {"en": "Not sure", "hi": "पता नहीं"}},
                    ],
                },
            ],
        },
        {
            "key": "fever",
            "label": {"en": "Fever", "hi": "बुखार"},
            "associated_symptoms": [
                {"key": "chills", "label": {"en": "Chills or shivering", "hi": "ठंड लगना या कंपकंपी"}},
                {"key": "cough", "label": {"en": "Cough", "hi": "खांसी"}},
                {"key": "sore_throat", "label": {"en": "Sore throat", "hi": "गले में खराश"}},
                {"key": "body_ache", "label": {"en": "Body ache or joint pain", "hi": "शरीर या जोड़ों में दर्द"}},
                {"key": "headache", "label": {"en": "Severe headache", "hi": "तेज सिरदर्द"}},
                {"key": "rash", "label": {"en": "Skin rash", "hi": "त्वचा पर दाने"}},
                {"key": "shortness_of_breath", "label": {"en": "Shortness of breath", "hi": "सांस फूलना"}},
                {"key": "confusion", "label": {"en": "Confusion or extreme drowsiness", "hi": "भ्रम या अत्यधिक सुस्ती"}},
            ],
            "followups": [
                {
                    "id": "temperature_f",
                    "question": {"en": "Measured temperature (if known, e.g., 101.4 °F)", "hi": "यदि मापा हो तो तापमान (उदा. 101.4 °F)"},
                    "type": "text",
                },
                {
                    "id": "fever_pattern",
                    "question": {"en": "Fever pattern", "hi": "बुखार आने का तरीका"},
                    "type": "select",
                    "options": [
                        {"value": "continuous", "label": {"en": "Continuous", "hi": "लगातार बना रहता है"}},
                        {"value": "evening_rise", "label": {"en": "Rises in evening / night", "hi": "शाम या रात को बढ़ता है"}},
                        {"value": "intermittent", "label": {"en": "Comes and goes", "hi": "आता-जाता रहता है"}},
                    ],
                },
            ],
        },
        {
            "key": "breathing_difficulty",
            "label": {"en": "Breathing difficulty / shortness of breath", "hi": "सांस लेने में कठिनाई / सांस फूलना"},
            "associated_symptoms": [
                {"key": "shortness_of_breath", "label": {"en": "Shortness of breath at rest", "hi": "आराम की अवस्था में भी सांस फूलना"}},
                {"key": "chest_discomfort", "label": {"en": "Chest tightness or discomfort", "hi": "सीने में जकड़न या बेचैनी"}},
                {"key": "wheezing", "label": {"en": "Wheezing sound", "hi": "सांस लेते समय घरघराहट"}},
                {"key": "bluish_lips", "label": {"en": "Bluish lips or fingertips", "hi": "होंठ या उंगलियों का नीला पड़ना"}},
                {"key": "cough", "label": {"en": "Persistent cough", "hi": "लगातार खांसी"}},
            ],
            "followups": [
                {
                    "id": "onset",
                    "question": {"en": "How did it start?", "hi": "यह समस्या कैसे शुरू हुई?"},
                    "type": "select",
                    "options": [
                        {"value": "sudden", "label": {"en": "Suddenly", "hi": "अचानक"}},
                        {"value": "gradual", "label": {"en": "Gradually over days", "hi": "धीरे-धीरे कुछ दिनों में"}},
                    ],
                },
                {
                    "id": "spo2_reading",
                    "question": {"en": "Pulse oximeter reading (SpO2 %, if checked)", "hi": "पल्स ऑक्सीमीटर रीडिंग (SpO2 %, यदि जांची हो)"},
                    "type": "text",
                },
            ],
        },
        {
            "key": "abdominal_pain",
            "label": {"en": "Abdominal / stomach pain", "hi": "पेट दर्द"},
            "associated_symptoms": [
                {"key": "persistent_vomiting", "label": {"en": "Repeated vomiting", "hi": "बार-बार उल्टी होना"}},
                {"key": "fever", "label": {"en": "Fever", "hi": "बुखार"}},
                {"key": "diarrhea", "label": {"en": "Loose motions / diarrhea", "hi": "दस्त"}},
                {"key": "blood_in_stool_vomit", "label": {"en": "Blood in stool or vomit", "hi": "मल या उल्टी में खून"}},
                {"key": "acidity_bloating", "label": {"en": "Acidity or bloating", "hi": "एसिडिटी या पेट फूलना"}},
            ],
            "followups": [
                {
                    "id": "pain_location",
                    "question": {"en": "Where is the pain located?", "hi": "दर्द पेट के किस हिस्से में है?"},
                    "type": "select",
                    "options": [
                        {"value": "upper", "label": {"en": "Upper abdomen", "hi": "ऊपरी पेट"}},
                        {"value": "lower_right", "label": {"en": "Lower right side", "hi": "निचला दायां हिस्सा"}},
                        {"value": "generalized", "label": {"en": "All over abdomen", "hi": "पूरे पेट में"}},
                    ],
                },
            ],
        },
        {
            "key": "headache_dizziness",
            "label": {"en": "Headache or dizziness", "hi": "सिरदर्द या चक्कर आना"},
            "associated_symptoms": [
                {"key": "vision_changes", "label": {"en": "Blurred or double vision", "hi": "धुंधला या दोहरा दिखाई देना"}},
                {"key": "weakness_numbness", "label": {"en": "Weakness or numbness on one side", "hi": "एक तरफ कमजोरी या सुन्नपन"}},
                {"key": "slurred_speech", "label": {"en": "Difficulty speaking", "hi": "बोलने में कठिनाई"}},
                {"key": "fainting", "label": {"en": "Fainting episode", "hi": "बेहोशी आना"}},
                {"key": "nausea", "label": {"en": "Nausea or vomiting", "hi": "मतली या उल्टी"}},
            ],
            "followups": [
                {
                    "id": "sudden_severe",
                    "question": {"en": "Did the headache start suddenly and severely?", "hi": "क्या सिरदर्द अचानक और बहुत तेज शुरू हुआ?"},
                    "type": "select",
                    "options": [
                        {"value": "yes", "label": {"en": "Yes", "hi": "हाँ"}},
                        {"value": "no", "label": {"en": "No", "hi": "नहीं"}},
                    ],
                },
            ],
        },
        {
            "key": "cough_cold",
            "label": {"en": "Cough, cold, or throat discomfort", "hi": "खांसी, जुकाम या गले में तकलीफ"},
            "associated_symptoms": [
                {"key": "fever", "label": {"en": "Fever", "hi": "बुखार"}},
                {"key": "sore_throat", "label": {"en": "Sore throat", "hi": "गले में खराश"}},
                {"key": "shortness_of_breath", "label": {"en": "Shortness of breath", "hi": "सांस फूलना"}},
                {"key": "sputum", "label": {"en": "Phlegm / sputum", "hi": "बलगम आना"}},
                {"key": "body_ache", "label": {"en": "Fatigue or body ache", "hi": "थकान या बदन दर्द"}},
            ],
            "followups": [
                {
                    "id": "cough_type",
                    "question": {"en": "Type of cough", "hi": "खांसी का प्रकार"},
                    "type": "select",
                    "options": [
                        {"value": "dry", "label": {"en": "Dry cough", "hi": "सूखी खांसी"}},
                        {"value": "productive", "label": {"en": "With phlegm / mucus", "hi": "बलगम वाली खांसी"}},
                    ],
                },
            ],
        },
        {
            "key": "general_followup",
            "label": {"en": "Routine follow-up / other complaint", "hi": "नियमित जांच / अन्य समस्या"},
            "associated_symptoms": [
                {"key": "fatigue", "label": {"en": "General weakness or fatigue", "hi": "सामान्य कमजोरी या थकान"}},
                {"key": "appetite_loss", "label": {"en": "Loss of appetite", "hi": "भूख न लगना"}},
                {"key": "sleep_issue", "label": {"en": "Sleep disturbance", "hi": "नींद की समस्या"}},
                {"key": "shortness_of_breath", "label": {"en": "Shortness of breath", "hi": "सांस फूलना"}},
            ],
            "followups": [
                {
                    "id": "visit_purpose",
                    "question": {"en": "Primary reason for today's visit", "hi": "आज आने का मुख्य कारण"},
                    "type": "text",
                },
            ],
        },
    ],
    "durations": [
        {"value": "Today (< 24 hours)", "label": {"en": "Today (< 24 hours)", "hi": "आज (24 घंटे से कम)"}},
        {"value": "1-2 days", "label": {"en": "1–2 days", "hi": "1–2 दिन"}},
        {"value": "3 days", "label": {"en": "3 days", "hi": "3 दिन"}},
        {"value": "4-7 days", "label": {"en": "4–7 days", "hi": "4–7 दिन"}},
        {"value": "1-4 weeks", "label": {"en": "1–4 weeks", "hi": "1–4 सप्ताह"}},
        {"value": "More than 1 month", "label": {"en": "More than 1 month", "hi": "1 महीने से अधिक"}},
    ],
    "severities": [
        {"value": "Mild", "label": {"en": "Mild", "hi": "हल्का"}},
        {"value": "Moderate", "label": {"en": "Moderate", "hi": "मध्यम"}},
        {"value": "Severe", "label": {"en": "Severe", "hi": "गंभीर"}},
    ],
}


def get_complaint_label(key_or_text: str, lang: str = "en") -> str:
    norm = key_or_text.strip().lower()
    for c in QUESTIONNAIRE_CONFIG["complaints"]:
        if c["key"] == norm or c["label"]["en"].lower() == norm or c["label"]["hi"].lower() == norm:
            return c["label"].get(lang, c["label"]["en"])
    return key_or_text


def get_symptom_label(key_or_text: str, lang: str = "en") -> str:
    norm = key_or_text.strip().lower()
    for c in QUESTIONNAIRE_CONFIG["complaints"]:
        for sym in c["associated_symptoms"]:
            if sym["key"] == norm or sym["label"]["en"].lower() == norm or sym["label"]["hi"].lower() == norm:
                return sym["label"].get(lang, sym["label"]["en"])
    return key_or_text
