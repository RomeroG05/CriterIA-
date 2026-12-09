import fs from "node:fs";
import path from "node:path";
import { removeTestUser } from "./django";

export default function globalTeardown() {
  removeTestUser();
  fs.rmSync(path.join(import.meta.dirname, ".auth"), { recursive: true, force: true });
}
