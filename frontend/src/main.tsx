import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import type { ReactNode } from "react";
import { AuthProvider, useAuth } from "./auth";
import Layout from "./components/Layout";
import PortalLayout from "./components/PortalLayout";
import BookingsPage from "./pages/BookingsPage";
import DashboardPage from "./pages/DashboardPage";
import LoginPage from "./pages/LoginPage";
import { PortalBalancePage, PortalBookPage, PortalBookingsPage } from "./pages/PortalPages";
import ProjectsPage from "./pages/ProjectsPage";
import {
  ClientsPage, EngineersPage, EquipmentPage, PaymentsPage, RoomsPage, ServicesPage, UsersPage,
} from "./pages/ReferencePages";
import RegisterPage from "./pages/RegisterPage";
import ReportsPage from "./pages/ReportsPage";
import "./styles.css";

/** Staff and clients live in separate areas: each role is sent back to its own home page. */
function RequireAuth({ area, children }: { area: "staff" | "client"; children: ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="loading">Загрузка…</div>;
  if (!user) return <Navigate to="/login" replace />;
  const isClient = user.role === "client";
  if (isClient && area === "staff") return <Navigate to="/portal" replace />;
  if (!isClient && area === "client") return <Navigate to="/" replace />;
  return <>{children}</>;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/portal" element={<RequireAuth area="client"><PortalLayout /></RequireAuth>}>
            <Route index element={<PortalBookPage />} />
            <Route path="bookings" element={<PortalBookingsPage />} />
            <Route path="balance" element={<PortalBalancePage />} />
          </Route>
          <Route element={<RequireAuth area="staff"><Layout /></RequireAuth>}>
            <Route index element={<DashboardPage />} />
            <Route path="bookings" element={<BookingsPage />} />
            <Route path="projects" element={<ProjectsPage />} />
            <Route path="clients" element={<ClientsPage />} />
            <Route path="payments" element={<PaymentsPage />} />
            <Route path="rooms" element={<RoomsPage />} />
            <Route path="engineers" element={<EngineersPage />} />
            <Route path="equipment" element={<EquipmentPage />} />
            <Route path="services" element={<ServicesPage />} />
            <Route path="reports" element={<ReportsPage />} />
            <Route path="users" element={<UsersPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  </StrictMode>,
);
