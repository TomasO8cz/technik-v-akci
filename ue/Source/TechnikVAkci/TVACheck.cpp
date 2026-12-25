// Kontrolní režimy hry (parametr -TVACheck=vozy|fps|zvuk|most|mise|klepani|ovladani|texty|nad|auto|jizda|ridic). Výstupy jdou do Saved/Kontrola.
#include "ProceduralMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "TVAGame.h"
#include "TVAPerf.h"
#include "RHI.h"
#include "RenderCore.h"
#include "GameFramework/SpringArmComponent.h"
#include "MediaPlayer.h"
#include "TVACity.h"
#include "TVAPawns.h"
#include "TVATransit.h"
#include "TVAUI.h"

#include "AudioDevice.h"
#include "ISubmixBufferListener.h"
#include "TVASound.h"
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
#include "UObject/UObjectIterator.h"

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

void ATVAPlayerController::TickPerf(float DeltaSeconds)
{
    struct FPhase
    {
        TArray<float> Frames;
        double Game = 0, Render = 0, Gpu = 0;
    };
    static FPhase Phase;
    static float Time = 0.f;
    static FVector2D Pos, Dir(1, 0);
    static int32 Step = 0;
    auto Report = [this](const TCHAR* Name)
    {
        TArray<float> F = Phase.Frames;
        F.Sort();
        if (F.Num())
        {
            double Sum = 0;
            int32 Slow = 0;
            for (float V : F) { Sum += V; Slow += V > 50.f; }
            Check.Report += FString::Printf(TEXT("%s: snímků %d, průměr %.1f ms (%.0f fps), medián %.1f, 99 %% %.1f, nejhorší %.0f, nad 50 ms %d; hra %.1f, vykreslování %.1f, grafika %.1f ms; %s\r\n"),
                Name, F.Num(), Sum / F.Num(), 1000.0 * F.Num() / Sum, F[F.Num() / 2], F[F.Num() * 99 / 100], F.Last(), Slow,
                Phase.Game / F.Num(), Phase.Render / F.Num(), Phase.Gpu / F.Num(), *GTVAPerf.Take());
        }
        Phase = FPhase();
        Save(TEXT("vykon.txt"));
    };
    Time += DeltaSeconds;
    if (Step == 0)
    {
        if (Time < 3.f) { return; }
        StartChapter(GI->Chapters.IndexOfByPredicate([](const FTVAChapter& C) { return C.bReady; }));
        Step = 1;
        Time = 0.f;
        return;
    }
    for (int32 I = 0; I < 30 && Screen == ETVAScreen::Dialog; ++I) { NextLine(); }
    if (Screen != ETVAScreen::Play || !Hero) { return; }
    Phase.Frames.Add(DeltaSeconds * 1000.f);
    Phase.Game += FPlatformTime::ToMilliseconds(GGameThreadTime);
    Phase.Render += FPlatformTime::ToMilliseconds(GRenderThreadTime);
    Phase.Gpu += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles());
    if (Step == 1)
    {
        Step = 2;
        Time = 0.f;
        Phase = FPhase();
        Pos = FVector2D(PlayerPos());
        GTVAPerf.Take();
    }
    else if (Step == 2)
    {
        AddYawInput(DeltaSeconds * 12.f);
        if (Time > 30.f) { Report(TEXT("stání po startu")); Step = 3; Time = 0.f; }
    }
    else if (Step <= 5)
    {
        // přesun 50 km/h po městě, ať se načítají nové dlaždice
        Pos += Dir * 1400.f * DeltaSeconds;
        float Z;
        if (City->HeightAt(Pos, Z))
        {
            Hero->SetActorLocation(FVector(Pos.X, Pos.Y, Z + 150.f), false, nullptr, ETeleportType::TeleportPhysics);
        }
        SetControlRotation(FRotator(-10.f, FVector(Dir.X, Dir.Y, 0).Rotation().Yaw, 0));
        if (Time > 60.f)
        {
            Report(*FString::Printf(TEXT("přesun %d. minuta"), Step - 2));
            Dir = FVector2D(-Dir.Y, Dir.X);
            ++Step;
            Time = 0.f;
        }
    }
    else
    {
        UKismetSystemLibrary::QuitGame(this, this, EQuitPreference::Quit, false);
    }
}

void ATVAPlayerController::TickCheck(float DeltaSeconds)
{
    Check.Time += DeltaSeconds;
    Check.Wait -= DeltaSeconds;
    if (CheckMode == TEXT("vykon"))
    {
        TickPerf(DeltaSeconds);
        return;
    }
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

    // ------------------------------------------------------------ servisní dodávka hráče
    // ------------------------------------------------------------ načítací obrazovka a záseky po ní
    if (CheckMode == TEXT("nacteni"))
    {
        static float Longest = 0.f;
        static int32 Frames = 0, Slow = 0;
        if (Check.Step == 3 && Check.Time < 12.f) // měří se každý snímek
        {
            Longest = FMath::Max(Longest, DeltaSeconds);
            Slow += DeltaSeconds > 0.05f;
            ++Frames;
            return;
        }
        switch (Check.Step)
        {
        case 0: StartChapter(0); Next(1.5f); break;
        case 1: FScreenshotRequest::RequestScreenshot(FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Kontrola/nacteni_1.png")), true, false); Next(0.5f); break;
        case 2:
            if (Screen == ETVAScreen::Loading) { break; }
            Check.Report += FString::Printf(TEXT("%s  nacitani trvalo %.1f s, chybi dlazdic %d\r\n"),
                                            LoadingTime > 0.f && LoadingTime < 59.f ? TEXT("OK   ") : TEXT("CHYBA"), LoadingTime, City->Missing(PlayerPos()));
            Longest = 0.f;
            Frames = Slow = 0;
            Next(0.f);
            break;
        case 3:
            Check.Report += FString::Printf(TEXT("      po nacteni 12 s: nejdelsi snimek %.0f ms, pres 50 ms %d z %d\r\n"), Longest * 1000.f, Slow, Frames);
            Shot(TEXT("nacteni_2"));
            Next(0.5f);
            break;
        default: Save(TEXT("nacteni.txt")); Quit(); Check.Step = 99; break;
        }
        return;
    }

    // ------------------------------------------------------------ povrch silnic: schody a zaseknutí auta
    if (CheckMode == TEXT("povrch"))
    {
        static const TCHAR* Places[][2] = {{TEXT("Černovice"), TEXT("Ostravská")}, {TEXT("Černovice"), TEXT("Otakara Ševčíka")},
                                           {TEXT("Židenice"), TEXT("Táborská")}, {TEXT("Slatina"), TEXT("Tuřanka")},
                                           {TEXT("Líšeň"), TEXT("Jírova")}, {TEXT("Bystrc"), TEXT("Kubíčkova")}};
        static ATVACar* Van = nullptr;
        static TArray<FVector2D> Path;
        static int32 Aim = 0;
        static float Driven = 0.f, Stuck = 0.f, Worst = 0.f;
        static FVector Last;
        const int32 Count = UE_ARRAY_COUNT(Places);
        if (Check.Step == 2 && Van && Check.Time < 30.f) // jízda po trase
        {
            const FVector2D Here(Van->GetActorLocation());
            while (Aim + 1 < Path.Num() && FVector2D::Distance(Here, Path[Aim]) < 900.0) { ++Aim; }
            const FVector2D To = Path[Aim] - Here;
            const float Error = FMath::FindDeltaAngleDegrees(Van->GetActorRotation().Yaw, FMath::RadiansToDegrees(FMath::Atan2(To.Y, To.X)));
            Van->Drive(Van->SpeedKmh() < (FMath::Abs(Error) > 25.f ? 15.f : 40.f) ? 1.f : 0.f, FMath::Clamp(Error / 25.f, -1.f, 1.f), false);
            const FVector Now = Van->GetActorLocation();
            Driven += FVector::Dist2D(Now, Last) / 100.f;
            Last = Now;
            Stuck = Van->SpeedKmh() < 3.f && Check.Time > 3.f ? Stuck + DeltaSeconds : 0.f;
            Worst = FMath::Max(Worst, Stuck);
            if (Stuck > 3.f && Stuck - DeltaSeconds <= 3.f)
            {
                Check.Report += FString::Printf(TEXT("      auto stoji po %.0f m u %.1f/%.1f vysce %.0f cm, smer %.0f, cil %.1f/%.1f\r\n"), Driven,
                                                Now.X / 100.0, Now.Y / 100.0, Now.Z, Van->GetActorRotation().Yaw, Path[Aim].X / 100.0, Path[Aim].Y / 100.0);
            }
            Hero->SetActorLocation(Now + FVector(0, 0, 3000.f), false, nullptr, ETeleportType::TeleportPhysics); // ať se kolem vozu načítá mapa
            return;
        }
        if (Check.Step == 0) { StartChapter(0); Dialog = FTVADialog(); Show(ETVAScreen::Play); Next(2.f); return; }
        if (Check.Index >= Count) { Save(TEXT("povrch.txt")); Quit(); Check.Step = 99; return; }
        const FString District = Places[Check.Index][0], Street = Places[Check.Index][1];
        int32 Only = -1; // -TVAStreet=N zkusí jen N-tou ulici a vypíše každý schod
        FParse::Value(FCommandLine::Get(), TEXT("TVAStreet="), Only);
        if (Check.Step == 1 && Only >= 0 && Check.Index != Only) { ++Check.Index; return; }
        if (Check.Step == 1)
        {
            const FTVADistrict* D = GI->City.FindDistrict(District);
            if (!D) { D = GI->City.FindDistrict(TEXT("Brno-") + District); }
            FVector2D P, Dir;
            FTVASpot Spot;
            if (!D || !City->FindStreetPoint(Street, *D, 11, P, Dir) || !Streets.Nearest(P, Dir, 3000.0, true, Spot))
            {
                Check.Report += FString::Printf(TEXT("-     %s: ulice nenalezena\r\n"), *Street);
                ++Check.Index;
                return;
            }
            FVector2D Lane, Ahead;
            Streets.LanePose(Spot, 0.0, Lane, Ahead);
            City->LoadImmediate(FVector(Lane, 0), 60000.f);
            float Z = 0.f;
            City->HeightAt(Lane, Z);
            Hero->SetActorLocation(FVector(Lane, Z + 3000.f), false, nullptr, ETeleportType::TeleportPhysics);
            Hero->GetCharacterMovement()->SetMovementMode(MOVE_None);
            if (!Streets.Route(Lane, Ahead, Lane + Ahead * 40000.0, Path) || Path.Num() < 2)
            {
                Check.Report += FString::Printf(TEXT("-     %s: bez trasy\r\n"), *Street);
                ++Check.Index;
                return;
            }
            // po trase po 1 m: skoky výšky v ose a 1,5 m vlevo a vpravo
            TArray<FVector2D> Dense;
            for (int32 I = 1; I < Path.Num() && Dense.Num() < 300; ++I)
            {
                const double Len = FVector2D::Distance(Path[I - 1], Path[I]);
                for (double S = 0.0; S < Len && Dense.Num() < 300; S += 100.0) { Dense.Add(FMath::Lerp(Path[I - 1], Path[I], S / FMath::Max(1.0, Len))); }
            }
            int32 Steps = 0, Holes = 0, Cracks = 0;
            float Max = 0.f;
            FVector2D Where = Lane;
            for (const float Side : {-150.f, 0.f, 150.f})
            {
                float Before = 0.f;
                bool bHave = false;
                for (int32 I = 0; I + 1 < Dense.Num(); ++I)
                {
                    const FVector2D T = (Dense[I + 1] - Dense[I]).GetSafeNormal();
                    const FVector2D At = Dense[I] + FVector2D(-T.Y, T.X) * Side;
                    float H = 0.f;
                    City->HeightAt(At, H);
                    FHitResult Hit;
                    FCollisionQueryParams Q(SCENE_QUERY_STAT(TVASurf), true);
                    const float Top = bHave ? Before + 150.f : RoadAt(At, Streets.Bridge(Spot)).Z + 150.f;
                    if (!GetWorld()->LineTraceSingleByChannel(Hit, FVector(At, Top), FVector(At, Top - 1500.f), ECC_WorldStatic, Q))
                    {
                        ++Holes;
                        bHave = false;
                        continue;
                    }
                    if (bHave && Before - Hit.Location.Z > 100.f)
                    {
                        // úzká spára mezi dvěma pásy (auto i hráč ji přejdou): zkusit o 25 cm dál
                        const FVector2D Near = At + T * 25.0;
                        FHitResult Again;
                        if (GetWorld()->LineTraceSingleByChannel(Again, FVector(Near, Top), FVector(Near, Top - 1500.f), ECC_WorldStatic, Q) &&
                            Before - Again.Location.Z < 100.f)
                        {
                            ++Cracks;
                            Hit = Again;
                        }
                    }
                    if (bHave)
                    {
                        const float Step = FMath::Abs(Hit.Location.Z - Before);
                        Steps += Step > 18.f;
                        if (Step > 18.f && Only >= 0 && Steps <= 12)
                        {
                            Check.Report += FString::Printf(TEXT("      %d m, bok %.0f: %.0f -> %.0f cm u %.1f/%.1f na %s\r\n"), I, Side, Before,
                                                            Hit.Location.Z, At.X / 100.0, At.Y / 100.0, *GetNameSafe(Hit.GetComponent()));
                        }
                        if (Step > Max) { Max = Step; Where = At; }
                    }
                    Before = Hit.Location.Z;
                    bHave = true;
                }
            }
            Check.Report += FString::Printf(TEXT("%s  %s: %d m trasy, schodu nad 18 cm %d, nejvyssi %.0f cm u %.0f/%.0f, der %d, uzkych spar %d\r\n"),
                                            Steps <= 3 && !Holes ? TEXT("OK   ") : TEXT("CHYBA"), *Street, Dense.Num(), Steps, Max, Where.X / 100.0,
                                            Where.Y / 100.0, Holes, Cracks);
            if (!Van)
            {
                Van = GetWorld()->SpawnActor<ATVACar>(FVector(Lane, Z + 200.f), FRotator::ZeroRotator);
            }
            Van->Place(RoadAt(Lane, Streets.Bridge(Spot)), FMath::RadiansToDegrees(FMath::Atan2(Ahead.Y, Ahead.X)));
            Last = Van->GetActorLocation();
            Aim = 1;
            Driven = Stuck = Worst = 0.f;
            Next(0.f);
            return;
        }
        Van->Drive(0.f, 0.f, true);
        Check.Report += FString::Printf(TEXT("%s  %s: auto ujelo %.0f m za 30 s, nejdelsi stani %.1f s\r\n"),
                                        Driven > 120.f && Worst < 4.f ? TEXT("OK   ") : TEXT("CHYBA"), *Street, Driven, Worst);
        Shot(FString::Printf(TEXT("povrch_%d"), Check.Index + 1));
        ++Check.Index;
        Check.Step = 1;
        Check.Wait = 1.f;
        return;
    }

    if (CheckMode == TEXT("auto"))
    {
        const FVector Base(Studio.X, Studio.Y, 0);
        static const FVector Views[] = {{600, -620, 260}, {0, -950, 140}, {-640, 520, 300}, {900, 0, 170}, {-900, 0, 200}};
        if (Check.Step == 0)
        {
            Show(ETVAScreen::Play);
            ViewCam->GetCameraComponent()->SetFieldOfView(40.f);
            Block(GetWorld(), TEXT("/Engine/BasicShapes/Cube.Cube"), Base + FVector(0, 0, -10), FVector(90, 90, 0.1), FLinearColor(0.12f, 0.12f, 0.12f));
            Block(GetWorld(), TEXT("/Engine/BasicShapes/Cylinder.Cylinder"), Base + FVector(0, 260, 90), FVector(0.45, 0.45, 1.8), FLinearColor(0.1f, 0.3f, 0.9f));
            if (ATVACar* Van = GetWorld()->SpawnActor<ATVACar>(Base + FVector(0, 0, 97), FRotator::ZeroRotator))
            {
                Van->Place(Base, 0.f);
            }
            Next(4.f);
            return;
        }
        const int32 View = (Check.Step - 1) / 2;
        if (View >= (int32)UE_ARRAY_COUNT(Views)) { Quit(); Check.Step = 99; return; }
        if ((Check.Step - 1) % 2 == 0)
        {
            const FVector From = Base + Views[View], At = Base + FVector(0, 0, 110);
            ViewCam->SetActorLocationAndRotation(From, (At - From).Rotation());
            Next(1.5f);
        }
        else
        {
            Shot(FString::Printf(TEXT("auto_%d"), View + 1));
            Next(0.5f);
        }
        return;
    }

    // ------------------------------------------------------------ jízda dodávky na zkušební ploše
    if (CheckMode == TEXT("jizda"))
    {
        static ATVACar* Van = nullptr;
        const FVector Base(Studio.X, Studio.Y, 0);
        auto Start = [&](float X, float Y, float Yaw, float Throttle, float Steer)
        {
            Van->Place(Base + FVector(X, Y, 0), Yaw);
            Van->Drive(Throttle, Steer, false);
            ViewCam->SetActorLocationAndRotation(Base + FVector(X + 600, Y - 1500, 700), FRotator(-24, 90, 0));
        };
        auto Note = [&](const TCHAR* What, bool bOk)
        {
            const FVector L = Van->GetActorLocation() - Base;
            const FRotator R = Van->GetActorRotation();
            Check.Report += FString::Printf(TEXT("%s  %s  x %.0f y %.0f z %.0f  smer %.0f  naklon %.1f/%.1f  rychlost %.0f km/h\r\n"),
                                            bOk ? TEXT("OK   ") : TEXT("CHYBA"), What, L.X, L.Y, L.Z, R.Yaw, R.Pitch, R.Roll, Van->SpeedKmh());
        };
        const FVector L = Van ? Van->GetActorLocation() - Base : FVector::ZeroVector;
        switch (Check.Step)
        {
        case 0:
        {
            Show(ETVAScreen::Play);
            const TCHAR* Cube = TEXT("/Engine/BasicShapes/Cube.Cube");
            Block(GetWorld(), Cube, Base + FVector(0, 0, -50), FVector(120, 120, 1), FLinearColor(0.12f, 0.12f, 0.12f));
            Block(GetWorld(), Cube, Base + FVector(2000, 0, 150), FVector(1, 44, 3), FLinearColor(0.4f, 0.1f, 0.1f));      // zeď
            Block(GetWorld(), Cube, Base + FVector(0, 2200, 6), FVector(4, 6, 0.12f), FLinearColor(0.3f, 0.3f, 0.3f));      // obrubník 12 cm
            Block(GetWorld(), Cube, Base + FVector(-2500, -2500, 50), FVector(14, 8, 1), FLinearColor(0.2f, 0.25f, 0.3f));  // plošina 1 m
            Van = GetWorld()->SpawnActor<ATVACar>(Base + FVector(-2500, 0, 97), FRotator::ZeroRotator);
            Start(-2500, 0, 0, 1.f, 0.f);
            Next(6.f);
            break;
        }
        case 1:
            Note(TEXT("celni naraz do zdi (stred pred x 1730)"), L.X < 1735.f && L.X > 900.f);
            Shot(TEXT("jizda_1_zed"));
            Next(0.5f);
            break;
        case 2: Start(200, -900, 35, 1.f, 0.f); Next(3.5f); break;
        case 3:
            Note(TEXT("sikmy naraz: svezt se po zdi, neprojet"), L.X < 1900.f);
            Start(-2500, 0, 0, 1.f, 1.f);
            Next(2.f);
            break;
        case 4:
            Note(TEXT("zatacka vpravo (smer roste)"), Van->GetActorRotation().Yaw > 40.f);
            {
                TArray<UProceduralMeshComponent*> Parts;
                Van->GetComponents(Parts);
                for (const UProceduralMeshComponent* W : Parts)
                {
                    if (W != Van->Body)
                    {
                        const FRotator A = W->GetRelativeRotation();
                        Check.Report += FString::Printf(TEXT("      kolo x %.0f y %.0f  natoceni %.1f  otoceni %.1f\r\n"),
                                                        W->GetRelativeLocation().X, W->GetRelativeLocation().Y, A.Yaw, A.Pitch);
                    }
                }
            }
            Shot(TEXT("jizda_2_zatacka"));
            Next(0.5f);
            break;
        case 5: Start(-1400, 2200, 0, 1.f, 0.f); Next(2.6f); break;
        case 6:
            Note(TEXT("pres obrubnik dal (x za 300)"), L.X > 300.f && FMath::Abs(L.Z - 97.f) < 30.f);
            Start(-3000, -2500, 0, 1.f, 0.f);
            Van->Place(Base + FVector(-3000, -2500, 100), 0.f);
            Van->Drive(1.f, 0.f, false);
            Next(3.2f);
            break;
        case 7:
            Note(TEXT("sjezd z plosiny 1 m na zem"), L.X > -1600.f && FMath::Abs(L.Z - 97.f) < 15.f);
            Van->Drive(0.f, 0.f, true);
            Next(2.f);
            break;
        case 8:
            Note(TEXT("brzda zastavi"), Van->SpeedKmh() < 1.f);
            Van->Drive(-1.f, 0.f, false);
            Next(2.f);
            break;
        case 9:
            Note(TEXT("couvani"), Van->SpeedKmh() > 10.f);
            Van->Drive(0.f, 1.f, true);
            Next(1.5f);
            break;
        case 10:
            ViewCam->SetActorLocationAndRotation(Van->GetActorLocation() + FVector(0, -800, 60), FRotator(-4, 90, 0));
            Next(0.5f);
            break;
        case 11: Shot(TEXT("jizda_3_kola")); Next(0.5f); break;
        // natočení kol vpravo za stání: shora bez karoserie, zepředu a z místa hráčovy kamery
        case 12:
            Start(0, 0, 0, 0.f, 1.f);
            Van->Body->SetVisibility(false, true);
            ViewCam->SetActorLocationAndRotation(Base + FVector(0, 0, 900), FRotator(-90, 0, 0));
            Next(2.f);
            break;
        case 13:
        {
            TArray<UProceduralMeshComponent*> Parts;
            Van->GetComponents(Parts);
            for (const UProceduralMeshComponent* W : Parts)
            {
                if (W != Van->Body)
                {
                    const FVector Where = W->GetRelativeLocation();
                    const FVector Axle = Van->GetActorTransform().InverseTransformVectorNoScale(W->GetRightVector());
                    const float Turned = FMath::RadiansToDegrees(FMath::Atan2(-Axle.X, Axle.Y));
                    const bool bOk = Where.X > 0 ? Turned > 20.f : FMath::Abs(Turned) < 1.f;
                    Check.Report += FString::Printf(TEXT("%s  %s %s kolo natoceno o %.1f st.\r\n"), bOk ? TEXT("OK   ") : TEXT("CHYBA"),
                                                    Where.X > 0 ? TEXT("predni") : TEXT("zadni"), Where.Y > 0 ? TEXT("prave") : TEXT("leve"), Turned);
                }
            }
            Shot(TEXT("jizda_4_kola_shora"));
            Next(0.5f);
            break;
        }
        case 14:
            Van->Body->SetVisibility(true, true);
            ViewCam->SetActorLocationAndRotation(Base + FVector(750, 0, 130), FRotator(-4, 180, 0));
            Next(0.5f);
            break;
        case 15: Shot(TEXT("jizda_5_kola_zepredu")); Next(0.5f); break;
        case 16: ViewCam->SetActorLocationAndRotation(Base + FVector(-720, 0, 330), FRotator(-18, 0, 0)); Next(0.5f); break;
        case 17: Shot(TEXT("jizda_6_kola_zezadu")); Next(0.5f); break;
        default: Save(TEXT("jizda.txt")); Quit(); Check.Step = 99; break;
        }
        return;
    }

    // ------------------------------------------------------------ řízení MHD
    if (CheckMode == TEXT("uvnitr"))
    {
        switch (Check.Step)
        {
        case 0:
            StartChapter(0);
            Show(ETVAScreen::Play);
            Next(8.f);
            break;
        case 1:
        {
            FVector2D Center(PlayerPos());
            for (const auto& S : Transit->GetStops())
            {
                if (S.Name == TEXT("Hlavní nádraží")) { Center = S.Pos; break; }
            }
            int32 Stop = -1;
            double Best = 1e18;
            for (int32 I = 0; I < Transit->GetStops().Num(); ++I)
            {
                const double D = FVector2D::Distance(Transit->GetStops()[I].Pos, Center);
                const float Wait = Transit->SecondsToDeparture(I, GameSeconds, TEXT("tram"));
                if (D < Best && Wait > 25.f && Wait < 170.f) { Best = D; Stop = I; }
            }
            if (Stop < 0) { Check.Report = TEXT("CHYBA  zadna zastavka s odjezdem\r\n"); Check.Step = 99; Save(TEXT("uvnitr.txt")); Quit(); break; }
            FastTravel(Transit->GetStops()[Stop].Pos + FVector2D(350, 350));
            Show(ETVAScreen::Play);
            Check.Index = 0;
            Next(3.f);
            break;
        }
        case 2:
        {
            Show(ETVAScreen::Play);
            const int32 Trip = Transit->Boardable(Hero->GetActorLocation());
            if (Trip < 0 && Check.Index++ < 200) { Check.Wait = 1.f; break; }
            if (Trip >= 0) { BoardTrip(Trip); }
            Check.Report += FString::Printf(TEXT("%s  nastup: %s\r\n"), bInside ? TEXT("OK   ") : TEXT("CHYBA"), Trip >= 0 ? *Transit->TripLabel(Trip) : TEXT("zadny vuz"));
            Next(2.f);
            break;
        }
        case 3:
            Shot(TEXT("uvnitr_1_u_dveri"));
            Next(0.5f);
            break;
        case 4:
            if (bInside)
            {
                Check.Report += Transit->WalkTest(RideTrip, Walker);
                Transit->ToCab(RideTrip, Walker);
                SetControlRotation(FRotator(-6.f, RideYaw, 0));
            }
            Next(1.f);
            break;
        case 5:
            Shot(TEXT("uvnitr_2_kabina"));
            Next(0.5f);
            break;
        case 6:
            SetControlRotation(FRotator(-10.f, RideYaw + 180.f, 0));
            Next(1.f);
            break;
        case 7:
            Shot(TEXT("uvnitr_3_dozadu"));
            Next(0.5f);
            break;
        case 8:
            if (bInside && Transit->ToggleSeat(RideTrip, Walker)) { SetControlRotation(FRotator(-8.f, RideYaw + 90.f, 0)); }
            else if (bInside)
            {
                // od kabiny dojít k nejbližšímu sedadlu
                for (int32 I = 0; I < 80 && Walker.Seat < 0; ++I)
                {
                    Transit->Walk(RideTrip, Walker, FVector2D(FRotator(0, RideYaw + 180.f, 0).Vector()) * 5.0);
                    Transit->ToggleSeat(RideTrip, Walker);
                }
            }
            Check.Report += FString::Printf(TEXT("%s  sezeni\r\n"), Walker.Seat >= 0 ? TEXT("OK   ") : TEXT("CHYBA"));
            Next(25.f);
            break;
        case 9:
            Shot(TEXT("uvnitr_4_sedim_za_jizdy"));
            Next(0.5f);
            break;
        default:
            Check.Step = 99;
            Save(TEXT("uvnitr.txt"));
            Quit();
            break;
        }
        return;
    }

    if (CheckMode == TEXT("ridic"))
    {
        auto Note = [&](const TCHAR* What, bool bOk, const FString& Extra = FString())
        {
            Check.Report += FString::Printf(TEXT("%s  %s  %s\r\n"), bOk ? TEXT("OK   ") : TEXT("CHYBA"), What, *Extra);
        };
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
            // nejbližší zastávka, odkud za chvíli něco jede; přednostně šalina
            int32 Stop = -1;
            double Best = 1e18;
            // od hlavního nádraží vede každá trasa přes výhybky
            FVector2D Center(PlayerPos());
            for (const auto& S : Transit->GetStops())
            {
                if (S.Name == TEXT("Hlavní nádraží")) { Center = S.Pos; break; }
            }
            for (const TCHAR* Type : {TEXT("tram"), static_cast<const TCHAR*>(nullptr)})
            {
                for (int32 I = 0; I < Transit->GetStops().Num(); ++I)
                {
                    const double D = FVector2D::Distance(Transit->GetStops()[I].Pos, Center);
                    const float Wait = Transit->SecondsToDeparture(I, GameSeconds, Type);
                    if (D < 300000.0 && D < Best && Wait > 25.f && Wait < 170.f)
                    {
                        Best = D;
                        Stop = I;
                    }
                }
                if (Stop >= 0) { break; }
            }
            Note(TEXT("zastavka s odjezdem"), Stop >= 0, Stop >= 0 ? Transit->GetStops()[Stop].Name : FString());
            if (Stop < 0) { Check.Step = 99; Save(TEXT("ridic.txt")); Quit(); break; }
            FastTravel(Transit->GetStops()[Stop].Pos + FVector2D(350, 350));
            Show(ETVAScreen::Play);
            Check.Index = 0;
            Next(3.f);
            break;
        }
        case 2:
            Show(ETVAScreen::Play);
            if (Transit->Boardable(Hero->GetActorLocation()) < 0 && Check.Index++ < 200) { Check.Wait = 1.f; break; }
            if (const int32 Trip = Transit->Boardable(Hero->GetActorLocation()); Trip >= 0)
            {
                BoardTrip(Trip);
                Note(TEXT("nastup dvermi"), bInside, Transit->TripLabel(Trip));
                KeyTakeOver();
                Note(TEXT("F u dveri neprevezme"), !Transit->IsDriven() || Transit->AtCab(Trip, Walker));
                if (!Transit->IsDriven()) { Transit->ToCab(Trip, Walker); }
            }
            if (!Transit->IsDriven()) { KeyTakeOver(); }
            Note(TEXT("F = prevzit rizeni"), Transit->IsDriven(), Transit->DriveStatus(GameSeconds));
            Next(1.5f);
            break;
        case 3:
            Shot(TEXT("ridic_1_zastavka"));
            Next(0.5f);
            break;
        case 4:
        {
            if (Transit->Driving().bDoors) { Interact(); }
            Note(TEXT("zavrit dvere"), !Transit->Driving().bDoors, Transit->DriveStatus(GameSeconds));
            Check.Index = 0;
            Next(0.5f);
            break;
        }
        case 5: // automatický řidič: rozjet, před zastávkou brzdit a zastavit
        {
            Show(ETVAScreen::Play);
            const float V = Transit->Driving().Speed;
            const double Off = Transit->StopDistance();
            const bool bBrakeNow = Off < V * V / (2.0 * 200.0) + 150.0;
            const float Want = bBrakeNow ? (Off > 300.0 && V < 250.f ? 1.f : -1.f) : 1.f;
            // řídí se klávesami jako hráč (volání Drive by se sčítalo s ovládáním z klávesnice)
            SendKey(EKeys::W, Want > 0.f);
            SendKey(EKeys::S, Want < 0.f);
            {
                double Ahead = 0.0;
                int32 Set = 0, Need = 0;
                // stisk a puštění ve střídavých snímcích: každý stisk posune výhybku o jednu polohu
                static bool bHeld = false;
                const bool bWrong = Transit->SwitchAhead(Ahead, Set, Need) && Set != Need && Ahead < 10000.0;
                bHeld = bWrong && !bHeld;
                SendKey(EKeys::A, bHeld && Need < Set);
                SendKey(EKeys::D, bHeld && Need > Set);
            }
            if ((int32)(Check.Time / 10.f) != (int32)((Check.Time - DeltaSeconds) / 10.f))
            {
                Check.Report += FString::Printf(TEXT("      t=%.0f V=%.0f Off=%.0f m blok=%d dvere=%d dalsi=%d minul=%d obrazovka=%d jede=%d zpozdeni=%.0f\r\n"), Check.Time, V, Off / 100.0,
                                                Transit->Driving().bBlocked ? 1 : 0, Transit->Driving().bDoors ? 1 : 0, Transit->Driving().Next, Transit->Driving().Missed,
                                                (int32)Screen, IsRiding() ? 1 : 0, Transit->Delay(GameSeconds));
            }
            Check.Wait = 0.f;
            if (Check.Time > 4.f && Check.Index == 0) { Check.Index = 1; Shot(TEXT("ridic_2_jizda")); }
            if ((V < 1.f && Off < 600.0 && Check.Time > 3.f) || Check.Time > 150.f)
            {
                SendKey(EKeys::W, false);
                SendKey(EKeys::S, false);
                SendKey(EKeys::A, false);
                SendKey(EKeys::D, false);
                Note(TEXT("dojet a zastavit v zastavce"), FMath::Abs(Off) < 1200.0 && V < 10.f, FString::Printf(TEXT("od sloupku %.1f m za %.0f s, V=%.0f"), Off / 100.0, Check.Time, V));
                Next(0.5f);
            }
            break;
        }
        case 6:
        {
            const int32 Coins = GI->Save->Coins;
            Interact();
            Note(TEXT("dvere v zastavce, odmena"), Transit->Driving().Served == 1 && GI->Save->Coins > Coins,
                 FString::Printf(TEXT("+%d Kc, zpozdeni %.0f s"), GI->Save->Coins - Coins, Transit->Delay(GameSeconds)));
            Next(1.5f);
            break;
        }
        case 7: Shot(TEXT("ridic_3_dvere")); Next(0.5f); break;
        case 8: // šalina: přejet špatně nastavenou výhybku, vrátit se a přejet správně
        {
            if (Transit->Driving().bDoors) { Interact(); }
            if (!Transit->Driving().bTracks || !Transit->JumpToSwitch(2500.0))
            {
                Note(TEXT("vyhybka, kde se musi prehodit"), !Transit->Driving().bTracks, TEXT("na trase zadna neni, nebo to neni salina"));
                Check.Step = 14;
                break;
            }
            double Ahead = 0.0;
            int32 Set = 0, Need = 0;
            // když výhybka stojí dobře, zkouška ji přehodí špatně
            if (Transit->SwitchAhead(Ahead, Set, Need) && Set == Need) { SendKey(Need > 0 ? EKeys::A : EKeys::D, true); }
            Check.Index = 0;
            Next(1.f);
            break;
        }
        case 9: // jet bez přehození, až vůz sjede z trasy, a zastavit
            Show(ETVAScreen::Play);
            if (Check.Index == 0)
            {
                SendKey(EKeys::A, false);
                SendKey(EKeys::D, false);
                Check.Index = 1;
                double Ahead = 0.0;
                int32 Set = 0, Need = 0;
                const bool bOk = Transit->SwitchAhead(Ahead, Set, Need);
                Note(TEXT("vyhybka stoji jinam, nez jede linka"), bOk && Set != Need, FString::Printf(TEXT("za %.0f m, stoji %d, linka %d | %s"), Ahead / 100.0, Set, Need, *Transit->DriveStatus(GameSeconds)));
            }
            SendKey(EKeys::W, !Transit->Driving().bOffRoute);
            SendKey(EKeys::S, Transit->Driving().bOffRoute);
            Check.Wait = 0.f;
            if ((Transit->Driving().bOffRoute && Transit->Driving().Speed < 1.f) || Check.Time > 40.f)
            {
                SendKey(EKeys::W, false);
                SendKey(EKeys::S, false);
                Note(TEXT("spatna vyhybka = mimo trasu"), Transit->Driving().bOffRoute, Transit->DriveStatus(GameSeconds));
                Shot(TEXT("ridic_4_mimo"));
                Next(1.f);
            }
            break;
        case 10:
            // stisk a puštění v jediném snímku nechá klávesu viset, proto se pouští ještě jednou
            SendKey(EKeys::W, false);
            SendKey(EKeys::S, false);
            Tap(EKeys::R);
            Next(0.7f);
            break;
        case 11:
        {
            double Ahead = 0.0;
            int32 Set = 0, Need = 0;
            const bool bOk = !Transit->Driving().bOffRoute && Transit->SwitchAhead(Ahead, Set, Need);
            Note(TEXT("R = navrat pred vyhybku"), bOk && Ahead > 0.0, FString::Printf(TEXT("vyhybka za %.0f m"), Ahead / 100.0));
            if (bOk && Set != Need) { SendKey(Need < Set ? EKeys::A : EKeys::D, true); }
            Next(0.7f);
            break;
        }
        case 12:
        {
            double Ahead = 0.0;
            int32 Set = 0, Need = 0;
            const bool bOk = Transit->SwitchAhead(Ahead, Set, Need);
            SendKey(EKeys::A, false);
            SendKey(EKeys::D, false);
            Note(TEXT("A/D = prehozeni"), bOk && Set == Need, Transit->DriveStatus(GameSeconds));
            Shot(TEXT("ridic_5_vyhybka"));
            Next(1.f);
            break;
        }
        case 13: // přejet přehozenou výhybku
            Show(ETVAScreen::Play);
            SendKey(EKeys::W, true);
            Check.Wait = 0.f;
            if (Check.Time > 9.f)
            {
                SendKey(EKeys::W, false);
                Note(TEXT("po prehozeni zustava na trase"), !Transit->Driving().bOffRoute && Transit->Driving().Speed > 100.f,
                     FString::Printf(TEXT("V=%.0f blok=%d dvere=%d obrazovka=%d jede=%d mimo=%d | %s"), Transit->Driving().Speed, Transit->Driving().bBlocked ? 1 : 0,
                                     Transit->Driving().bDoors ? 1 : 0, (int32)Screen, IsRiding() ? 1 : 0, Transit->Driving().bOffRoute ? 1 : 0, *Transit->DriveStatus(GameSeconds)));
                Next(1.f);
            }
            break;
        case 14:
        {
            const int32 Trip = Transit->Driving().Trip;
            FVector Before, After;
            float Yaw;
            int32 Dwell, NextStop;
            Transit->State(Trip, GameSeconds, Before, Yaw, Dwell, NextStop);
            SendKey(EKeys::SpaceBar, true);
            Transit->Drive(0.f, 0.f, true, GameSeconds, 20.f); // zastavit, za jízdy se řízení nepředává
            SendKey(EKeys::SpaceBar, false);
            Transit->State(Trip, GameSeconds, Before, Yaw, Dwell, NextStop);
            KeyTakeOver();
            const bool bState = Transit->State(Trip, GameSeconds, After, Yaw, Dwell, NextStop);
            Note(TEXT("predat rizeni: vuz pokracuje z mista"), !Transit->IsDriven() && bState && FVector::Dist2D(Before, After) < 1500.0,
                 FString::Printf(TEXT("posun %.1f m"), FVector::Dist2D(Before, After) / 100.0));
            Next(1.f);
            break;
        }
        default: Save(TEXT("ridic.txt")); Quit(); Check.Step = 99; break;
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

    // ------------------------------------------------------------ texty: nejdelší otázka a replika každé kapitoly
    if (CheckMode == TEXT("texty"))
    {
        auto Shot = [](const FString& Name)
        {
            FScreenshotRequest::RequestScreenshot(FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Kontrola") / Name) + TEXT(".png"), true, false);
        };
        const TArray<FTVAChapter>& All = GI->Chapters;
        while (All.IsValidIndex(Check.Index) && !All[Check.Index].bReady) { ++Check.Index; }
        if (!All.IsValidIndex(Check.Index))
        {
            Save(TEXT("texty.txt"));
            Quit();
            Check.Step = 99;
            return;
        }
        const FTVAChapter& C = All[Check.Index];
        const FString Tag = FString::Printf(TEXT("%02d"), C.Order);
        switch (Check.Step)
        {
        case 0: StartChapter(Check.Index); Next(2.f); break;
        case 1:
        {
            const FTVAQuestion* Long = nullptr;
            auto Size = [](const FTVAQuestion& Q)
            {
                int32 N = Q.Text.Len() + Q.Explanation.Len();
                for (const FString& O : Q.Options) { N += O.Len(); }
                return N;
            };
            for (const FTVAQuestion& Q : C.Questions) { if (!Long || Size(Q) > Size(*Long)) { Long = &Q; } }
            for (const FString& CardId : Long->Cards) { GI->Save->SeenCards.AddUnique(CardId); }
            Ask(*Long, C.Name, [](bool) {});
            Choose(Quiz.Order.IndexOfByPredicate([&](int32 O) { return O != Quiz.Q.Correct; }));
            Check.Report += FString::Printf(TEXT("kapitola %d: otázek %d, zakázek %d, nejdelší otázka %s (%d znaků)\r\n"),
                                            C.Order, C.Questions.Num(), C.Missions.Num(), *Long->Id, Size(*Long));
            Next(0.5f);
            break;
        }
        case 2: Shot(TEXT("otazka_") + Tag); Next(0.5f); break;
        case 3:
        {
            FTVALine Long;
            auto Take = [&Long](const TArray<FTVALine>& Lines) { for (const FTVALine& L : Lines) { if (L.Text.Len() > Long.Text.Len()) { Long = L; } } };
            Take(C.Intro);
            Take(C.Outro);
            for (const FTVACard& K : C.Cards) { Take({{K.Who, FString::Printf(TEXT("<b>%s</b>\n%s\n\n<b>Příklad:</b> %s"), *K.Name, *K.Text, *K.Example), K.Id}}); }
            for (const FTVAMission& M : C.Missions) { Take(M.Talk); Take(M.DoneLines); }
            Dialog = FTVADialog();
            Dialog.Lines = {Long};
            Show(ETVAScreen::Dialog);
            Next(0.5f);
            break;
        }
        case 4: Shot(TEXT("replika_") + Tag); Next(0.5f); break;
        default:
            Show(ETVAScreen::Play);
            ++Check.Index;
            Check.Step = 0;
            break;
        }
        return;
    }

    // ------------------------------------------------------------ provoz: auta jedou, stojí na světlech, neprolínají se
    // ------------------------------------------------------------ chodníky: obrubníky a čáry z ulice a shora
    if (CheckMode == TEXT("chodniky"))
    {
        if (Check.Step == 0)
        {
            StartChapter(GI->Chapters.IndexOfByPredicate([](const FTVAChapter& C) { return C.bReady; }));
            for (int32 I = 0; I < 30 && Screen == ETVAScreen::Dialog; ++I) { NextLine(); }
            Next(4.f);
            return;
        }
        static const double KerbSpots[][2] = {{49.193682, 16.639786}, {49.194650, 16.642300}, {49.196300, 16.637400}, {49.192300, 16.643800}};
        const int32 Spot = (Check.Step - 1) / 4, Phase = (Check.Step - 1) % 4;
        if (Spot >= UE_ARRAY_COUNT(KerbSpots))
        {
            Save(TEXT("chodniky.txt"));
            Quit();
            Check.Wait = 1e6f;
            return;
        }
        if (Screen == ETVAScreen::Dialog) { NextLine(); Check.Wait = 0.2f; return; }
        static FVector2D Axis, Along;
        if (Phase == 0)
        {
            Axis = TVAData::FromLatLon(KerbSpots[Spot][0], KerbSpots[Spot][1]);
            Along = FVector2D(1, 0);
            FVector2D At, Dir;
            if (City->NearestRoad(Axis, 6000.0, At, Dir)) { Axis = At; Along = Dir.GetSafeNormal(); }
            FastTravel(Axis);
            Next(9.f);
            return;
        }
        const FVector Ground = RoadAt(Axis, false), Ahead(Along.X, Along.Y, 0), Side(-Along.Y, Along.X, 0);
        const FVector Eye = Phase == 1 ? Ground - Ahead * 500.f + Side * 330.f + FVector(0, 0, 200.f) : Ground - Ahead * 1500.f + Side * 300.f + FVector(0, 0, 1400.f);
        const FVector Look = Phase == 1 ? Ground + Ahead * 900.f : Ground + Ahead * 500.f;
        ViewCam->SetActorLocationAndRotation(Eye, (Look - Eye).Rotation());
        SetViewTarget(ViewCam);
        if (Phase == 3)
        {
            Check.Report += FString::Printf(TEXT("místo %d: %.0f %.0f\r\n"), Spot + 1, Axis.X, Axis.Y);
            Next(0.5f);
            return;
        }
        Next(1.5f);
        const FString Name = FString::Printf(TEXT("Kontrola/chodnik_%d%s.png"), Spot + 1, Phase == 1 ? TEXT("_ulice") : TEXT("_shora"));
        FScreenshotRequest::RequestScreenshot(FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / Name), true, false);
        return;
    }

    if (CheckMode == TEXT("provoz"))
    {
        auto Shot = [](const FString& Name)
        {
            FScreenshotRequest::RequestScreenshot(FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Kontrola") / Name) + TEXT(".png"), true, false);
        };
        auto Result = [this](const FString& What, bool bOk)
        {
            Check.Report += FString::Printf(TEXT("%s: %s\r\n"), *What, bOk ? TEXT("OK") : TEXT("CHYBA"));
        };
        static FVector Cam;
        switch (Check.Step)
        {
        case 0:
            StartChapter(GI->Chapters.IndexOfByPredicate([](const FTVAChapter& C) { return C.bReady; }));
            for (int32 I = 0; I < 30 && Screen == ETVAScreen::Dialog; ++I) { NextLine(); }
            Next(4.f);
            break;
        case 1:
            if (Screen == ETVAScreen::Dialog) { NextLine(); Check.Wait = 0.2f; break; }
            Result(FString::Printf(TEXT("auta se objevila: %d"), Traffic.Count()), Traffic.Count() >= 10);
            Next(20.f);
            break;
        default:
        {
            int32 Moving = 0, Waiting = 0, Overlaps = 0;
            Traffic.Stats(Moving, Waiting, Overlaps);
            Check.Report += FString::Printf(TEXT("aut %d, jede %d, stojí %d, prolíná se %d dvojic\r\n"), Traffic.Count(), Moving, Waiting, Overlaps);
            const FVector P = PlayerPos();
            if (Check.Step == 2) { Cam = P + FVector(-2500, 0, 3500); }
            if (Check.Step < 6)
            {
                ViewCam->SetActorLocationAndRotation(Cam, (P - Cam).Rotation());
                SetViewTarget(ViewCam);
                if (Check.Step >= 3) { Shot(FString::Printf(TEXT("provoz_%d"), Check.Step - 2)); }
            }
            if (Check.Step == 5)
            {
                int32 PostsUp = 0, LightsUp = 0;
                Signs.Count(PostsUp, LightsUp);
                Result(FString::Printf(TEXT("značky stojí: %d sloupků, %d semaforů v okolí"), PostsUp, LightsUp), PostsUp > 0);
                // ke křižovatce se semafory: přesun a pohled na návěstidlo
                FastTravel(FVector2D(-879306, 132665));
                Next(8.f);
                break;
            }
            if (Check.Step >= 6)
            {
                FVector At;
                float Yaw = 0.f;
                if (Check.Step == 6)
                {
                    const bool bFound = Signs.NearestLight(FVector2D(PlayerPos()), At, Yaw);
                    Result(TEXT("u křižovatky je semafor"), bFound);
                    const FVector Eye = At + FRotator(0, Yaw, 0).Vector() * 900.f + FVector(0, 0, 320.f);
                    ViewCam->SetActorLocationAndRotation(Eye, (At + FVector(0, 0, 260.f) - Eye).Rotation());
                    SetViewTarget(ViewCam);
                    Next(3.f);
                    break;
                }
                SetViewTarget(ViewCam);
                if (Check.Step == 7)
                {
                    Shot(TEXT("semafor_1"));
                    Next(25.f);
                    break;
                }
                if (Check.Step == 8)
                {
                    FVector2D Sign;
                    Signs.NearestPost(FVector2D(PlayerPos()), Sign, Yaw);
                    const FVector Foot = RoadAt(Sign, false);
                    const FVector Eye = Foot + FRotator(0, Yaw, 0).Vector() * 450.f + FVector(0, 0, 230.f);
                    ViewCam->SetActorLocationAndRotation(Eye, (Foot + FVector(0, 0, 220.f) - Eye).Rotation());
                    Next(3.f);
                    break;
                }
                if (Check.Step == 9)
                {
                    Shot(TEXT("znacka"));
                    Next(2.f);
                    break;
                }
                Result(TEXT("většina aut jede a neprolíná se"), Moving > Traffic.Count() / 3 && Overlaps <= 1);
                Save(TEXT("provoz.txt"));
                Quit();
                Check.Step = 99;
                break;
            }
            Next(8.f);
            break;
        }
        case 99: break;
        }
        return;
    }

    // ------------------------------------------------------------ kabina: auto technika zevnitř i zvenku
    // ------------------------------------------------------------ zapisnik: zápis během kapitoly, po dokončení a uložení
    if (CheckMode == TEXT("zapisnik"))
    {
        auto Shot = [](const FString& Name)
        {
            FScreenshotRequest::RequestScreenshot(FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Kontrola") / Name) + TEXT(".png"), true, false);
        };
        auto Result = [this](const FString& What, bool bOk)
        {
            Check.Report += FString::Printf(TEXT("%s: %s\r\n"), *What, bOk ? TEXT("OK") : TEXT("CHYBA"));
        };
        const int32 First = GI->Chapters.IndexOfByPredicate([](const FTVAChapter& C) { return C.bReady; });
        switch (Check.Step)
        {
        case 0:
            StartChapter(First);
            for (int32 I = 0; I < 30 && Screen == ETVAScreen::Dialog; ++I) { NextLine(); }
            Next(4.f);
            break;
        case 1:
        {
            if (Screen == ETVAScreen::Dialog) { NextLine(); Check.Wait = 0.2f; break; }
            const FTVAChapter& C = GI->Chapters[First];
            for (int32 I = 0; I < FMath::Min(3, C.Cards.Num()); ++I) { GI->Save->SeenCards.AddUnique(C.Cards[I].Id); }
            Show(ETVAScreen::Notebook);
            Next(2.f);
            break;
        }
        case 2:
            Shot(TEXT("zapisnik_behem"));
            Next(1.f);
            break;
        case 3:
            Back();
            for (const FTVAMission& M : GI->Chapters[First].Missions) { GI->Progress(GI->Chapters[First].Id).Done.Add(M.Id); }
            Show(ETVAScreen::Notebook);
            Next(2.f);
            break;
        case 4:
            Shot(TEXT("zapisnik_cely"));
            Next(1.f);
            break;
        case 5:
        {
            int32 Chapters = 0, Files = 0;
            for (const FTVAChapter& C : GI->Chapters)
            {
                if (!C.bReady) { continue; }
                ++Chapters;
                const FString Base = STVARoot::NoteDir() / C.Id;
                Files += FPaths::FileExists(Base + TEXT(".json")) && FPaths::FileExists(Base + TEXT(".pdf")) && FPaths::FileExists(Base + TEXT(".docx"));
            }
            Result(FString::Printf(TEXT("zápis v JSON, PDF a Wordu má %d z %d kapitol"), Files, Chapters), Files == Chapters);
            const FString Name = GI->Chapters[First].Id + TEXT(".pdf");
            const FString To = STVARoot::ExportDir() / Name;
            const bool bHad = FPaths::FileExists(To);
            Result(TEXT("PDF se uloží do ") + STVARoot::ExportDir(), Root.IsValid() && Root->SaveNote(Name) && FPaths::FileExists(To));
            if (!bHad) { IFileManager::Get().Delete(*To); }
            Save(TEXT("zapisnik.txt"));
            Quit();
            Check.Step = 99;
            break;
        }
        default: break;
        }
        return;
    }
    if (CheckMode == TEXT("kabina"))
    {
        auto Shot = [](const FString& Name)
        {
            FScreenshotRequest::RequestScreenshot(FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Kontrola") / Name) + TEXT(".png"), true, false);
        };
        auto Result = [this](const FString& What, bool bOk)
        {
            Check.Report += FString::Printf(TEXT("%s: %s\r\n"), *What, bOk ? TEXT("OK") : TEXT("CHYBA"));
        };
        switch (Check.Step)
        {
        case 0:
            StartChapter(GI->Chapters.IndexOfByPredicate([](const FTVAChapter& C) { return C.bReady; }));
            for (int32 I = 0; I < 30 && Screen == ETVAScreen::Dialog; ++I) { NextLine(); }
            Next(4.f);
            break;
        case 1:
            if (Screen == ETVAScreen::Dialog) { NextLine(); Check.Wait = 0.2f; break; }
            KeyCar();
            Next(3.f);
            break;
        case 2:
            Result(TEXT("auto je přistavené a má kabinu"), Car && Car->HasCab());
            if (!Car) { Save(TEXT("kabina.txt")); Quit(); Check.Step = 99; break; }
            Hero->SetActorLocation(Car->GetActorLocation() + FVector(0, 0, 100) - Car->GetActorRightVector() * 200.f);
            Next(1.f);
            break;
        case 3:
            KeyInteract();
            Result(TEXT("nastoupil"), IsDriving());
            Next(3.f);
            break;
        case 4:
            Shot(TEXT("kabina_venku"));
            Next(1.f);
            break;
        case 5:
            KeyView();
            Result(TEXT("pohled řidiče"), Car->InCab());
            Next(3.f);
            break;
        case 6:
            Shot(TEXT("kabina_ridic"));
            Next(1.f);
            break;
        case 7:
            SetControlRotation(FRotator(-25.f, Car->GetActorRotation().Yaw + 45.f, 0));
            Next(1.5f);
            break;
        case 8:
            Shot(TEXT("kabina_rozhled"));
            Next(1.f);
            break;
        case 9:
            KeyView();
            Result(TEXT("zpátky zvenku"), !Car->InCab());
            SetControlRotation(FRotator(-6.f, Car->GetActorRotation().Yaw + 80.f, 0));
            Next(2.f);
            break;
        case 10:
            Shot(TEXT("kabina_bok"));
            Next(1.f);
            break;
        case 11:
            GI->Save->Cams.Reset();
            KeyInteract();
            KeyInteract();
            Show(ETVAScreen::Settings);
            Next(1.f);
            break;
        case 12:
            GI->Save->Cams.FindOrAdd(TEXT("auto")).Dist = 1.6f;
            Next(1.5f);
            break;
        case 13:
            Result(TEXT("v Nastavení se kamera mění hned"), IsDriving() && Car->FindComponentByClass<USpringArmComponent>()->TargetArmLength > 1000.f);
            Shot(TEXT("kamera_nastaveni"));
            Next(1.f);
            break;
        case 14:
            GI->Save->Cams.Reset();
            Next(1.f);
            break;
        case 15:
            Result(TEXT("výchozí kamera se vrátí"), FMath::IsNearlyEqual(Car->FindComponentByClass<USpringArmComponent>()->TargetArmLength, 720.f, 1.f));
            Back();
            Next(0.5f);
            break;
        default:
            Save(TEXT("kabina.txt"));
            Quit();
            Check.Step = 99;
            break;
        case 99: break;
        }
        return;
    }

    // ------------------------------------------------------------ film: úvod při načítání, úvod kapitoly, titulky
    if (CheckMode == TEXT("film"))
    {
        auto Shot = [](const TCHAR* Name)
        {
            FScreenshotRequest::RequestScreenshot(FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Kontrola") / Name) + TEXT(".png"), true, false);
        };
        auto Result = [this](const FString& What, bool bOk)
        {
            Check.Report += FString::Printf(TEXT("%s: %s\r\n"), *What, bOk ? TEXT("OK") : TEXT("CHYBA"));
        };
        const int32 With = GI->Chapters.IndexOfByPredicate([](const FTVAChapter& C) { return C.Id == TEXT("05-bosonohy"); });
        switch (Check.Step)
        {
        case 0:
            GI->Save->bFilmSeen = false;
            GI->Progress(TEXT("05-bosonohy")).bIntroSeen = false;
            StartChapter(With);
            Result(TEXT("při načítání běží úvodní scéna"), Screen == ETVAScreen::Loading && bIntroFilm);
            Next(3.f);
            break;
        case 1: Shot(TEXT("film_1_uvod")); Next(1.f); break;
        case 2:
            if (!bLoadReady && Check.Index < 80) { ++Check.Index; Check.Wait = 1.f; break; }
            Result(TEXT("po načtení scéna dohrává"), Screen == ETVAScreen::Loading && bLoadReady && bIntroFilm);
            Next(1.f);
            break;
        case 3: Shot(TEXT("film_2_hrat")); Next(1.f); break;
        case 4:
            FinishLoading();
            Result(TEXT("po scéně jde film kapitoly"), Screen == ETVAScreen::Video);
            Next(3.f);
            break;
        case 5: Shot(TEXT("film_3_kapitola")); Next(1.f); break;
        case 6:
            Check.Report += FString::Printf(TEXT("titulků %d, čas filmu %.1f s, titulek \"%s\"\r\n"), Subtitles.Num(), Media->GetTime().GetTotalSeconds(), *Subtitle());
            Result(TEXT("film má titulek se jménem"), Subtitle().Contains(TEXT(": ")));
            SkipVideo();
            Result(TEXT("po filmu se rozhovor neopakuje a hraje se"), Screen == ETVAScreen::Play && GI->Progress(TEXT("05-bosonohy")).bIntroSeen);
            Next(1.f);
            break;
        case 7:
            StartChapter(With);
            Result(TEXT("i podruhé běží úvodní scéna"), Screen == ETVAScreen::Loading && bLoadFilm && bIntroFilm);
            Next(2.f);
            break;
        case 8: Shot(TEXT("film_4_smycka")); Next(1.f); break;
        case 9:
            if (Screen == ETVAScreen::Loading && Check.Index < 200) { ++Check.Index; Check.Wait = 1.f; break; }
            Result(TEXT("smyčka po načtení sama skončí, film už neběží"), Screen == ETVAScreen::Play);
            Next(0.5f);
            break;
        default:
            Save(TEXT("film.txt"));
            Quit();
            Check.Step = 99;
            break;
        }
        return;
    }

    // ------------------------------------------------------------ vyklad: karty před otázkou, rozbor po chybě, nahrávky
    if (CheckMode == TEXT("vyklad"))
    {
        auto Shot = [](const TCHAR* Name)
        {
            FScreenshotRequest::RequestScreenshot(FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Kontrola") / Name) + TEXT(".png"), true, false);
        };
        auto Result = [this](const FString& What, bool bOk)
        {
            Check.Report += FString::Printf(TEXT("%s: %s\r\n"), *What, bOk ? TEXT("OK") : TEXT("CHYBA"));
        };
        const int32 First = GI->Chapters.IndexOfByPredicate([](const FTVAChapter& C) { return C.bReady; });
        const auto SkipTalk = [this]() { for (int32 I = 0; I < 30 && Screen == ETVAScreen::Dialog; ++I) { NextLine(); } };
        switch (Check.Step)
        {
        case 0:
        {
            int32 Questions = 0, Cards = 0, BadCards = 0, BadTexts = 0, NoVoice = 0;
            for (const FTVAChapter& C : GI->Chapters)
            {
                if (!C.bReady) { continue; }
                for (const FTVAQuestion& Q : C.Questions)
                {
                    ++Questions;
                    for (const FString& CardId : Q.Cards) { BadCards += C.FindCard(CardId) ? 0 : 1; }
                    BadCards += Q.Cards.Num() ? 0 : 1;
                    BadTexts += Q.Mistakes.Num() == Q.Options.Num() && !Q.Explanation.IsEmpty() ? 0 : 1;
                }
                for (const FTVACard& K : C.Cards)
                {
                    ++Cards;
                    NoVoice += FPaths::FileExists(TVAData::Dir() / TEXT("voice") / K.Id + TEXT(".wav")) ? 0 : 1;
                }
            }
            Result(FString::Printf(TEXT("%d otázek má výklad (%d chyb) a rozbor (%d chyb)"), Questions, BadCards, BadTexts), !BadCards && !BadTexts);
            Result(FString::Printf(TEXT("%d karet má nahrávku (%d chybí)"), Cards, NoVoice), !NoVoice);
            StartChapter(First);
            Next(2.f);
            break;
        }
        case 1:
        {
            SkipTalk();
            GI->Save->SeenCards.Empty();
            const FTVAQuestion* Pick = nullptr;
            for (const FTVAQuestion& Q : GI->Chapters[First].Questions) { if (Q.Steps.Num() && Q.Cards.Num() > 1) { Pick = &Q; break; } }
            if (!Pick) { Pick = &GI->Chapters[First].Questions[0]; }
            Ask(*Pick, TEXT("Zkouška výkladu"), [](bool) {});
            Result(TEXT("před otázkou běží výklad"), Screen == ETVAScreen::Dialog && Dialog.Lines.Num() == Pick->Cards.Num());
            Next(1.f);
            break;
        }
        case 2: Shot(TEXT("vyklad_1_karta")); Next(1.f); break;
        case 3:
            SkipTalk();
            Result(TEXT("po výkladu přijde otázka"), Screen == ETVAScreen::Quiz && !Quiz.Answered());
            Result(TEXT("karty jsou zapsané jako slyšené"), GI->Save->SeenCards.Num() == Quiz.Q.Cards.Num());
            Choose(Quiz.Order.IndexOfByPredicate([&](int32 O) { return O != Quiz.Q.Correct; }));
            Next(1.f);
            break;
        case 4: Shot(TEXT("vyklad_2_chyba")); Next(1.f); break;
        case 5: Quiz.bCards = true; Root->Refresh(); Next(1.f); break;
        case 6: Shot(TEXT("vyklad_3_znovu")); Next(1.f); break;
        case 7:
        {
            const FTVAQuestion Again = Quiz.Q;
            QuizContinue();
            Ask(Again, TEXT("Zkouška výkladu"), [](bool) {});
            Result(TEXT("podruhé už se výklad neopakuje"), Screen == ETVAScreen::Quiz);
            Show(ETVAScreen::Notebook);
            Next(1.f);
            break;
        }
        case 8: Shot(TEXT("vyklad_4_zapisnik")); Next(1.f); break;
        default:
            Save(TEXT("vyklad.txt"));
            Quit();
            Check.Step = 99;
            break;
        }
        return;
    }

    // ------------------------------------------------------------ nad: co je vidět v horní části obrazu (hledání černých ploch)
    if (CheckMode == TEXT("nad"))
    {
        int32 Order = 25;
        FParse::Value(FCommandLine::Get(), TEXT("TVAChapter="), Order);
        const int32 Ch = GI->Chapters.IndexOfByPredicate([Order](const FTVAChapter& C) { return C.Order == Order; });
        switch (Check.Step)
        {
        case 0: StartChapter(Ch); Next(1.f); break;
        case 1: Dialog = FTVADialog(); Show(ETVAScreen::Play); Next(5.f); break;
        case 2:
        {
            int32 Vx = 0, Vy = 0;
            GetViewportSize(Vx, Vy);
            Check.Report += FString::Printf(TEXT("hrac %s\r\n"), *PlayerPos().ToCompactString());
            for (float Fy : {0.03f, 0.08f, 0.13f, 0.21f})
            {
                for (float Fx : {0.1f, 0.5f, 0.9f})
                {
                    FVector From, Dir;
                    DeprojectScreenPositionToWorld(Vx * Fx, Vy * Fy, From, Dir);
                    Check.Report += FString::Printf(TEXT("-- bod %.2f %.2f z %s smer %s\r\n"), Fx, Fy, *From.ToCompactString(), *Dir.ToCompactString());
                    FHitResult Hit;
                    FCollisionQueryParams Q(SCENE_QUERY_STAT(TVASky), true);
                    Q.bReturnFaceIndex = true;
                    if (GetWorld()->LineTraceSingleByChannel(Hit, From, From + Dir * 300000.f, ECC_Visibility, Q) && Hit.GetComponent())
                    {
                        Check.Report += FString::Printf(TEXT("   zasah %s / %s ve vzdalenosti %.0f m, misto %s\r\n"), *GetNameSafe(Hit.GetActor()),
                                                        *Hit.GetComponent()->GetName(), Hit.Distance / 100.f, *Hit.Location.ToCompactString());
                    }
                    for (TObjectIterator<UPrimitiveComponent> It; It; ++It)
                    {
                        UPrimitiveComponent* P = *It;
                        if (P->GetWorld() != GetWorld() || !P->IsVisible()) { continue; }
                        const FBoxSphereBounds B = P->Bounds;
                        if (FMath::LineBoxIntersection(B.GetBox(), From, From + Dir * 300000.f, Dir * 300000.f) && B.BoxExtent.Z < 50000.f)
                        {
                            const FVector E = B.BoxExtent / 100.f;
                            Check.Report += FString::Printf(TEXT("   obal %s.%s  rozmer %.0f x %.0f x %.0f m  stred %s  %s\r\n"), *GetNameSafe(P->GetOwner()), *P->GetName(),
                                                            E.X * 2, E.Y * 2, E.Z * 2, *B.Origin.ToCompactString(), *GetNameSafe(P->GetMaterial(0)));
                        }
                    }
                }
            }
            Save(TEXT("nad.txt"));
            FScreenshotRequest::RequestScreenshot(FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Kontrola/nad.png")), true, false);
            Next(1.f);
            break;
        }
        default: Quit(); Check.Step = 99; break;
        }
        return;
    }

    // ------------------------------------------------------------ mise: stojí se na každém bodě volně a mimo vozovku?
    if (CheckMode == TEXT("mise"))
    {
        TArray<TPair<int32, int32>> All;
        for (int32 C = 0; C < GI->Chapters.Num(); ++C)
        {
            for (int32 M = 0; M < GI->Chapters[C].Missions.Num(); ++M)
            {
                All.Emplace(C, M);
            }
        }
        if (Check.Index >= All.Num())
        {
            Check.Report += FString::Printf(TEXT("misi celkem %d, s problemem %d\r\n"), All.Num(), Check.Step);
            Save(TEXT("mise.txt"));
            Quit();
            Check.Index = 0;
            Check.Wait = 1e6f;
            return;
        }
        const FTVAChapter& Ch = GI->Chapters[All[Check.Index].Key];
        const FTVAMission& M = Ch.Missions[All[Check.Index].Value];
        ++Check.Index;
        const FVector2D At = TVAData::FromLatLon(M.Lat, M.Lon);
        City->LoadImmediate(FVector(At.X, At.Y, 0), 8000.f);
        const FVector G = StandAt(At);
        FCollisionQueryParams Q(SCENE_QUERY_STAT(TVACheckSpot), true);
        const bool bFree = !GetWorld()->OverlapBlockingTestByChannel(G + FVector(0, 0, 130), FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(70.f), Q);
        const double Off = Roads.Loaded() ? Roads.Clearance(At) : 999.0;
        float Ground = 0.f;
        City->HeightAt(At, Ground);
        if (!M.bExact || !bFree || Off < 50.0 || G.Z - Ground > 100.f)
        {
            ++Check.Step;
            Check.Report += FString::Printf(TEXT("%s / %s (%s): presny=%d volno=%d od_vozovky=%.1f m nad_terenem=%.1f m\r\n"), *Ch.Id, *M.Id, *M.Street, M.bExact ? 1 : 0,
                                            bFree ? 1 : 0, Off / 100.0, (G.Z - Ground) / 100.f);
        }
        Check.Wait = 0.f;
        return;
    }

    // ------------------------------------------------------------ klepání šaliny: skoky článků po trase
    if (CheckMode == TEXT("klepani"))
    {
        if (Check.Step == 0)
        {
            StartChapter(0);
            Show(ETVAScreen::Play);
            Next(8.f);
            return;
        }
        for (const TCHAR* Line : {TEXT("8"), TEXT("9"), TEXT("2")})
        {
            Check.Report += Transit->Smoothness(Line);
        }
        Save(TEXT("klepani.txt"));
        Quit();
        Check.Wait = 1e6f;
        return;
    }

    // ------------------------------------------------------------ most: projet dodávkou pod železnicí na Táborské
    if (CheckMode == TEXT("most"))
    {
        const FVector2D A(201030, 119210), Under(207000, 117150);
        const FVector2D Along = (Under - A).GetSafeNormal();
        const FVector2D Start = A + FVector2D(-Along.Y, Along.X) * 175.0;
        switch (Check.Step)
        {
        case 0: StartChapter(0); Next(1.f); break;
        case 1: Dialog = FTVADialog(); StopVoice(); Show(ETVAScreen::Play); FastTravel(Start); Next(5.f); break;
        case 2: Show(ETVAScreen::Play); SummonCar(); Next(2.f); break;
        case 3:
        {
            FVector G;
            if (Car && GroundAt(Start, G))
            {
                const float Yaw = FMath::RadiansToDegrees(FMath::Atan2(Along.Y, Along.X));
                Car->Stop();
                Car->Place(G, Yaw);
                Hero->SetActorLocation(G + FVector(-Along.Y, Along.X, 0) * -220.0 + FVector(0, 0, 100), false, nullptr, ETeleportType::TeleportPhysics);
            }
            Next(1.f);
            break;
        }
        case 4: Show(ETVAScreen::Play); Interact(); Next(3.f); break;
        case 5: FScreenshotRequest::RequestScreenshot(FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Kontrola/most_1.png")), true, false); Next(1.f); break;
        case 6: Check.Index = 0; SendKey(EKeys::W, true); Next(0.1f); break;
        case 7:
        default:
            if (Check.Step == 7)
            {
                const double Done = Car ? FVector2D::DotProduct(FVector2D(Car->GetActorLocation()) - Start, Along) : 0.0;
                if (Check.Index == 0 && Done > 4200.0)
                {
                    Check.Index = 1;
                    Check.Report += FString::Printf(TEXT("pred mostem: z %.1f m, %.0f km/h\r\n"), Car->GetActorLocation().Z / 100.f, Car->SpeedKmh());
                    FScreenshotRequest::RequestScreenshot(FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Kontrola/most_2.png")), true, false);
                }
                if (Done > 8500.0 || Check.Time > 25.f)
                {
                    SendKey(EKeys::W, false);
                    Check.Report += FString::Printf(TEXT("ve voze %d, ridi %d\r\n"), IsRiding() ? 1 : 0, IsDriving() ? 1 : 0);
                    Check.Report += FString::Printf(TEXT("%s  projeto %.0f m z %.0f m, z %.1f m\r\n"), Done > 8500.0 ? TEXT("OK   ") : TEXT("CHYBA"), Done / 100.0,
                                                    FVector2D::Distance(Under, Start) / 100.0, Car ? Car->GetActorLocation().Z / 100.f : 0.f);
                    Save(TEXT("most.txt"));
                    Next(1.f);
                }
                Check.Wait = 0.f;
                break;
            }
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
        case 10: Dialog.Lines.Reset(); StopVoice(); Show(ETVAScreen::Play); Next(2.f); break;
        case 11: Check.Audio.Take(); Next(3.f); break;
        case 12: Note(TEXT("ruch mesta, stojim")); SummonCar(); Next(2.f); break;
        case 13:
            Show(ETVAScreen::Play);
            if (Car) { Hero->SetActorLocation(Car->GetActorLocation() - Car->GetActorRightVector() * 220.f + FVector(0, 0, 100), false, nullptr, ETeleportType::TeleportPhysics); }
            Interact();
            Next(3.f);
            break;
        case 14: Note(IsDriving() ? TEXT("dodavka: start a volnobeh") : TEXT("CHYBA: nenastoupil")); SendKey(EKeys::W, true); Next(5.f); break;
        case 15: Note(TEXT("dodavka: jizda")); SendKey(EKeys::W, false); Next(3.f); break;
        case 16:
        {
            if (Car) { Car->Stop(); }
            Interact();
            int32 Stop = -1;
            double Best = 1e18;
            for (int32 I = 0; I < Transit->GetStops().Num(); ++I)
            {
                const double D = FVector2D::Distance(Transit->GetStops()[I].Pos, FVector2D(PlayerPos()));
                const float Wait = Transit->SecondsToDeparture(I, GameSeconds);
                if (D < Best && Wait > 20.f && Wait < 170.f) { Best = D; Stop = I; }
            }
            if (Stop >= 0) { FastTravel(Transit->GetStops()[Stop].Pos + FVector2D(350, 350)); }
            Show(ETVAScreen::Play);
            Check.Index = 0;
            Next(3.f);
            break;
        }
        case 17:
        {
            Show(ETVAScreen::Play);
            const int32 Trip = Transit->Boardable(Hero->GetActorLocation());
            if (Trip < 0 && Check.Index++ < 200) { Check.Wait = 1.f; break; }
            Check.Audio.Take();
            if (Trip >= 0) { BoardTrip(Trip); }
            Next(6.f);
            break;
        }
        case 18: Note(IsRiding() ? TEXT("ve voze: gong, linka, smer") : TEXT("CHYBA: nenastoupil do MHD")); Next(25.f); break;
        case 19: Note(TEXT("jizda MHD a hlaseni zastavek")); Next(0.5f); break;
        case 20:
            Check.Report += FString::Printf(TEXT("zvuku v katalogu: %d\r\n"), Sounds ? Sounds->Known() : 0);
            Device->UnregisterSubmixBufferListener(&Check.Audio);
            Save(TEXT("zvuk.txt"));
            Next(1.f);
            break;
        case 21: Quit(); Check.Step = 99; break;
        default: break;
        }
        return;
    }
}
