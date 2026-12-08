import { ElMessage, ElMessageBox } from 'element-plus'
import { checkVideoFiles, cleanupVideoCheck } from '../api/task.js'

const VIDEO_EXTS = ['.mp4', '.avi']

export function hasVideoFile(files) {
  return (files || []).some(f => {
    const name = (f && f.name) || ''
    return VIDEO_EXTS.some(ext => name.toLowerCase().endsWith(ext))
  })
}

// 上传前的视频编码检测与确认。
// 返回 { proceed, tempToken, convert }；proceed=false 表示用户取消或检测失败，应中止提交。
export async function prepareVideoUpload(files, onProgress) {
  const raws = (files || []).filter(Boolean)
  if (!hasVideoFile(raws)) {
    return { proceed: true, tempToken: null, convert: false }
  }

  const formData = new FormData()
  raws.forEach(f => formData.append('files', f))

  let res
  try {
    res = await checkVideoFiles(formData, onProgress)
  } catch (e) {
    ElMessage.error('视频编码检测失败：' + (e.message || ''))
    return { proceed: false, tempToken: null, convert: false }
  }

  const payload = (res && res.data) || res || {}
  const tempToken = payload.temp_token
  const hevcFiles = (payload.files || []).filter(f => f.needs_convert)

  if (hevcFiles.length > 0) {
    const names = hevcFiles.map(f => f.name).join('、')
    try {
      await ElMessageBox.confirm(
        `以下视频为 H.265 编码，部分浏览器可能无法播放，是否自动转换为 H.264 后再上传？\n\n${names}`,
        '视频编码转换',
        {
          confirmButtonText: '转换并上传',
          cancelButtonText: '取消',
          type: 'warning'
        }
      )
    } catch {
      await cleanupVideoCheck(tempToken).catch(() => {})
      return { proceed: false, tempToken: null, convert: false }
    }
    return { proceed: true, tempToken, convert: true }
  }

  return { proceed: true, tempToken, convert: false }
}
