import { apiClient } from './apiClient';

export const adminApi = {
  // Departments
  async getDepartments() {
    const res = await apiClient.get('/admin/departments');
    return res.data;
  },

  async createDepartment(name) {
    const res = await apiClient.post('/admin/departments', { name });
    return res.data;
  },

  // Employees
  async getEmployees() {
    const res = await apiClient.get('/admin/employees');
    return res.data;
  },

  async getEmployeeById(id) {
    const res = await apiClient.get(`/admin/employees/${id}`);
    return res.data;
  },

  async createEmployee(payload) {
    const res = await apiClient.post('/admin/employees', payload);
    return res.data;
  },

  // Enrollment Tokens
  async createEnrollmentToken(employeeId) {
    const res = await apiClient.post('/admin/enrollment-tokens', { employeeId });
    return res.data;
  },

  // Devices
  async getDevices() {
    const res = await apiClient.get('/admin/devices');
    return res.data;
  },

  async getDeviceById(id) {
    const res = await apiClient.get(`/admin/devices/${id}`);
    return res.data;
  },

  async revokeDevice(id) {
    const res = await apiClient.post(`/admin/devices/${id}/revoke`);
    return res.data;
  },

  // Summary Metrics
  async getDashboardSummary() {
    const res = await apiClient.get('/admin/devices/summary');
    return res.data;
  },

  // Endpoint Events & Telemetry
  async getEvents(params = {}) {
    const res = await apiClient.get('/events', { params });
    return res.data;
  },

  async getEventStats() {
    const res = await apiClient.get('/events/stats');
    return res.data;
  },

  async getEventById(id) {
    const res = await apiClient.get(`/events/${id}`);
    return res.data;
  },

  async getDeviceEvents(deviceId, params = {}) {
    const res = await apiClient.get(`/devices/${deviceId}/events`, { params });
    return res.data;
  },

  // ── Phase 4: AI Behavioral Analytics & Insider Threat Detection ──
  async getAiStatus() {
    const res = await apiClient.get('/admin/ai/status');
    return res.data;
  },

  async getAnomalies(params = {}) {
    const res = await apiClient.get('/admin/ai/anomalies', { params });
    return res.data;
  },

  async getAnomalyById(id) {
    const res = await apiClient.get(`/admin/ai/anomalies/${id}`);
    return res.data;
  },

  async reviewAlert(id, expectedStatus, status, note) {
    return (await apiClient.patch(`/admin/ai/anomalies/${id}/review`, { expectedStatus, status, note })).data;
  },
  async getPolicy() { return (await apiClient.get('/admin/ai/policy')).data; },
  async getDecisions(employeeId, page) {
    return (await apiClient.get('/admin/ai/decisions', {params: {employeeId: employeeId || undefined, page, size: 20}})).data;
  },

  async getAlertReport(id) {
    return (await apiClient.get(`/admin/ai/anomalies/${id}/report`)).data;
  },

  async getRiskQueue() {
    return (await apiClient.get('/admin/ai/risk')).data;
  },

  async getAnomalyEvents(id, limit = 50) {
    const res = await apiClient.get(`/admin/ai/anomalies/${id}/events`, { params: { limit } });
    return res.data;
  },

  async getDeviceBehavior(deviceId) {
    const res = await apiClient.get(`/admin/ai/devices/${deviceId}/behavior`);
    return res.data;
  },

  async getEmployeeBehavior(employeeId) {
    const res = await apiClient.get(`/admin/ai/employees/${employeeId}/behavior`);
    return res.data;
  },

  async getAiModels() {
    const res = await apiClient.get('/admin/ai/models');
    return res.data;
  },

  async trainAiModel(payload = {}) {
    const res = await apiClient.post('/admin/ai/models/train', payload);
    return res.data;
  },

  async triggerAiBatchAnalysis(limit = 200) {
    const res = await apiClient.post(`/admin/ai/analyze?limit=${limit}`);
    return res.data;
  }
};
