import { IUserLite } from "./users";

export interface IInstance {
  instance_name: string;
  version: string;
  is_telemetry_enabled: boolean;
  telemetry_available: boolean;
  is_activated: boolean;
  is_setup_done: boolean;
  is_signup_screen_visited: boolean;
}

export interface IInstanceConfiguration {
  key: string;
  category: string;
  value: string;
  is_encrypted: boolean;
  configured: boolean;
}

export interface IFormattedInstanceConfiguration {
  [key: string]: string;
}

export interface IInstanceAdmin {
  id: string;
  instance: string;
  role: number;
  user: string | null;
  user_detail:
    | (Pick<IUserLite, "id" | "display_name"> & { email: string })
    | null;
}
