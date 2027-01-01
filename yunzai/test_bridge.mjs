import { mkdtemp, mkdir, writeFile, copyFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { strict as assert } from 'node:assert'
const root = await mkdtemp(join(tmpdir(), 'md-test-'))
try {
  process.env.MD_ROOT = root
  await mkdir(join(root,'lib/plugins'), {recursive:true})
  await mkdir(join(root,'plugins/example'), {recursive:true})
  await writeFile(join(root,'package.json'),'{"type":"module"}')
  await writeFile(join(root,'lib/plugins/plugin.js'),'export default class Plugin {}')
  for (const file of ['md.js','bridge.py']) await copyFile(new URL(file,import.meta.url), join(root,'plugins/example',file))
  const { MuseDash } = await import(join(root,'plugins/example/md.js'))
  const send = msg => new MuseDash().query({msg, user_id: 123, reply: v => v})
  assert.match(await send('#md help'), /#md b30/)
  assert.match(await send('#md update'), /仅限主人/)
  assert.match(await send('#md b30'), /没绑/)
  console.log('Yunzai bridge OK')
} finally {
  await rm(root, {recursive:true,force:true})
}
