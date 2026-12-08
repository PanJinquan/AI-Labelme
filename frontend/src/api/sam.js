import request from '../utils/request.js'

export const getSamModels = () => {
  return request.get('/sam/models')
}

export const initSamModel = (modelName) => {
  return request.post('/sam/init', { model_name: modelName })
}

export const getSamStatus = () => {
  return request.get('/sam/status')
}

export const releaseSamModel = () => {
  return request.post('/sam/release')
}

export const encodeSamImage = (imageUrl) => {
  return request.post('/sam/encode', { image_url: imageUrl })
}

export const decodeSamPoints = (imageUrl, points, epsilon = 0.001) => {
  return request.post('/sam/decode', {
    image_url: imageUrl,
    points,
    epsilon,
  })
}

export const startSamVideoSession = (payload) => {
  return request.post('/sam/video/session/start', payload)
}

export const predictSamVideoFrame = (payload) => {
  return request.post('/sam/video/session/frame', payload)
}

export const closeSamVideoSession = (sessionId) => {
  return request.post('/sam/video/session/close', { session_id: sessionId })
}
