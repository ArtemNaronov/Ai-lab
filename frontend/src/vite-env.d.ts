/// <reference types="vite/client" />

interface ElectronAPI {
  openFile: (filters?: { name: string; extensions: string[] }[]) => Promise<string | null>;
  saveFile: (
    defaultPath: string,
    filters?: { name: string; extensions: string[] }[],
  ) => Promise<string | null>;
  readFile: (filePath: string) => Promise<string>;
  writeFile: (filePath: string, content: string) => Promise<void>;
}

interface Window {
  electronAPI?: ElectronAPI;
}
