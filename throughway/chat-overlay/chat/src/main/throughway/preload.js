'use strict';
const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('throughway', {
  manifest: () => ipcRenderer.invoke('throughway', 'manifest'),
  snapshot: () => ipcRenderer.invoke('throughway', 'snapshot'),
  observe: (after) => ipcRenderer.invoke('throughway', 'observe', after),
  select: (sel) => ipcRenderer.invoke('throughway', 'select', sel),
  exportRecording: () => ipcRenderer.invoke('throughway', 'export'),
});
