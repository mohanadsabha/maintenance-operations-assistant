"use client";

import { useCallback, useEffect, useState } from "react";

import { api } from "@/lib/api";
import type { Stats, Ticket, TicketCreate, TicketPage } from "@/lib/types";

export const PAGE_SIZE = 8;

/** A fetch result tagged with the request it answers; loading is derived, not stored. */
interface Result<T> {
  key: string | null;
  data: T | null;
  error: string | null;
}

const empty = { key: null, data: null, error: null };

function message(err: unknown): string {
  return err instanceof Error ? err.message : "Something went wrong";
}

function useFetch<T>(key: string, load: () => Promise<T>) {
  const [result, setResult] = useState<Result<T>>(empty);

  useEffect(() => {
    let cancelled = false;
    load()
      .then((data) => !cancelled && setResult({ key, data, error: null }))
      // Keep the previous data on error so the UI does not blank out.
      .catch((err) => !cancelled && setResult((r) => ({ key, data: r.data, error: message(err) })));
    return () => {
      cancelled = true;
    };
    // `key` encodes every input of `load`.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  return { data: result.data, error: result.error, loading: result.key !== key };
}

/** Tickets (paginated) + stats, refreshed together after a ticket is created. */
export function useDashboard() {
  const [page, setPage] = useState(1);
  const [version, setVersion] = useState(0);

  const tickets = useFetch<TicketPage>(`${page}:${version}`, () =>
    api.listTickets((page - 1) * PAGE_SIZE, PAGE_SIZE),
  );
  const stats = useFetch<Stats>(String(version), api.getStats);

  const createTicket = useCallback(async (body: TicketCreate): Promise<Ticket> => {
    const ticket = await api.createTicket(body);
    setPage(1); // newest first, so the new ticket is on page 1
    setVersion((v) => v + 1);
    return ticket;
  }, []);

  return { page, setPage, tickets, stats, createTicket };
}
