// Mirrors backend/app/schemas.py.

export const PRIORITIES = ["Low", "Medium", "High"] as const;
export type Priority = (typeof PRIORITIES)[number];

export type Status = "Pending" | "In Progress" | "Completed";

export interface Ticket {
  id: number;
  title: string;
  description: string;
  priority: Priority;
  status: Status;
  category: string | null;
  ai_summary: string | null;
  created_at: string;
  updated_at: string;
}

export interface TicketCreate {
  title: string;
  description: string;
  priority: Priority;
}

export interface TicketPage {
  items: Ticket[];
  total: number;
  page: number;
  pages: number;
}

export interface Stats {
  total_tickets: number;
  most_common_category: string | null;
  high_priority_count: number;
}
