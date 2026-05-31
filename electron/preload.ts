import { contextBridge, ipcRenderer } from "electron";

type FileFilter = { name: string; extensions: string[] };

contextBridge.exposeInMainWorld("electronAPI", {
  openFile: (filters?: FileFilter[]) => ipcRenderer.invoke("dialog:openFile", filters),
  saveFile: (defaultPath: string, filters?: FileFilter[]) =>
    ipcRenderer.invoke("dialog:saveFile", defaultPath, filters),
  readFile: (filePath: string) => ipcRenderer.invoke("fs:readFile", filePath) as Promise<string>,
  writeFile: (filePath: string, content: string) =>
    ipcRenderer.invoke("fs:writeFile", filePath, content),
});
