import request from '../utils/request.js'

export const getVqaModelConfig = () => {
  return request.get('/ai/model-config')
}

export const saveVqaModelConfig = (data) => {
  return request.post('/ai/model-config', data)
}

export const testVqaModel = (data) => {
  return request.post('/ai/model-test', data)
}
