import { StrictMode, Suspense, lazy, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, NavLink, Outlet, Route, Routes } from "react-router";
import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { api } from "./api";
import { AuthProvider, PasswordDialog, useAuth } from "./auth";
import { CurrencyProvider, DraftProvider, Icon, Spinner, ToastProvider } from "./lib";
// Each page loads when it is first opened (the map library is only needed on some pages).
const Dashboard = lazy(() => import("./pages/Dashboard"));
const Planner = lazy(() => import("./pages/Planner"));
const Quotations = lazy(() => import("./pages/Quotations"));
const RoutePlanner = lazy(() => import("./pages/RoutePlanner"));
const BookingsPage = lazy(() => import("./pages/BookingsPage"));
const FinancePage = lazy(() => import("./pages/FinancePage"));
const ModelsPage = lazy(() => import("./pages/ModelsPage"));
const StaffPage = lazy(() => import("./pages/StaffPage"));
import "./styles.css";

const NAV: [string, [string, string, string][]][] = [
  ["Overview", [["/", "grid", "Dashboard"]]],
  ["Transport & Pricing", [
    ["/planner", "calc", "Travel Budget Planner"],
    ["/quotes", "file", "Quotations"],
    ["/route", "map", "Route Planner"],
    ["/bookings", "book", "Bookings"],
    ["/finance", "chart", "Financial Dashboard"],
  ]],
  ["System", [["/model", "cpu", "Model Evaluation"], ["/staff", "users", "Staff accounts"]]],
];

function Shell() {
  const { staff, signOut } = useAuth();
  const [pwOpen, setPwOpen] = useState(false);
  const health = useQuery({ queryKey: ["health"], queryFn: api.health, refetchInterval: 15_000, retry: false });
  const quotes = useQuery({ queryKey: ["quotes"], queryFn: api.quotes, retry: false });
  // New booking requests from the mobile app; checked every 30 s so staff see them quickly.
  const pendingQ = useQuery({ queryKey: ["bookings", "pending"], queryFn: () => api.bookings({ status: "Pending" }), refetchInterval: 30_000, retry: false });
  const sent = quotes.data?.filter(q => q.status === "Sent").length ?? 0;
  const pending = pendingQ.data?.length ?? 0;
  const admin = staff?.role === "Admin";
  return (
    <>
      <header className="top">
        <div className="brand">
          <img src={import.meta.env.BASE_URL + "logo.jpg"} alt="CeylonGo logo" />
          <div>CeylonGo for Business<div className="badge">Transport cost prediction & booking · Component 1</div></div>
        </div>
        <div className="status" title={health.data ? `Model: ${health.data.model}` : "Start the backend with start-backend.bat"}>
          <span className={"dot " + (health.isSuccess ? "ok" : health.isError ? "bad" : "")} />
          {health.isSuccess ? "Server connected" : health.isError ? "Server offline" : "Connecting…"}
        </div>
      </header>
      <div className="wa">
        <nav className="side" aria-label="Web app navigation">
          {NAV.map(([group, items]) => (
            <div key={group} style={{ display: "contents" }}>
              <h5>{group}</h5>
              {items.filter(([to]) => to !== "/staff" || admin).map(([to, icon, label]) => (
                <NavLink key={to} to={to} end={to === "/"}>
                  <Icon name={icon} />{label}
                  {to === "/quotes" && sent > 0 && <span className="cnt" title="Sent, waiting for the client">{sent}</span>}
                  {to === "/bookings" && pending > 0 && <span className="cnt" title="New booking requests from the mobile app">{pending}</span>}
                </NavLink>
              ))}
            </div>
          ))}
          <div className="sfoot">
            <div className="who">
              <div className="k">Signed in as</div><b>{staff?.full_name}</b><div className="k">@{staff?.username} · {staff?.role === "Admin" ? "Administrator" : "Staff"}</div>
              <button onClick={() => setPwOpen(true)}><Icon name="lock" size={15} /> Change password</button>
              <button onClick={signOut}><Icon name="logout" size={15} /> Sign out</button>
            </div>
          </div>
        </nav>
        <main className="main">
          {health.isError && (
            <div className="banner err"><Icon name="alert" /> Can't reach the CeylonGo server. Start it by double-clicking <b>start-backend.bat</b> in the project folder.</div>
          )}
          <Suspense fallback={<div className="empty"><Spinner /></div>}><Outlet /></Suspense>
        </main>
      </div>
      {pwOpen && <PasswordDialog onClose={() => setPwOpen(false)} />}
    </>
  );
}

const client = new QueryClient({ defaultOptions: { queries: { refetchOnWindowFocus: false, retry: 1 } } });

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <ToastProvider>
        <CurrencyProvider>
          <AuthProvider>
          <DraftProvider>
            <BrowserRouter basename={import.meta.env.BASE_URL.replace(/\/$/, "")}>
              <Routes>
                <Route element={<Shell />}>
                  <Route index element={<Dashboard />} />
                  <Route path="planner" element={<Planner />} />
                  <Route path="quotes" element={<Quotations />} />
                  <Route path="route" element={<RoutePlanner />} />
                  <Route path="bookings" element={<BookingsPage />} />
                  <Route path="finance" element={<FinancePage />} />
                  <Route path="model" element={<ModelsPage />} />
                  <Route path="staff" element={<StaffPage />} />
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Route>
              </Routes>
            </BrowserRouter>
          </DraftProvider>
          </AuthProvider>
        </CurrencyProvider>
      </ToastProvider>
    </QueryClientProvider>
  </StrictMode>,
);
