import fs from "node:fs";
import path from "node:path";
import type { FullConfig } from "@playwright/test";
import { createSession } from "./django";

export const AUTH_FILE = path.join(import.meta.dirname, ".auth", "usuario.json");
/** Invitado que ya vio la presentación (/inicio/): sin esta cookie, su primera visita a `/` lleva allí. */
export const GUEST_FILE = path.join(import.meta.dirname, ".auth", "invitado.json");

export default function globalSetup(config: FullConfig) {
  const { hostname } = new URL(config.projects[0]!.use.baseURL!);
  fs.mkdirSync(path.dirname(AUTH_FILE), { recursive: true });
  const state = {
    cookies: [{ name: "sessionid", value: createSession(), domain: hostname, path: "/", expires: -1, httpOnly: true, secure: false, sameSite: "Lax" }],
    origins: [],
  };
  fs.writeFileSync(AUTH_FILE, JSON.stringify(state));
  const seen = { name: "criteria_inicio", value: "1", domain: hostname, path: "/", expires: -1, httpOnly: true, secure: false, sameSite: "Lax" };
  fs.writeFileSync(GUEST_FILE, JSON.stringify({ cookies: [seen], origins: [] }));
}
