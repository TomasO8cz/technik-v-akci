using UnrealBuildTool;

public class TechnikVAkciTarget : TargetRules
{
    public TechnikVAkciTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Game;
        DefaultBuildSettings = BuildSettingsVersion.V2;
        // UE 5.1 se s novějším MSVC nepřeloží
        WindowsPlatform.CompilerVersion = "14.34.31933";
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_1;
        ExtraModuleNames.Add("TechnikVAkci");
    }
}
