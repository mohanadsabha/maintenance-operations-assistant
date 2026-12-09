import { Dashboard } from "@/components/dashboard";

export default function Home() {
  return (
    <>
      <header className="border-b bg-background">
        <div className="mx-auto flex h-14 max-w-6xl items-center px-4 sm:px-6">
          <h1 className="font-semibold">Maintenance Operations Assistant</h1>
        </div>
      </header>
      <Dashboard />
    </>
  );
}
