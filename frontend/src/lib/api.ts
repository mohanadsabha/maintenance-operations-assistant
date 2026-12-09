import type { Stats, Ticket, TicketCreate, TicketPage } from "@/lib/types";

// Local default; set NEXT_PUBLIC_API_URL="" for a same-origin deploy (Phase 8).
const BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const READ_TIMEOUT_MS = 15_000;
// Creating a ticket waits for the AI: at most 2 attempts x LLM_TIMEOUT_S (20s), plus margin.
const CREATE_TIMEOUT_MS = 60_000;

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init: RequestInit = {}, timeoutMs = READ_TIMEOUT_MS): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...init.headers },
      signal: AbortSignal.timeout(timeoutMs),
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "TimeoutError") {
      throw new ApiError("The API took too long to respond. Is the database running?", 0);
    }
    throw new ApiError("Cannot reach the API. Is the backend running?", 0);
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = typeof body?.detail === "string" ? body.detail : response.statusText;
    throw new ApiError(detail || `Request failed (${response.status})`, response.status);
  }
  return response.json() as Promise<T>;
}

export const api = {
  listTickets: (skip: number, limit: number) =>
    request<TicketPage>(`/api/tickets?skip=${skip}&limit=${limit}`),
  getTicket: (id: number) => request<Ticket>(`/api/tickets/${id}`),
  createTicket: (body: TicketCreate) =>
    request<Ticket>("/api/tickets", { method: "POST", body: JSON.stringify(body) }, CREATE_TIMEOUT_MS),
  getStats: () => request<Stats>("/api/stats"),
};
