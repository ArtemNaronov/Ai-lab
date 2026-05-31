import { dialog, ipcMain } from "electron";
import fs from "node:fs/promises";

export function registerIpcHandlers(): void {
  ipcMain.handle("dialog:openFile", async (_event, filters) => {
    const result = await dialog.showOpenDialog({
      properties: ["openFile"],
      filters: filters ?? [
        { name: "Документы", extensions: ["pdf", "xlsx", "csv"] },
      ],
    });
    if (result.canceled || !result.filePaths[0]) return null;
    return result.filePaths[0];
  });

  ipcMain.handle("dialog:saveFile", async (_event, defaultPath: string, filters) => {
    const result = await dialog.showSaveDialog({
      defaultPath,
      filters: filters ?? [{ name: "Все файлы", extensions: ["*"] }],
    });
    if (result.canceled || !result.filePath) return null;
    return result.filePath;
  });

  ipcMain.handle("fs:readFile", async (_event, filePath: string) => {
    const buffer = await fs.readFile(filePath);
    return buffer.toString("base64");
  });

  ipcMain.handle("fs:writeFile", async (_event, filePath: string, content: string) => {
    await fs.writeFile(filePath, content, "utf-8");
  });
}
