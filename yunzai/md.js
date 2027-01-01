import plugin from '../../lib/plugins/plugin.js'
import { execFile } from 'node:child_process'
import { promisify } from 'node:util'
import { mkdir } from 'node:fs/promises'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const exec = promisify(execFile)
const root = resolve(process.env.MD_ROOT || 'data/md-bridge')
let busy = false

export class MuseDash extends plugin {
  constructor () {
    super({
      name: 'Muse Dash',
      dsc: 'Muse Dash 成绩与曲库',
      event: 'message',
      priority: 100,
      rule: [{ reg: '^#md(\\s|$)', fnc: 'query' }]
    })
  }

  async query (e) {
    const args = e.msg.slice(3).trim()
    if (/^(update|更新)(\s|$)/i.test(args) && !e.isMaster) return e.reply('曲库更新仅限主人')
    if (busy) return e.reply('上一条 MD 查询正在处理，请稍后再试')
    if (args.length > 200 || !/^\d+$/.test(String(e.user_id))) return e.reply('请检查命令参数')
    busy = true
    try {
      await mkdir(root, { recursive: true })
      const { stdout } = await exec(process.env.MD_PYTHON || 'python3',
        [fileURLToPath(new URL('./bridge.py', import.meta.url)), String(e.user_id), args],
        { cwd: root, timeout: 120000, maxBuffer: 24 * 1024 * 1024 })
      const data = JSON.parse(stdout.trim().split('\n').pop())
      return await e.reply(data.image ? segment.image(Buffer.from(data.image, 'base64')) : data.text.replaceAll('/md ', '#md '))
    } catch {
      return e.reply('MD 查询失败，请检查 Python 环境或稍后重试')
    } finally {
      busy = false
    }
  }
}
