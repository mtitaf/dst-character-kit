PrefabFiles = { "@ID@", "@ID@_none" }
Assets = {}
local G = GLOBAL
local S = G.STRINGS
local function addimage(path)
    G.table.insert(Assets, G.Asset("ATLAS", path .. ".xml"))
    G.table.insert(Assets, G.Asset("IMAGE", path .. ".tex"))
end

addimage("bigportraits/@ID@")
addimage("images/map_icons/@ID@")
addimage("images/saveslot_portraits/@ID@")
addimage("images/selectscreen_portraits/@ID@")
addimage("images/selectscreen_portraits/@ID@_silho")
addimage("images/avatars/avatar_@ID@")
addimage("images/avatars/avatar_ghost_@ID@")
addimage("images/avatars/self_inspect_@ID@")
addimage("images/inventoryimages/@ID@")
AddMinimapAtlas("images/map_icons/@ID@.xml")

S.CHARACTER_NAMES.@ID@ = @NAME@
S.NAMES.@UPPER@ = @NAME@
S.SKIN_NAMES.@ID@_none = @NAME@
S.CHARACTER_TITLES.@ID@ = "旅人"
S.CHARACTER_DESCRIPTIONS.@ID@ = "从这里开始冒险。"
S.CHARACTER_QUOTES.@ID@ = "出发吧！"
S.CHARACTER_SURVIVABILITY.@ID@ = "Slim"
S.CHARACTERS.@UPPER@ = S.CHARACTERS.GENERIC
AddModCharacter("@ID@", "@GENDER@", {
    { type = "ghost_skin", anim_bank = "ghost", idle_anim = "idle", scale = .75, offset = {0,-25} }
})
