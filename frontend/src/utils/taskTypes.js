export const TASK_TYPE_OPTIONS = [
  { label: '图片VQA标注', value: 'image_vqa', description: '支持图片目标标注(矩形框/多边形/多线段)，以及视觉问答VQA任务。' },
  { label: '图片目标标注', value: 'image_det', description: '支持图片目标标注(矩形框/多边形/多线段)。' },
  { label: '图片分类标注', value: 'image_cls', description: '支持图片分类打标签。' },
  { label: '视频VQA标注', value: 'video_vqa', description: '支持视频帧目标标注(矩形框/多边形/多线段)，以及视觉问答VQA任务。' },
  { label: '视频目标标注', value: 'video_det', description: '支持视频帧目标标注(矩形框/多边形/多线段)，包含视频跟踪标注功能。' },
  { label: '视频分段标注', value: 'video_seg', description: '支持视频切片/分段打标签。' },
  { label: '图片JEV标注', value: 'image_jev', description: '支持图片目标标注(矩形框/多边形/多线段)，以及JEV任务(全局state + question)。' },
  { label: '视频JEV标注', value: 'video_jev', description: '支持视频帧目标标注(矩形框/多边形/多线段)，以及JEV任务(全局state + question)。' },
  { label: '视频分段JEV', value: 'video_seg_jev', description: '支持视频切片/分段打标签，以及JEV任务(全局state + question)。' }
]

export const TASK_TYPE_DESCRIPTION_MAP = TASK_TYPE_OPTIONS.reduce((map, option) => {
  map[option.value] = option.description
  return map
}, {})

export function getTaskTypeDescription(type) {
  return TASK_TYPE_DESCRIPTION_MAP[type] || ''
}

export const TASK_TYPE_LABEL_MAP = TASK_TYPE_OPTIONS.reduce((map, option) => {
  map[option.value] = option.label
  return map
}, {
  vqa: 'VQA标注',
  object_detection: '目标标注',
  classification: '分类标注'
})

export function getTaskTypeLabel(type) {
  return TASK_TYPE_LABEL_MAP[type] || type
}

export function getTaskMediaType(type) {
  if (typeof type !== 'string') return ''
  if (type.startsWith('image_')) return 'image'
  if (type.startsWith('video_')) return 'video'
  return ''
}

export function supportsDrawing(type) {
  return ['image_vqa', 'image_det', 'image_jev', 'video_vqa', 'video_det', 'video_jev', 'vqa', 'object_detection'].includes(type)
}

export function supportsAiAssist(type) {
  return supportsDrawing(type)
}

export function supportsQuestionPanel(type) {
  return ['image_vqa', 'image_jev', 'image_cls', 'video_vqa', 'video_jev', 'video_seg', 'video_seg_jev', 'vqa', 'classification'].includes(type)
}

export function supportsTargetQuestion(type) {
  return ['image_vqa', 'image_jev', 'image_cls', 'video_vqa', 'video_jev', 'video_seg', 'video_seg_jev', 'vqa', 'classification'].includes(type)
}

export function requiresWholeMediaRegion(type) {
  return ['image_cls', 'video_seg', 'video_seg_jev', 'classification'].includes(type)
}

export function getAcceptedUploadExtensions(type) {
  const mediaType = getTaskMediaType(type)
  if (mediaType === 'image') {
    return '.jpg,.jpeg,.png,.webp'
  }
  if (mediaType === 'video') {
    return '.mp4,.avi'
  }
  return '.jpg,.jpeg,.png,.webp,.mp4,.avi'
}

export function getAcceptedUploadHint(type) {
  const mediaType = getTaskMediaType(type)
  if (mediaType === 'image') {
    return '仅支持图片文件(jpg/jpeg/png/webp)'
  }
  if (mediaType === 'video') {
    return '仅支持视频文件(mp4/avi)，可上传多个视频，每个视频将作为一个子任务'
  }
  return '支持图片(jpg/jpeg/png/webp)或视频(mp4/avi)，不能同时上传两种类型'
}
