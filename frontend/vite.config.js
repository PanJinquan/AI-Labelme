import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import os from 'os'

/**
 * 获取本机局域网 IP 地址
 */
function getLocalIP() {
  const interfaces = os.networkInterfaces()
  for (const name of Object.keys(interfaces)) {
    for (const iface of interfaces[name]) {
      // 跳过内部回环地址和非 IPv4 地址
      if (iface.family === 'IPv4' && !iface.internal) {
        return iface.address
      }
    }
  }
  return '127.0.0.1'
}

/**
 * 打印服务启动信息
 */
function printServerInfo(server) {
  const localIP = getLocalIP()
  const frontendPort = server.config.server.port
  const proxy = server.config.server.proxy
  let backendTarget = ''
  if (proxy && proxy['/api']) {
    backendTarget = proxy['/api'].target
  }

  console.log('\n')
  console.log('  🚀 服务启动成功！')
  console.log('  ────────────────────────────────')
  console.log(`  🌐 前端地址 : http://${localIP}:${frontendPort}`)
  console.log(`  📡 后端地址 : ${backendTarget}`)
  console.log('  ────────────────────────────────\n')
}

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [
    vue(),
    {
      name: 'print-server-info',
      configureServer(server) {
        server.httpServer?.once('listening', () => {
          printServerInfo(server)
        })
      }
    }
  ],
  server: {
    host: '0.0.0.0',
    port: 4000,
    proxy: {
      '/api': {
        target: 'http://0.0.0.0:3000',
        //target: 'http://192.168.68.102:3000',
        changeOrigin: true
      }
    }
  }
})
