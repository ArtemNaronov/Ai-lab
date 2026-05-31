import { app, BrowserWindow } from "electron";
import path from "node:path";
import { pathToFileURL } from "node:url";

const FRONTEND_DEV_URL = "http://127.0.0.1:5173";

export function createMainWindow(): BrowserWindow {
  const win = new BrowserWindow({
    width: 1280,
    height: 840,
    minWidth: 1024,
    minHeight: 700,
    title: "AI Laboratory Assistant — лабораторный ассистент",
    webPreferences: {
      preload: path.join(__dirname, "..", "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  if (app.isPackaged) {
    const indexHtml = path.join(process.resourcesPath, "frontend", "index.html");
    void win.loadURL(pathToFileURL(indexHtml).href);
  } else {
    void win.loadURL(FRONTEND_DEV_URL);
  }

  if (process.env.ELECTRON_OPEN_DEVTOOLS === "1") {
    win.webContents.openDevTools({ mode: "detach" });
  }

  return win;
}
