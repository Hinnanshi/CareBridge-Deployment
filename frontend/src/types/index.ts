export type UserRole = 'patient' | 'doctor' | 'staff';
export type Language = 'en' | 'hi';

export interface UserSummary {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  preferred_language: Language;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: UserSummary;
  patient_id?: number | null;
  doctor_id?: number | null;
  staff_id?: number | null;
}

export interface PatientProfile {
  id: number;
  user_id: number;
  uhid: string;
  full_name: string;
  age: number;
  gender: string;
  phone: string;
  address?: string | null;
  emergency_contact?: string | null;
  blood_group?: string | null;
  existing_conditions: string[];
  previous_surgeries: string[];
  current_medications: string[];
  known_allergies: string[];
  family_history?: string | null;
  created_at: string;
}

export interface MedicineItem {
  name: string;
  strength?: string;
  dosage: string;
  frequency: string;
  duration?: string;
  verification_status?: string;
  status: string;
}

export interface InvestigationItem {
  name: string;
  value: string;
  unit: string;
  reference_range: string;
  status: string;
}

export interface PatientOcrMetadata {
  opd_number?: string | null;
  patient_id?: string | null;
  age?: string | null;
  sex?: string | null;
  diagnosis?: string | null;
  doctor_name?: string | null;
}

export interface ExtractedMedicalData {
  id: number;
  document_id: number;
  raw_ocr_text: string;
  ocr_engine_used: string;
  patient_name_extracted?: string | null;
  document_date_extracted?: string | null;
  patient_metadata?: PatientOcrMetadata;
  medicines: MedicineItem[];
  investigations: InvestigationItem[];
  uncertain_fields: string[];
  verification_status: 'NEEDS_VERIFICATION' | 'VERIFIED';
  verified_by_user_id?: number | null;
  verified_at?: string | null;
}

export interface MedicalDocument {
  id: number;
  patient_id: number;
  visit_id?: number | null;
  document_type: string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  ocr_status: string;
  created_at: string;
  extracted_data?: ExtractedMedicalData | null;
}

export interface TriageAlert {
  id: number;
  visit_id: number;
  patient_id: number;
  patient_name?: string | null;
  uhid?: string | null;
  rule_code: string;
  alert_level: 'RED' | 'AMBER' | 'GREEN';
  triggering_symptoms: string[];
  matched_rule_title: string;
  explanation: string;
  recommended_action: string;
  disclaimer: string;
  status: 'ACTIVE' | 'ACKNOWLEDGED' | 'RESOLVED';
  acknowledged_by_user_id?: number | null;
  acknowledged_at?: string | null;
  acknowledgement_note?: string | null;
  created_at: string;
}

export interface ClinicalSummary {
  id: number;
  visit_id: number;
  patient_id: number;
  generation_method: string;
  status: 'DRAFT' | 'EDITED' | 'VERIFIED';
  chief_complaint: string;
  history_of_present_illness: string;
  past_medical_history: string;
  current_medications: string;
  known_allergies: string;
  key_investigations: string;
  relevant_previous_records: string;
  red_flag_information: string;
  doctor_notes?: string | null;
  is_ai_draft: boolean;
  verified_by_doctor_id?: number | null;
  verified_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface QueueDoctor {
  id: number;
  full_name: string;
  specialization: string;
  department: string;
}

export interface QueueToken {
  id: number;
  visit_id: number;
  patient_id: number;
  doctor_id?: number | null;
  doctor_name?: string | null;
  department?: string | null;
  patient_name?: string | null;
  uhid?: string | null;
  chief_complaint?: string | null;
  triage_level?: string | null;
  token_number: string;
  sequence_number: number;
  priority_level: number;
  status: string;
  assigned_room: string;
  patients_ahead: number;
  estimated_wait_minutes: number;
  estimate_label: string;
  is_priority_escalated: boolean;
  called_at?: string | null;
  completed_at?: string | null;
  created_at: string;
}

export interface QuestionnaireConfig {
  disclaimer: { en: string; hi: string };
  complaints: Array<{
    key: string;
    label: { en: string; hi: string };
    associated_symptoms: Array<{ key: string; label: { en: string; hi: string } }>;
    followups: Array<{
      id: string;
      question: { en: string; hi: string };
      type: 'select' | 'text';
      options?: Array<{ value: string; label: { en: string; hi: string } }>;
    }>;
  }>;
  durations: Array<{ value: string; label: { en: string; hi: string } }>;
  severities: Array<{ value: string; label: { en: string; hi: string } }>;
}
