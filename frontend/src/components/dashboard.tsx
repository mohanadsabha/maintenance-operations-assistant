"use client";

import { useState } from "react";

import { StatsCards } from "@/components/stats-cards";
import { TicketDetailDialog } from "@/components/ticket-detail-dialog";
import { TicketForm } from "@/components/ticket-form";
import { TicketsTable } from "@/components/tickets-table";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useDashboard } from "@/hooks/use-dashboard";

export function Dashboard() {
  const { page, setPage, tickets, stats, createTicket } = useDashboard();
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const total = tickets.data?.total ?? 0;

  return (
    <main className="mx-auto grid w-full max-w-6xl gap-6 px-4 py-8 sm:px-6">
      <StatsCards stats={stats.data} loading={stats.loading} />

      <div className="grid items-start gap-6 lg:grid-cols-[360px_1fr]">
        <Card>
          <CardHeader>
            <CardTitle>New ticket</CardTitle>
            <CardDescription>The AI assigns a category and writes a short summary.</CardDescription>
          </CardHeader>
          <CardContent>
            <TicketForm onSubmit={createTicket} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Tickets</CardTitle>
            <CardDescription>
              {total} {total === 1 ? "ticket" : "tickets"} · newest first
            </CardDescription>
          </CardHeader>
          <CardContent>
            {tickets.error ? (
              <Alert variant="destructive">
                <AlertDescription>{tickets.error}</AlertDescription>
              </Alert>
            ) : (
              <TicketsTable
                data={tickets.data}
                loading={tickets.loading}
                page={page}
                onPageChange={setPage}
                onSelect={setSelectedId}
              />
            )}
          </CardContent>
        </Card>
      </div>

      <TicketDetailDialog ticketId={selectedId} onClose={() => setSelectedId(null)} />
    </main>
  );
}
