"use client";

import { useEffect, useState } from "react";

import { CategoryBadge, PriorityBadge, StatusBadge } from "@/components/ticket-badges";
import { Alert, AlertDescription } from "@/components/ui/alert";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import type { Ticket } from "@/lib/types";

const dateFormat = new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" });

interface TicketDetailDialogProps {
  ticketId: number | null;
  onClose: () => void;
}

/** Loads the ticket from GET /api/tickets/{id} each time it opens. */
export function TicketDetailDialog({ ticketId, onClose }: TicketDetailDialogProps) {
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (ticketId === null) return;
    let cancelled = false;
    api
      .getTicket(ticketId)
      .then((t) => !cancelled && setTicket(t))
      .catch((err) => !cancelled && setError(err instanceof Error ? err.message : "Failed to load"));
    return () => {
      cancelled = true;
      setTicket(null);
      setError(null);
    };
  }, [ticketId]);

  return (
    <Dialog open={ticketId !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-lg">
        {/* pr-8 keeps right-aligned (Arabic) titles clear of the close button. */}
        <DialogHeader className="pr-8">
          <DialogTitle dir="auto">{ticket?.title ?? `Ticket #${ticketId ?? ""}`}</DialogTitle>
          <DialogDescription>Ticket #{ticketId}</DialogDescription>
        </DialogHeader>

        {error && (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}

        {!ticket && !error && (
          <div className="grid gap-2">
            <Skeleton className="h-5 w-2/3" />
            <Skeleton className="h-20 w-full" />
          </div>
        )}

        {ticket && (
          <div className="grid gap-4 text-sm">
            <div className="flex flex-wrap gap-2">
              <CategoryBadge category={ticket.category} />
              <PriorityBadge priority={ticket.priority} />
              <StatusBadge status={ticket.status} />
            </div>
            <section className="grid gap-1">
              <h3 className="font-medium">AI summary</h3>
              <p className="text-muted-foreground">{ticket.ai_summary ?? "—"}</p>
            </section>
            <section className="grid gap-1">
              <h3 className="font-medium">Description</h3>
              <p dir="auto" className="whitespace-pre-wrap">
                {ticket.description}
              </p>
            </section>
            <p className="text-xs text-muted-foreground">
              Created {dateFormat.format(new Date(ticket.created_at))}
            </p>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
