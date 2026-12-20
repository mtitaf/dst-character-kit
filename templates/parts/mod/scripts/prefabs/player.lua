local MakePlayerCharacter = require("prefabs/player_common")
local assets = { Asset("ANIM", "anim/@ID@.zip") }

local function common(inst)
    inst.MiniMapEntity:SetIcon("@ID@.tex")
    inst.ghostbuild = "ghost"
end

local function master(inst)
    inst.components.health:SetMaxHealth(@HEALTH@)
    inst.components.hunger:SetMax(@HUNGER@)
    inst.components.sanity:SetMax(@SANITY@)
end

return MakePlayerCharacter("@ID@", {}, assets, common, master)
