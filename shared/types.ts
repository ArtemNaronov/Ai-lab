/** Shared types between Electron, React, and backend contracts */

export interface SpellcheckMistake {
  original: string;
  corrected: string;
  type: string;
}

export interface SpellcheckRequest {
  text: string;
}

export interface SpellcheckResponse {
  corrected_text: string;
  mistakes: SpellcheckMistake[];
  char_count: number;
  chunks_count: number;
  sources: string[];
  ai_status: "used" | "failed" | "disabled";
  ai_error?: string;
}

export interface ScheduleBreak {
  after_animal: number;
  duration_minutes: number;
}

export interface ScheduleRequest {
  start_time: string;
  animals_count: number;
  interval_minutes: number;
  breaks: ScheduleBreak[];
}

export interface ScheduleSlot {
  animal_index: number;
  scheduled_at: string;
}

export interface ScheduleResponse {
  slots: ScheduleSlot[];
}

export interface ScheduleExportRequest {
  filename: string;
  slots: ScheduleSlot[];
}

export interface PdfExtractRequest {
  filename: string;
  content_base64: string;
}

export interface DocumentCard {
  document_type: string;
  authority: string;
  order_number: string;
  order_date: string;
  drug_name: string;
  applicant: string;
}

export interface TaskItem {
  responsible: string;
  task: string;
  deadline: string | null;
  status: string;
}

export interface DeadlineItem {
  date: string;
  drug_name: string;
  task: string;
}

export interface PdfExtractResponse {
  document: DocumentCard;
  tasks: TaskItem[];
  deadlines: DeadlineItem[];
  risks: string[];
  raw_text_preview: string;
  extraction_mode: string;
}

export interface PdfExportRequest {
  filename: string;
  document: DocumentCard;
  tasks: TaskItem[];
  deadlines: DeadlineItem[];
  risks: string[];
}

export type AppPage = "spellcheck" | "schedule" | "pdf-extract";
