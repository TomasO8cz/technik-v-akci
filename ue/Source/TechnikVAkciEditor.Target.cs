using UnrealBuildTool;

public class TechnikVAkciEditorTarget : TargetRules
{
    public TechnikVAkciEditorTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.V2;
        // UE 5.1 se s novějším MSVC nepřeloží
        WindowsPlatform.CompilerVersion = "14.34.31933";
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_1;
        ExtraModuleNames.Add("TechnikVAkci");
    }
}
