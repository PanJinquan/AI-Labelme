import request from '../utils/request.js'

export const getMainTasks = (params) => {
  return request.get('/main-tasks', { params })
}

export const getMainTask = (id) => {
  return request.get(`/main-tasks/${id}`)
}

export const createMainTask = (data) => {
  return request.post('/main-tasks', data)
}

export const updateMainTask = (id, data) => {
  return request.put(`/main-tasks/${id}`, data)
}

export const deleteMainTask = (id) => {
  return request.delete(`/main-tasks/${id}`)
}

export const exportMainTask = (id, params) => {
  return request.get(`/main-tasks/${id}/export`, {
    params,
    responseType: 'blob',
    returnRawResponse: true
  })
}

export const importMainTask = (id, formData, onProgress) => {
  return request.post(`/main-tasks/${id}/import`, formData, {
    headers: {
      'Content-Type': 'multipart/form-data'
    },
    onUploadProgress: onProgress
  })
}
