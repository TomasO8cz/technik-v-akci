using UnrealBuildTool;

public class TechnikVAkci : ModuleRules
{
    public TechnikVAkci(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        bEnableUndefinedIdentifierWarnings = false;
        PublicDependencyModuleNames.AddRange(new string[] {
            "Core", "CoreUObject", "Engine", "InputCore", "Slate", "SlateCore",
            "ProceduralMeshComponent", "Json", "ImageWrapper", "MediaAssets", "AudioMixer", "RenderCore", "RHI", "AssetRegistry"
        });
    }
}
