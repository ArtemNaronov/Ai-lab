import { app } from "electron";
import { spawn, type ChildProcess } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";

const BACKEND_PORT = 8000;
const HEALTH_URL = `http://127.0.0.1:${BACKEND_PORT}/api/health`;

let backendProcess: ChildProcess | null = null;

function backendDirectory(): string {
  if (app.isPackaged) {
    return path.join(process.resourcesPath, "backend");
  }
  return path.join(__dirname, "..", "..", "backend");
}

function backendExecutable(): string {
  const dir = backendDirectory();
  const name = process.platform === "win32" ? "ai-lab-backend.exe" : "ai-lab-backend";
  return path.join(dir, name);
}

function ensureUserEnvFile(): string {
  const userEnv = path.join(app.getPath("userData"), ".env");
  if (fs.existsSync(userEnv)) {
    return userEnv;
  }

  const candidates = [
    path.join(backendDirectory(), ".env.example"),
    path.join(process.resourcesPath, "backend", ".env.example"),
  ];

  for (const example of candidates) {
    if (fs.existsSync(example)) {
      fs.mkdirSync(path.dirname(userEnv), { recursive: true });
      fs.copyFileSync(example, userEnv);
      return userEnv;
    }
  }

  return userEnv;
}

function waitForBackend(timeoutMs = 60_000): Promise<void> {
  const started = Date.now();

  return new Promise((resolve, reject) => {
    const attempt = () => {
      const req = http.get(HEALTH_URL, (res) => {
        res.resume();
        if (res.statusCode === 200) {
          resolve();
          return;
        }
        retry();
      });
      req.on("error", retry);
      req.setTimeout(2000, () => {
        req.destroy();
        retry();
      });
    };

    const retry = () => {
      if (Date.now() - started > timeoutMs) {
        reject(new Error("Backend не ответил на /api/health"));
        return;
      }
      setTimeout(attempt, 500);
    };

    attempt();
  });
}

export async function startBackend(): Promise<void> {
  if (!app.isPackaged) {
    return;
  }

  const exe = backendExecutable();
  if (!fs.existsSync(exe)) {
    throw new Error(`Не найден backend: ${exe}`);
  }

  const userEnv = ensureUserEnvFile();
  const cwd = path.dirname(exe);

  backendProcess = spawn(exe, [], {
    cwd,
    env: {
      ...process.env,
      PORT: String(BACKEND_PORT),
      AI_LAB_ENV_PATH: userEnv,
    },
    stdio: "pipe",
    windowsHide: true,
  });

  backendProcess.on("error", (err) => {
    console.error("Backend process error:", err);
  });

  backendProcess.stderr?.on("data", (chunk: Buffer) => {
    console.error("[backend]", chunk.toString());
  });

  await waitForBackend();
}

export function stopBackend(): void {
  if (!backendProcess || backendProcess.killed) {
    return;
  }
  backendProcess.kill();
  backendProcess = null;
}

export function getBackendPort(): number {
  return BACKEND_PORT;
}
