// Kontrolní režimy hry (parametr -TVACheck=vozy|fps|zvuk). Výstupy jdou do Saved/Kontrola.
#include "TVAGame.h"
#include "TVACity.h"
#include "TVAPawns.h"
#include "TVATransit.h"
#include "TVAUI.h"

#include "AudioDevice.h"
#include "ISubmixBufferListener.h"
#include "Framework/Application/SlateApplication.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Text/STextBlock.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/App.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

#include <atomic>

namespace
{
    /** Změří špičku hlavního mixu a hned ho vynuluje, takže zkouška zvuku je z reproduktorů potichu. */
    struct FTVAPeak : public ISubmixBufferListener
    {
        std::atomic<int32> Peak{0}; // tisíciny plného rozsahu

        virtual void OnNewSubmixBuffer(const USoundSubmix*, float* AudioData, int32 NumSamples, int32, const int32, double) override
        {
            float Max = 0.f;
            for (int32 I = 0; I < NumSamples; ++I)
            {
                Max = FMath::Max(Max, FMath::Abs(AudioData[I]));
            }
            const int32 Value = (int32)(Max * 1000.f);
            if (Value > Peak.load())
            {
                Peak.store(Value);
            }
            FMemory::Memzero(AudioData, NumSamples * sizeof(float));
        }

        int32 Take() { return Peak.exchange(0); }
    };

    struct FTVACheckState
    {
        int32 Step = 0;
        int32 Index = 0;
        float Wait = 3.f;
        float Time = 0.f;
        FString Report;
        TArray<float> Frames;
        FTVAPeak Audio;
    };

    FTVACheckState Check;

    // ---- napodobení klávesnice a myši: události jdou stejnou cestou Slate jako od skutečných zařízení
    void SendKey(const FKey& Key, bool bDown)
    {
        const FKeyEvent Event(Key, FModifierKeysState(), 0, false, 0, 0);
        if (bDown) { FSlateApplication::Get().ProcessKeyDownEvent(Event); }
        else { FSlateApplication::Get().ProcessKeyUpEvent(Event); }
    }

    void Tap(const FKey& Key)
    {
        SendKey(Key, true);
        SendKey(Key, false);
    }

    bool HasText(const TSharedRef<SWidget>& Widget, const FString& Text)
    {
        if (Widget->GetType() == TEXT("STextBlock") && StaticCastSharedRef<STextBlock>(Widget)->GetText().ToString() == Text)
        {
            return true;
        }
        FChildren* Kids = Widget->GetChildren();
        for (int32 I = 0; I < Kids->Num(); ++I)
        {
            if (HasText(Kids->GetChildAt(I), Text)) { return true; }
        }
        return false;
    }

    TSharedPtr<SWidget> FindButton(const TSharedRef<SWidget>& Widget, const FString& Text)
    {
        if (Widget->GetType() == TEXT("SButton") && HasText(Widget, Text))
        {
            return Widget;
        }
        FChildren* Kids = Widget->GetChildren();
        for (int32 I = 0; I < Kids->Num(); ++I)
        {
            if (TSharedPtr<SWidget> Found = FindButton(Kids->GetChildAt(I), Text)) { return Found; }
        }
        return nullptr;
    }

    bool Click(const TSharedPtr<SWidget>& Root, const FString& Text)
    {
        const TSharedPtr<SWidget> Button = Root.IsValid() ? FindButton(Root.ToSharedRef(), Text) : nullptr;
        if (!Button.IsValid())
        {
            return false;
        }
        const FGeometry& G = Button->GetTickSpaceGeometry();
        const FVector2D P = FVector2D(G.GetAbsolutePosition()) + FVector2D(G.GetAbsoluteSize()) * 0.5;
        FSlateApplication& App = FSlateApplication::Get();
        TSet<FKey> Down;
        App.ProcessMouseMoveEvent(FPointerEvent(0, P, P, Down, FKey(), 0, FModifierKeysState()));
        Down.Add(EKeys::LeftMouseButton);
        App.ProcessMouseButtonDownEvent(nullptr, FPointerEvent(0, P, P, Down, EKeys::LeftMouseButton, 0, FModifierKeysState()));
        Down.Reset();
        App.ProcessMouseButtonUpEvent(FPointerEvent(0, P, P, Down, EKeys::LeftMouseButton, 0, FModifierKeysState()));
        return true;
    }

    const FVector2D Studio(-2000000.0, -2000000.0); // mimo mapu, čisté pozadí

    void Save(const FString& Name)
    {
        FFileHelper::SaveStringToFile(Check.Report, *(FPaths::ProjectSavedDir() / TEXT("Kontrola") / Name),
                                      FFileHelper::EEncodingOptions::ForceUTF8);
    }

    void Shot(const FString& Name)
    {
        FScreenshotRequest::RequestScreenshot(
            FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Kontrola") / Name) + TEXT(".png"), false, false);
    }

    void Block(UWorld* World, const TCHAR* Shape, const FVector& At, const FVector& Scale, const FLinearColor& Color)
    {
        UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, Shape);
        UMaterialInterface* Tint = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Generated/M_Tint.M_Tint"));
        AStaticMeshActor* A = World->SpawnActor<AStaticMeshActor>(At, FRotator::ZeroRotator);
        if (!A || !Mesh)
        {
            return;
        }
        UStaticMeshComponent* C = A->GetStaticMeshComponent();
        C->SetMobility(EComponentMobility::Movable);
        C->SetStaticMesh(Mesh);
        A->SetActorScale3D(Scale);
        if (Tint)
        {
            UMaterialInstanceDynamic* D = UMaterialInstanceDynamic::Create(Tint, C);
            D->SetVectorParameterValue(TEXT("Color"), Color);
            D->SetScalarParameterValue(TEXT("Rough"), 0.9f);
            C->SetMaterial(0, D);
        }
    }
}

void ATVAPlayerController::TickCheck(float DeltaSeconds)
{
    Check.Time += DeltaSeconds;
    Check.Wait -= DeltaSeconds;
    if (Check.Wait > 0.f)
    {
        return;
    }
    auto Next = [](float Wait)
    {
        ++Check.Step;
        Check.Wait = Wait;
        Check.Time = 0.f;
    };
    auto Quit = [this]() { UKismetSystemLibrary::QuitGame(this, this, EQuitPreference::Quit, false); };

    // ------------------------------------------------------------ vozy
    if (CheckMode == TEXT("vozy"))
    {
        const int32 Count = Transit->ModelCount();
        const int32 Model = Check.Index;
        const FVector Base(Studio.X, Studio.Y, 0);
        auto Look = [this](const FVector& From, const FVector& At)
        {
            ViewCam->SetActorLocationAndRotation(From, (At - From).Rotation());
        };
        FTVARoute Straight;
        Straight.Pts = {Studio - FVector2D(6000, 0), Studio + FVector2D(6000, 0)};
        Straight.Len = {0.0, 12000.0};
        const FVector Center = Base + FVector(0, 170, 170);
        switch (Check.Step)
        {
        case 0:
            Show(ETVAScreen::Play);
            ViewCam->GetCameraComponent()->SetFieldOfView(40.f);
            Block(GetWorld(), TEXT("/Engine/BasicShapes/Cube.Cube"), Base + FVector(0, 0, -10), FVector(90, 90, 0.1), FLinearColor(0.12f, 0.12f, 0.12f));
            // postava pro měřítko (válec 1,8 m) a tyč u pravého předního rohu
            Block(GetWorld(), TEXT("/Engine/BasicShapes/Cylinder.Cylinder"), Base + FVector(0, 620, 90), FVector(0.45, 0.45, 1.8), FLinearColor(0.1f, 0.3f, 0.9f));
            Next(3.f);
            break;
        case 1:
            if (Model >= Count) { Save(TEXT("vozy.txt")); Quit(); Check.Step = 99; break; }
            Transit->Preview(Model, Straight, 6000.0);
            Check.Report += Transit->PreviewReport(Model);
            Look(Center + FVector(0, 5200, 300), Center);
            Next(2.f);
            break;
        case 2: Shot(FString::Printf(TEXT("%s_1_prava"), *Transit->ModelName(Model))); Next(0.5f); break;
        case 3: Look(Center + FVector(0, -5200, 300), Center); Next(1.f); break;
        case 4: Shot(FString::Printf(TEXT("%s_2_leva"), *Transit->ModelName(Model))); Next(0.5f); break;
        case 5: Look(Center + FVector(3600, 1100, 450), Center + FVector(600, 0, 0)); Next(1.f); break;
        case 6: Shot(FString::Printf(TEXT("%s_3_predek"), *Transit->ModelName(Model))); Next(0.5f); break;
        case 7:
        {
            // oblouk o poloměru 25 m, pohled shora
            FTVARoute Arc;
            const double R = 2500.0;
            for (int32 I = 0; I <= 80; ++I)
            {
                const double A = -PI * 0.5 + (I - 40) * (PI / 80.0) * 1.2;
                const FVector2D P = Studio + FVector2D(FMath::Cos(A) * R, FMath::Sin(A) * R + R);
                Arc.Len.Add(Arc.Pts.Num() ? Arc.Len.Last() + FVector2D::Distance(Arc.Pts.Last(), P) : 0.0);
                Arc.Pts.Add(P);
            }
            Transit->Preview(Model, Arc, Arc.Len.Last() * 0.5);
            Look(Base + FVector(-10, 500, 7000), Base + FVector(0, 500, 0));
            Next(1.5f);
            break;
        }
        case 8: Shot(FString::Printf(TEXT("%s_4_oblouk"), *Transit->ModelName(Model))); Next(0.5f); break;
        default:
            ++Check.Index;
            Check.Step = 1;
            break;
        }
        return;
    }

    // ------------------------------------------------------------ plynulost
    if (CheckMode == TEXT("fps"))
    {
        static const TCHAR* Places[] = {TEXT("Slatina"), TEXT("Brno-střed"), TEXT("Brno-Královo Pole"), TEXT("Brno-Bohunice")};
        const int32 Num = UE_ARRAY_COUNT(Places);
        auto Measure = [this, DeltaSeconds](const FString& Label, float Seconds)
        {
            Check.Frames.Add(DeltaSeconds);
            if (Check.Time < Seconds)
            {
                return false;
            }
            float Sum = 0.f;
            for (float F : Check.Frames) { Sum += F; }
            Check.Frames.Sort();
            const float P99 = Check.Frames[FMath::Min(Check.Frames.Num() - 1, (int32)(Check.Frames.Num() * 0.99f))];
            int32 Vx = 0, Vy = 0;
            GetViewportSize(Vx, Vy);
            Check.Report += FString::Printf(TEXT("%-28s %dx%d  průměr %.0f FPS  1%% nejhorších %.0f FPS  nejdelší snímek %.0f ms\r\n"),
                                            *Label, Vx, Vy, Check.Frames.Num() / Sum, 1.f / P99, Check.Frames.Last() * 1000.f);
            Check.Frames.Reset();
            return true;
        };
        const FTVADistrict* D = Check.Index < Num ? GI->City.FindDistrict(Places[Check.Index]) : nullptr;
        switch (Check.Step)
        {
        case 0:
            ApplySettings();
            StartChapter(0);
            Show(ETVAScreen::Play);
            Next(8.f);
            break;
        case 1:
        {
            if (Check.Index >= Num) { Check.Step = 4; break; }
            Show(ETVAScreen::Play);
            if (D && Check.Index > 0)
            {
                FVector2D At = D->Center, Dir(1, 0);
                City->FindAnyStreetPoint(*D, 3, At, Dir);
                FastTravel(At);
            }
            Next(12.f);
            break;
        }
        case 2: // otočka na místě
            SetControlRotation(FRotator(-8.f, Check.Time * 24.f, 0));
            Check.Wait = 0.f;
            if (Measure(FString(Places[Check.Index]) + TEXT(" – rozhlížení"), 15.f)) { ++Check.Index; Check.Step = 1; Check.Time = 0.f; }
            return;
        case 4:
            SummonCar();
            Next(2.f);
            break;
        case 5: // rychlý přesun městem rychlostí 70 km/h: měří záseky při načítání dlaždic
            Next(0.f);
            break;
        case 6:
        {
            if (!Hero) { Check.Step = 7; break; }
            const FVector P = Hero->GetActorLocation() + FVector(1940.f * DeltaSeconds, 0, 0);
            float Z = 0.f;
            City->HeightAt(FVector2D(P), Z);
            Hero->SetActorLocation(FVector(P.X, P.Y, Z + 600.f), false, nullptr, ETeleportType::TeleportPhysics);
            SetControlRotation(FRotator(-10.f, 0, 0));
            if (Measure(TEXT("průlet 70 km/h (načítání)"), 40.f)) { Check.Step = 7; }
            return;
        }
        case 7:
            Save(TEXT("fps.txt"));
            Quit();
            Check.Step = 99;
            break;
        default: break;
        }
        return;
    }

    // ------------------------------------------------------------ klávesnice a myš
    if (CheckMode == TEXT("ovladani"))
    {
        auto Result = [this](const TCHAR* What, bool bOk, const FString& Detail = FString())
        {
            Check.Report += FString::Printf(TEXT("%s  %s  %s (obrazovka %d)\r\n"), bOk ? TEXT("OK   ") : TEXT("CHYBA"), What, *Detail, (int32)Screen);
            Save(TEXT("ovladani.txt"));
        };
        auto Is = [this, &Result](const TCHAR* What, ETVAScreen Want) { Result(What, Screen == Want); };
        auto ClickOn = [this, &Result](const TCHAR* Label, ETVAScreen Want)
        {
            const bool bFound = Click(TSharedPtr<SWidget>(Root), Label);
            Result(*FString::Printf(TEXT("klik na „%s“"), Label), bFound && Screen == Want, bFound ? TEXT("") : TEXT("tlačítko nenalezeno"));
        };
        auto Flat = [this]() { return Hero ? FVector2D(Hero->GetActorLocation()) : FVector2D::ZeroVector; };
        static FVector2D From;
        static float Yaw0 = 0.f, Zoom0 = 0.f;
        static FRotator Turn;
        switch (Check.Step)
        {
        case 0: Next(4.f); break;
        case 1: ClickOn(TEXT("Kapitoly – mapa Brna"), ETVAScreen::Chapters); Next(1.f); break;
        case 2: Tap(EKeys::Escape); Next(1.f); break;
        case 3: Is(TEXT("Esc z výběru kapitol"), ETVAScreen::Menu); ClickOn(TEXT("Obchod s postavami"), ETVAScreen::Shop); Next(1.f); break;
        case 4: Tap(EKeys::Escape); Next(1.f); break;
        case 5: Is(TEXT("Esc z obchodu"), ETVAScreen::Menu); ClickOn(TEXT("Nastavení"), ETVAScreen::Settings); Next(1.f); break;
        case 6: Tap(EKeys::Escape); Next(1.f); break;
        case 7: Is(TEXT("Esc z nastavení"), ETVAScreen::Menu); Result(TEXT("klik na „Začít hrát“"), Click(TSharedPtr<SWidget>(Root), TEXT("Začít hrát")) && Screen != ETVAScreen::Menu); Next(4.f); break;
        case 8: // úvodní rozhovor mezerníkem
            if (Screen == ETVAScreen::Dialog && Check.Index < 40) { ++Check.Index; Tap(EKeys::SpaceBar); Check.Wait = 0.4f; break; }
            Result(TEXT("rozhovor projit mezerníkem"), Screen == ETVAScreen::Play && Check.Index > 0, FString::Printf(TEXT("%d stisků"), Check.Index));
            From = Flat();
            SendKey(EKeys::W, true);
            Next(2.f);
            break;
        case 9:
            SendKey(EKeys::W, false);
            Result(TEXT("W = chůze"), FVector2D::Distance(From, Flat()) > 150.0, FString::Printf(TEXT("%.1f m"), FVector2D::Distance(From, Flat()) / 100.0));
            From = Flat();
            SendKey(EKeys::LeftShift, true);
            SendKey(EKeys::S, true);
            Next(2.f);
            break;
        case 10:
            SendKey(EKeys::S, false);
            SendKey(EKeys::LeftShift, false);
            Result(TEXT("Shift+S = běh zpět"), FVector2D::Distance(From, Flat()) > 250.0, FString::Printf(TEXT("%.1f m"), FVector2D::Distance(From, Flat()) / 100.0));
            From = Flat();
            SendKey(EKeys::D, true);
            Next(1.5f);
            break;
        case 11:
            SendKey(EKeys::D, false);
            Result(TEXT("D = do strany"), FVector2D::Distance(From, Flat()) > 100.0, FString::Printf(TEXT("%.1f m"), FVector2D::Distance(From, Flat()) / 100.0));
            From = Flat();
            SendKey(EKeys::A, true);
            Next(1.5f);
            break;
        case 12:
            SendKey(EKeys::A, false);
            Result(TEXT("A = do strany"), FVector2D::Distance(From, Flat()) > 100.0, FString::Printf(TEXT("%.1f m"), FVector2D::Distance(From, Flat()) / 100.0));
            Turn = GetControlRotation();
            Check.Index = 0;
            Next(0.5f);
            break;
        case 13:
            if (Check.Index++ < 20) { FSlateApplication::Get().OnRawMouseMove(12, -4); Check.Wait = 0.02f; break; }
            Next(0.5f);
            break;
        case 14:
        {
            const FRotator Now = GetControlRotation();
            Result(TEXT("myš otáčí kameru"), FMath::Abs(FMath::FindDeltaAngleDegrees(Turn.Yaw, Now.Yaw)) > 3.f,
                   FString::Printf(TEXT("o %.0f° vodorovně, %.0f° svisle"), FMath::FindDeltaAngleDegrees(Turn.Yaw, Now.Yaw), FMath::FindDeltaAngleDegrees(Turn.Pitch, Now.Pitch)));
            Tap(EKeys::M);
            Next(1.f);
            break;
        }
        case 15: Is(TEXT("M = mapa"), ETVAScreen::Map); Zoom0 = MapZoom;
            FSlateApplication::Get().ProcessMouseWheelOrGestureEvent(FPointerEvent(0, FSlateApplication::Get().GetCursorPos(), FSlateApplication::Get().GetCursorPos(), TSet<FKey>(), EKeys::MouseWheelAxis, 1.f, FModifierKeysState()), nullptr);
            Next(1.f); break;
        case 16: Result(TEXT("kolečko přibližuje mapu"), MapZoom > Zoom0, FString::Printf(TEXT("%.1f na %.1f"), Zoom0, MapZoom)); Tap(EKeys::M); Next(1.f); break;
        case 17: Is(TEXT("M zavře mapu"), ETVAScreen::Play); Tap(EKeys::H); Next(1.f); break;
        case 18: Is(TEXT("H = ovládání"), ETVAScreen::Help); Tap(EKeys::Escape); Next(1.f); break;
        case 19: Is(TEXT("Esc zavře ovládání"), ETVAScreen::Play); Tap(EKeys::N); Next(1.f); break;
        case 20: Is(TEXT("N = zápisník"), ETVAScreen::Notebook); Tap(EKeys::N); Next(1.f); break;
        case 21: Is(TEXT("N zavře zápisník"), ETVAScreen::Play); Tap(EKeys::Escape); Next(1.f); break;
        case 22: Is(TEXT("Esc = pauza"), ETVAScreen::Pause); ClickOn(TEXT("Ovládání"), ETVAScreen::Help); Next(1.f); break;
        case 23: Tap(EKeys::Escape); Next(1.f); break;
        case 24: Is(TEXT("Esc zpět do pauzy"), ETVAScreen::Pause); Tap(EKeys::Escape); Next(1.f); break;
        case 25: Is(TEXT("Esc zavře pauzu"), ETVAScreen::Play); From = Flat(); SendKey(EKeys::W, true); Next(1.f); break;
        case 26:
            SendKey(EKeys::W, false);
            Result(TEXT("chůze po návratu z nabídky"), FVector2D::Distance(From, Flat()) > 60.0, FString::Printf(TEXT("%.1f m"), FVector2D::Distance(From, Flat()) / 100.0));
            if (Client && Hero)
            {
                const FVector At = Client->GetActorLocation() + Client->GetActorForwardVector() * 180.f;
                Hero->SetActorLocation(At + FVector(0, 0, 20), false, nullptr, ETeleportType::TeleportPhysics);
            }
            Next(1.5f);
            break;
        case 27: Tap(EKeys::E); Check.Index = 0; Next(1.f); break;
        case 28: Is(TEXT("E = rozhovor se zákazníkem"), ETVAScreen::Dialog); Next(0.2f); break;
        case 29:
            if (Screen == ETVAScreen::Dialog && Check.Index < 40) { ++Check.Index; Tap(EKeys::E); Check.Wait = 0.4f; break; }
            Next(1.f);
            break;
        case 30:
            if (Screen != ETVAScreen::Quiz) { Result(TEXT("po rozhovoru přijde otázka"), false); Check.Step = 33; break; }
            Result(TEXT("po rozhovoru přijde otázka"), true);
            Tap(EKeys::One);
            Next(1.f);
            break;
        case 31: Result(TEXT("klávesa 1 vybere odpověď"), Screen == ETVAScreen::Quiz && Quiz.Answered()); Tap(EKeys::SpaceBar); Next(1.f); break;
        case 32: Result(TEXT("mezerník pokračuje z otázky"), Screen != ETVAScreen::Quiz || !Quiz.Answered()); Next(0.5f); break;
        case 33: // zbytek rozhovorů a otázek zakázky, pak auto
            if (Screen == ETVAScreen::Dialog && Check.Index < 200) { ++Check.Index; Tap(EKeys::SpaceBar); Check.Wait = 0.3f; break; }
            if (Screen == ETVAScreen::Quiz && Check.Index < 200) { ++Check.Index; if (Quiz.Answered()) { Tap(EKeys::SpaceBar); } else { Tap(EKeys::One); } Check.Wait = 0.4f; break; }
            if (Screen == ETVAScreen::Video && Check.Index < 200) { ++Check.Index; Tap(EKeys::SpaceBar); Check.Wait = 0.5f; break; }
            Is(TEXT("zakázka dokončena a hra běží"), ETVAScreen::Play);
            Tap(EKeys::V);
            Next(2.f);
            break;
        case 34:
            Result(TEXT("V = přivolat auto"), Car != nullptr);
            if (Car && Hero) { Hero->SetActorLocation(Car->GetActorLocation() + Car->GetActorRightVector() * 230.f + FVector(0, 0, 60), false, nullptr, ETeleportType::TeleportPhysics); }
            Next(1.f);
            break;
        case 35: Tap(EKeys::E); Next(1.f); break;
        case 36: Result(TEXT("E = nastoupit do auta"), IsDriving()); From = Car ? FVector2D(Car->GetActorLocation()) : FVector2D::ZeroVector; SendKey(EKeys::W, true); Next(2.f); break;
        case 37:
        {
            SendKey(EKeys::W, false);
            const double Moved = Car ? FVector2D::Distance(From, FVector2D(Car->GetActorLocation())) : 0.0;
            Result(TEXT("W = jízda autem"), Moved > 200.0, FString::Printf(TEXT("%.1f m"), Moved / 100.0));
            SendKey(EKeys::SpaceBar, true);
            Next(2.f);
            break;
        }
        case 38: SendKey(EKeys::SpaceBar, false); Tap(EKeys::E); Next(1.f); break;
        case 39: Result(TEXT("E = vystoupit z auta"), !IsDriving()); Yaw0 = 0.f; Next(0.5f); break;
        default:
            Save(TEXT("ovladani.txt"));
            Quit();
            Check.Step = 99;
            break;
        }
        return;
    }

    // ------------------------------------------------------------ zvuk
    if (CheckMode == TEXT("zvuk"))
    {
        FAudioDevice* Device = GetWorld()->GetAudioDeviceRaw();
        auto Note = [](const TCHAR* What) { Check.Report += FString::Printf(TEXT("%-34s špička %d/1000\r\n"), What, Check.Audio.Take()); };
        switch (Check.Step)
        {
        case 0:
            if (!Device) { Check.Report = TEXT("Zvukové zařízení není k dispozici.\r\n"); Save(TEXT("zvuk.txt")); Quit(); Check.Step = 99; break; }
            FApp::SetUnfocusedVolumeMultiplier(1.f);
            Device->RegisterSubmixBufferListener(&Check.Audio);
            Next(3.f);
            break;
        case 1: Check.Audio.Take(); Next(2.f); break;
        case 2: Note(TEXT("ticho v menu")); StartChapter(0); Next(3.f); break;
        case 3:
            Note(TEXT("úvodní dialog kapitoly 1"));
            Check.Report += FString::Printf(TEXT("klíč prvního dialogu: '%s', obrazovka %d\r\n"),
                                            Dialog.Lines.Num() ? *Dialog.Lines[0].Voice : TEXT(""), (int32)Screen);
            NextLine();
            Next(3.f);
            break;
        case 4: Note(TEXT("druhá replika")); StopVoice(); Next(2.f); break;
        case 5: Check.Audio.Take(); Next(2.f); break;
        case 6: Note(TEXT("ticho po zastavení")); PlayVideo(TEXT("alarm"), []() {}); Next(5.f); break;
        case 7: Note(TEXT("video alarm")); SkipVideo(); Next(1.f); break;
        case 8: Check.Audio.Take(); PlayVideo(TEXT("finale"), []() {}); Next(5.f); break;
        case 9: Note(TEXT("video finale")); SkipVideo(); Next(1.f); break;
        case 10:
            Device->UnregisterSubmixBufferListener(&Check.Audio);
            Save(TEXT("zvuk.txt"));
            Next(1.f);
            break;
        case 11: Quit(); Check.Step = 99; break;
        default: break;
        }
        return;
    }
}
