"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";

import { CategoryBadge, PriorityBadge, StatusBadge } from "@/components/ticket-badges";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { TicketPage } from "@/lib/types";

const dateFormat = new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" });

interface TicketsTableProps {
  data: TicketPage | null;
  loading: boolean;
  page: number;
  onPageChange: (page: number) => void;
  onSelect: (ticketId: number) => void;
}

export function TicketsTable({ data, loading, page, onPageChange, onSelect }: TicketsTableProps) {
  if (loading && data === null) {
    return (
      <div className="grid gap-2">
        {Array.from({ length: 4 }, (_, i) => (
          <Skeleton key={i} className="h-10 w-full" />
        ))}
      </div>
    );
  }

  if (!data || data.items.length === 0) {
    return (
      <div className="py-12 text-center text-muted-foreground">
        <p className="font-medium">No tickets yet</p>
        <p className="text-sm">Submit the first maintenance request to get started.</p>
      </div>
    );
  }

  return (
    <div className="grid gap-3">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Ticket</TableHead>
            <TableHead>Category</TableHead>
            <TableHead>Priority</TableHead>
            <TableHead>Status</TableHead>
            <TableHead className="text-right">Created</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {data.items.map((ticket) => (
            <TableRow
              key={ticket.id}
              className="cursor-pointer"
              tabIndex={0}
              onClick={() => onSelect(ticket.id)}
              onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && onSelect(ticket.id)}
            >
              <TableCell className="max-w-72 whitespace-normal">
                <p dir="auto" className="font-medium">
                  {ticket.title}
                </p>
                {ticket.ai_summary && (
                  <p className="text-xs text-muted-foreground">{ticket.ai_summary}</p>
                )}
              </TableCell>
              <TableCell>
                <CategoryBadge category={ticket.category} />
              </TableCell>
              <TableCell>
                <PriorityBadge priority={ticket.priority} />
              </TableCell>
              <TableCell>
                <StatusBadge status={ticket.status} />
              </TableCell>
              <TableCell className="text-right text-xs text-muted-foreground">
                {dateFormat.format(new Date(ticket.created_at))}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>

      {data.pages > 1 && (
        <div className="flex items-center justify-end gap-2 text-sm text-muted-foreground">
          <span>
            Page {page} of {data.pages}
          </span>
          <Button
            variant="outline"
            size="icon-sm"
            aria-label="Previous page"
            disabled={page <= 1}
            onClick={() => onPageChange(page - 1)}
          >
            <ChevronLeft />
          </Button>
          <Button
            variant="outline"
            size="icon-sm"
            aria-label="Next page"
            disabled={page >= data.pages}
            onClick={() => onPageChange(page + 1)}
          >
            <ChevronRight />
          </Button>
        </div>
      )}
    </div>
  );
}
