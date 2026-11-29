// Configure the compiled WeChat project without embedding server secrets.
import fs from 'node:fs'
const file = new URL('../miniapp/dist/build/mp-weixin/project.config.json',import.meta.url)
const project = JSON.parse(fs.readFileSync(file,'utf8'))
if (!/^wx[0-9a-f]{16}$/.test(process.env.WX_APP_ID || '')) throw Error('有效的 WX_APP_ID 必填')
project.appid = process.env.WX_APP_ID
project.setting.urlCheck = true
fs.writeFileSync(file,JSON.stringify(project,null,2))
