# Úpravy po importu: náhledy postav jako textury rozhraní (bez mipmap, ať nejsou rozmazané).
import unreal

lib = unreal.EditorAssetLibrary
for path in lib.list_assets("/Game/Postavy/Nahledy", recursive=False):
    tex = lib.load_asset(path.split(".")[0])
    if not isinstance(tex, unreal.Texture2D):
        continue
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property("never_stream", True)
    lib.save_loaded_asset(tex)
    unreal.log("Nahled upraven: " + path)
