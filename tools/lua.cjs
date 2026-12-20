// Compile every Lua file, including skills. No game globals or network access.
const fs = require('node:fs')
const path = require('node:path')
const {lua, lauxlib, to_luastring, to_jsstring} = require('fengari')
const vm = lauxlib.luaL_newstate()
let count = 0
function visit(dir) {
  for (const entry of fs.readdirSync(dir, {withFileTypes: true})) {
    const file = path.join(dir,entry.name)
    if (entry.isDirectory()) visit(file)
    else if (file.endsWith('.lua')) {
      if (lauxlib.luaL_loadstring(vm,to_luastring(fs.readFileSync(file,'utf8')))) {
        throw Error(file+' '+to_jsstring(lua.lua_tostring(vm,-1)))
      }
      lua.lua_pop(vm,1)
      count++
    }
  }
}
visit(process.argv[2])
if (!count) throw Error('No Lua files')
console.log('Lua syntax OK', count)
