// Run: start a spec through the pinned engine, stop it, read its report.
module.exports = ({ runs }) => ({
  async startRun({ projectId, fileId, modelId, approveDownload }) { return runs.start({ projectId, fileId, modelId, approveDownload }); },
  async stopRun({ id }) { return runs.stop(id); },
  async getRun({ id }) { return runs.get(id); },
  async listRuns({ projectId }) { return runs.list(projectId); },
  async engineStatus() { return runs.engineStatus(); },
});
