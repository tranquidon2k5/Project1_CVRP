import axios from 'axios';

const API_URL = 'http://localhost:8000/api/v1';

export const api = axios.create({
  baseURL: API_URL,
});

export const uploadFile = async (file: File) => {
  const formData = new FormData();
  formData.append('file', file);
  const response = await api.post('/files/upload', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
};

export const solveCVRP = async (data: any) => {
  const response = await api.post('/optimization/solve', data);
  return response.data;
};

export const getJobStatus = async (jobId: string) => {
  const response = await api.get(`/optimization/jobs/${jobId}`);
  return response.data;
};

export const getJobResult = async (jobId: string) => {
  const response = await api.get(`/optimization/jobs/${jobId}/result`);
  return response.data;
};

