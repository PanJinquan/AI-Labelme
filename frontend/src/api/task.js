import request from '../utils/request.js'

export const getTasks = (params) => {
  return request.get('/tasks', { params })
}

export const getTask = (id) => {
  return request.get(`/tasks/${id}`)
}

export const createTask = (data) => {
  return request.post('/tasks', data)
}

export const updateTask = (id, data) => {
  return request.put(`/tasks/${id}`, data)
}

export const deleteTask = (id) => {
  return request.delete(`/tasks/${id}`)
}

export const getTaskItems = (id, params) => {
  return request.get(`/tasks/${id}/items`, { params })
}

export const getUsers = () => {
  return request.get('/auth/users')
}

export const uploadFile = (id, formData, onProgress) => {
  formData.append('task_id', id)
  return request.post('/tasks/upload', formData, {
    headers: {
      'Content-Type': 'multipart/form-data'
    },
    timeout: 0,
    onUploadProgress: onProgress
  })
}

export const checkVideoFiles = (formData, onProgress) => {
  return request.post('/tasks/video/check', formData, {
    headers: {
      'Content-Type': 'multipart/form-data'
    },
    timeout: 0,
    onUploadProgress: onProgress
  })
}

export const cleanupVideoCheck = (tempToken) => {
  return request.delete(`/tasks/video/check/${tempToken}`)
}

export const exportTask = (id, params) => {
  return request.get(`/tasks/${id}/export`, {
    params,
    responseType: 'blob',
    returnRawResponse: true
  })
}

export const importTask = (id, formData, onProgress) => {
  return request.post(`/tasks/${id}/import`, formData, {
    headers: {
      'Content-Type': 'multipart/form-data'
    },
    onUploadProgress: onProgress
  })
}

export const createSubTasksBatch = (formData, onProgress) => {
  return request.post('/tasks/batch', formData, {
    headers: {
      'Content-Type': 'multipart/form-data'
    },
    timeout: 0,
    onUploadProgress: onProgress
  })
}

export const updateTaskAssignedTo = (id, assignedTo) => {
  return request.put(`/tasks/${id}`, { assigned_to: assignedTo })
}
