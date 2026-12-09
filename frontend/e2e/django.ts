// Acceso al Django del proyecto para preparar y limpiar las pruebas sin pasar por formularios de contraseña:
// el usuario de prueba no tiene contraseña utilizable y su sesión se crea directamente.
import { execFileSync } from "node:child_process";
import path from "node:path";

const root = path.resolve(import.meta.dirname, "..", "..");
const python = path.join(root, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
export const E2E_EMAIL = "e2e@criteria.test";

function shell(code: string): string {
  return execFileSync(python, ["manage.py", "shell", "-c", code], {
    cwd: root,
    encoding: "utf-8",
    env: { ...process.env, OLLAMA_WARMUP: "false", PYTHONIOENCODING: "utf-8" },
  }).trim();
}

/** Crea (o reutiliza) el usuario de prueba y devuelve la clave de una sesión iniciada. */
export function createSession(): string {
  const output = shell(`
from importlib import import_module
from django.conf import settings
from django.contrib.auth import BACKEND_SESSION_KEY, HASH_SESSION_KEY, SESSION_KEY, get_user_model
User = get_user_model()
user = User.objects.filter(email="${E2E_EMAIL}").first()
if user is None:
    user = User(email="${E2E_EMAIL}", first_name="Prueba", last_name="E2E")
    user.set_unusable_password()
    user.save()
store = import_module(settings.SESSION_ENGINE).SessionStore()
store[SESSION_KEY] = str(user.pk)
store[BACKEND_SESSION_KEY] = "django.contrib.auth.backends.ModelBackend"
store[HASH_SESSION_KEY] = user.get_session_auth_hash()
store.create()
print("SESSION=" + store.session_key)
`);
  const key = output.match(/SESSION=(\w+)/)?.[1];
  if (!key) throw new Error(`No se pudo crear la sesión de prueba:\n${output}`);
  return key;
}

/** Borra el usuario de prueba con sus conversaciones (en cascada). */
export function removeTestUser(): void {
  shell(`
from django.contrib.auth import get_user_model
get_user_model().objects.filter(email="${E2E_EMAIL}").delete()
`);
}
