import request from '../utils/request.js'

export const getTaskItems = (taskId, params) => {
  return request.get(`/tasks/${taskId}/items`, { params })
}

export const getAnnotation = (taskId, itemId) => {
  return request.get(`/annotations/tasks/${taskId}/items/${itemId}/annotation`)
}

export const saveAnnotation = (taskId, itemId, data) => {
  return request.post(`/annotations/tasks/${taskId}/items/${itemId}/annotation`, data)
}

export const deleteAnnotation = (taskId, itemId) => {
  return request.delete(`/annotations/tasks/${taskId}/items/${itemId}/annotation`)
}

export const deleteTaskItem = (taskId, itemId) => {
  return request.delete(`/annotations/tasks/${taskId}/items/${itemId}`)
}

export const generateAnswer = (data) => {
  return request.post('/ai/generate', data, { timeout: 120000 })
}

export const getAnnotationSettings = () => {
  return request.get('/annotations/settings')
}

export const saveAnnotationSettings = (data) => {
  return request.post('/annotations/settings', data)
}

export const getAnnotationDefaults = () => {
  return request.get('/annotations/settings/defaults')
}

export const saveTaskCategories = (taskId, categories) => {
  return request.post(`/annotations/tasks/${taskId}/categories`, { categories })
}

export const syncTaskCategories = (taskId, data) => {
  return request.put(`/annotations/tasks/${taskId}/categories/sync`, data)
}
