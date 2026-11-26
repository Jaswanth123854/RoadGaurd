import axios from 'axios';

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/+$/, '');

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 180000,
});

export function resolveMediaUrl(path) {
  if (!path) return '';
  if (path.startsWith('http://') || path.startsWith('https://')) return path;
  if (API_BASE_URL.startsWith('http')) {
    const origin = API_BASE_URL.replace(/\/api$/, '');
    return `${origin}${path.startsWith('/') ? path : `/${path}`}`;
  }
  return path;
}

export async function fetchHealth() {
  const { data } = await apiClient.get('/health');
  return data;
}

function appendLocationAndSegment(formData, options = {}) {
  if (options.latitude !== undefined && options.latitude !== null && options.latitude !== '') {
    formData.append('latitude', String(options.latitude));
  }
  if (options.longitude !== undefined && options.longitude !== null && options.longitude !== '') {
    formData.append('longitude', String(options.longitude));
  }
  if (options.location_label) {
    formData.append('location_label', options.location_label);
  }
  if (options.location_source) {
    formData.append('location_source', options.location_source);
  }
  if (options.road_segment_id) {
    formData.append('road_segment_id', options.road_segment_id);
  }
}

export async function detectSingleImage(file, confidenceThreshold, onUploadProgress, options = {}) {
  const formData = new FormData();
  formData.append('file', file);
  appendLocationAndSegment(formData, options);
  const params = confidenceThreshold ? { confidence_threshold: confidenceThreshold } : {};
  const { data } = await apiClient.post('/detect', formData, {
    params,
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress,
  });
  return data;
}

export async function detectBatchImages(files, confidenceThreshold, onUploadProgress, options = {}) {
  const formData = new FormData();
  files.forEach((file) => formData.append('files', file));
  appendLocationAndSegment(formData, options);
  const params = confidenceThreshold ? { confidence_threshold: confidenceThreshold } : {};
  const { data } = await apiClient.post('/detect/batch', formData, {
    params,
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress,
  });
  return data;
}

export async function fetchInspections(params = {}) {
  const { data } = await apiClient.get('/inspections', { params });
  return data;
}

export async function fetchInspectionById(inspectionId) {
  const { data } = await apiClient.get(`/inspections/${inspectionId}`);
  return data;
}

export async function updateInspectionMetadata(inspectionId, payload) {
  const { data } = await apiClient.patch(`/inspections/${inspectionId}`, payload);
  return data;
}

export async function deleteInspection(inspectionId) {
  const { data } = await apiClient.delete(`/inspections/${inspectionId}`);
  return data;
}

export async function fetchAnalytics() {
  const { data } = await apiClient.get('/analytics');
  return data;
}

export async function fetchMapData(params = {}) {
  const { data } = await apiClient.get('/map', { params });
  return data;
}

// Road Segments & Traffic
export async function fetchSegments() {
  const { data } = await apiClient.get('/segments');
  return data;
}

export async function createSegment(payload) {
  const { data } = await apiClient.post('/segments', payload);
  return data;
}

export async function fetchSegmentDetail(segmentId) {
  const { data } = await apiClient.get(`/segments/${segmentId}`);
  return data;
}

export async function updateSegment(segmentId, payload) {
  const { data } = await apiClient.patch(`/segments/${segmentId}`, payload);
  return data;
}

export async function deleteSegment(segmentId) {
  const { data } = await apiClient.delete(`/segments/${segmentId}`);
  return data;
}

// Repair Priority Ranking
export async function fetchPriorityRanking(params = {}) {
  const { data } = await apiClient.get('/priority', { params });
  return data;
}

// Maintenance Tasks
export async function fetchTasks(params = {}) {
  const { data } = await apiClient.get('/tasks', { params });
  return data;
}

export async function createTask(payload) {
  const { data } = await apiClient.post('/tasks', payload);
  return data;
}

export async function updateTask(taskId, payload) {
  const { data } = await apiClient.patch(`/tasks/${taskId}`, payload);
  return data;
}

export async function uploadTaskAfterImage(taskId, file) {
  const formData = new FormData();
  formData.append('file', file);
  const { data } = await apiClient.post(`/tasks/${taskId}/after-image`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return data;
}

export async function deleteTask(taskId) {
  const { data } = await apiClient.delete(`/tasks/${taskId}`);
  return data;
}

// Video Inspection
export async function uploadVideoForDetection(file, options = {}, onUploadProgress) {
  const formData = new FormData();
  formData.append('file', file);
  if (options.frame_interval_seconds) {
    formData.append('frame_interval_seconds', String(options.frame_interval_seconds));
  }
  if (options.confidence_threshold) {
    formData.append('confidence_threshold', String(options.confidence_threshold));
  }
  appendLocationAndSegment(formData, options);
  const { data } = await apiClient.post('/videos/detect', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress,
  });
  return data;
}

export async function fetchVideos() {
  const { data } = await apiClient.get('/videos');
  return data;
}

export async function fetchVideoDetail(videoId) {
  const { data } = await apiClient.get(`/videos/${videoId}`);
  return data;
}

export async function deleteVideo(videoId) {
  const { data } = await apiClient.delete(`/videos/${videoId}`);
  return data;
}

// AI Inspection Assistant
export async function queryAssistant(question) {
  const { data } = await apiClient.post('/assistant/query', { question });
  return data;
}

// Downloads & PDF Reports
export async function downloadBlobFile(endpoint, fallbackFilename) {
  const response = await apiClient.get(endpoint, { responseType: 'blob' });
  const blobUrl = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement('a');
  link.href = blobUrl;
  link.setAttribute('download', fallbackFilename);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(blobUrl);
}

export function downloadInspectionPdf(inspectionId) {
  return downloadBlobFile(`/report/${inspectionId}`, `RoadGuard_Report_${inspectionId}.pdf`);
}

export function downloadSummaryPdf() {
  return downloadBlobFile('/report/summary', 'RoadGuard_AI_Summary_Report.pdf');
}

export function downloadVideoPdf(videoId) {
  return downloadBlobFile(`/report/video/${videoId}`, `RoadGuard_Video_${videoId}.pdf`);
}

export function downloadSegmentPdf(segmentId, segmentCode) {
  return downloadBlobFile(
    `/report/segment/${segmentId}`,
    `RoadGuard_Segment_${segmentCode || segmentId}.pdf`
  );
}
