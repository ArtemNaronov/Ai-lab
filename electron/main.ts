import { app, BrowserWindow } from "electron";
import { startBackend, stopBackend } from "./backendManager";
import { registerIpcHandlers } from "./ipc/handlers";
import { createMainWindow } from "./windows/mainWindow";

app.whenReady().then(async () => {
  try {
    await startBackend();
  } catch (err) {
    console.error("Не удалось запустить backend:", err);
  }

  registerIpcHandlers();
  createMainWindow();

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createMainWindow();
    }
  });
});

app.on("before-quit", () => {
  stopBackend();
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") {
    app.quit();
  }
});
