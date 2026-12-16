export type Priority = "HIGH" | "MEDIUM" | "OK";

export interface QueueRow {
  Priority: Priority;
  Flags: string;
  PO: string;
  "Vendor ID": string;
  Vendor: string;
  Line: number;
  "Beacon PN": string;
  "PO qty": number;
  "Confirmed qty": number | null;
  "PO unit price": number;
  "Confirmed unit price": string;
  Currency: string;
  "Required date": string;
  "Confirmed date": string;
  "Promise text": string;
  "Vendor PN": string;
  "Source PDF": string;
  "Buyer action": string;
}

export interface DocumentRow {
  PDF: string;
  "Vendor ID": string;
  PO: string;
  Type: string;
  Date: string;
  "Parsed lines": number;
  Extraction: string;
  Note: string;
}

export interface MappingRow {
  "Vendor ID": string;
  "Vendor PN": string;
  "Beacon PN": string;
  Status: string;
  "Evidence PDF": string;
}

export interface QueueReport {
  rows: QueueRow[];
  documents: DocumentRow[];
  mappings: MappingRow[];
}

export interface ScoreRow {
  vendor_id: string;
  vendor: string;
  value: number;
  due_lines: number;
  due_qty: number;
  ontime_qty: number;
  on_time: number | null;
  net_qty: number;
  filled: number;
  late_lines: number;
  late_value: number;
  confirmed: number;
  late_promises: number;
  late_promise_pct: number;
  reversal_value: number;
}

export interface PerformanceReport {
  asof: string | null;
  monthly: { month: string; value: number }[];
  scorecard: ScoreRow[];
  focus_vendor_id: string | null;
  total_value: number;
}
