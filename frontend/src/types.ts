export type Role = "admin" | "manager" | "engineer" | "client";

export interface User {
  id: number;
  username: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  engineer_id: number | null;
  client_id: number | null;
  created_at: string;
}

export interface Client {
  id: number;
  full_name: string;
  stage_name: string | null;
  phone: string | null;
  email: string | null;
  discount_percent: number;
  notes: string | null;
}

export interface Engineer {
  id: number;
  full_name: string;
  specialization: string;
  hourly_rate: string;
  is_active: boolean;
}

export interface Room {
  id: number;
  name: string;
  description: string | null;
  hourly_rate: string;
  capacity: number;
  is_active: boolean;
}

export interface Service {
  id: number;
  name: string;
  price: string;
  unit: "hour" | "track" | "fixed";
  is_active: boolean;
}

export type BookingStatus = "scheduled" | "confirmed" | "completed" | "cancelled";

export interface Booking {
  id: number;
  client_id: number;
  room_id: number;
  engineer_id: number | null;
  service_id: number | null;
  project_id: number | null;
  start_time: string;
  end_time: string;
  status: BookingStatus;
  total_cost: string;
  source: "staff" | "client";
  notes: string | null;
  client: { id: number; full_name: string; stage_name: string | null };
  room: { id: number; name: string };
  engineer: { id: number; full_name: string } | null;
  service: { id: number; name: string } | null;
  project: { id: number; title: string } | null;
}

export interface Quote {
  hours: number;
  room_cost: string;
  engineer_cost: string;
  service_cost: string;
  discount_percent: number;
  total_cost: string;
}

export type ProjectStatus = "planned" | "in_progress" | "mixing" | "mastering" | "completed" | "cancelled";
export type TrackStatus = "recording" | "editing" | "mixing" | "mastering" | "done";

export interface Track {
  id: number;
  project_id: number;
  position: number;
  title: string;
  duration_sec: number | null;
  status: TrackStatus;
}

export interface Project {
  id: number;
  title: string;
  client_id: number;
  engineer_id: number | null;
  genre: string | null;
  status: ProjectStatus;
  start_date: string | null;
  deadline: string | null;
  notes: string | null;
  client: { id: number; full_name: string; stage_name: string | null };
  engineer: { id: number; full_name: string } | null;
  tracks: Track[];
}
