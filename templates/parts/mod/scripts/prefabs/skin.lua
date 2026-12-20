return CreatePrefabSkin("@ID@_none", {
    type="base", base_prefab="@ID@", build_name_override="@ID@",
    skin_tags={"@UPPER@","CHARACTER","BASE"}, rarity="Character",
    skins={ normal_skin="@ID@", ghost_skin="ghost" },
    assets={ Asset("ANIM","anim/@ID@.zip") }
})
