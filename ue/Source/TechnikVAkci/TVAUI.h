#pragma once

#include "CoreMinimal.h"
#include "Widgets/SCompoundWidget.h"

class ATVAPlayerController;
class SBox;

/** Celé rozhraní hry: HUD a právě otevřená obrazovka. */
class STVARoot : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(STVARoot) : _Owner(nullptr) {}
    SLATE_ARGUMENT(ATVAPlayerController*, Owner)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args);
    /** Znovu postaví obsah aktuální obrazovky. */
    void Refresh();

private:
    TSharedRef<SWidget> Hud();
    TSharedRef<SWidget> Menu();
    TSharedRef<SWidget> Chapters();
    TSharedRef<SWidget> Shop();
    TSharedRef<SWidget> Settings();
    TSharedRef<SWidget> Results();
    TSharedRef<SWidget> Sources();
    TSharedRef<SWidget> Help();
    TSharedRef<SWidget> Pause();
    TSharedRef<SWidget> Map();
    TSharedRef<SWidget> Notebook();
    TSharedRef<SWidget> Dialog();
    TSharedRef<SWidget> Quiz();
    TSharedRef<SWidget> Film();
    TSharedRef<SWidget> Video();
    TSharedRef<SWidget> Loading();

    ATVAPlayerController* PC = nullptr;
    TSharedPtr<SBox> Content;
    FString ExportedPath;
    bool bConfirmReset = false;
    FString CamKind = TEXT("auto");
    int32 NoteChapter = -1;            // kapitola otevřená v zápisníku

public:
    static FString NoteDir();
    static FString ExportDir();
    bool SaveNote(const FString& File);
};
