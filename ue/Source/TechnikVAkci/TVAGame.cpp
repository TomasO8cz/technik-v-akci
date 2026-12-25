#include "TVAGame.h"
#include "TVACity.h"
#include "TVAPawns.h"
#include "TVACrowd.h"
#include "TVASound.h"
#include "TVATransit.h"
#include "TVAUI.h"
#include "TechnikVAkci.h"
#include "EngineUtils.h"
#include "Engine/World.h"
#include "Engine/GameViewportClient.h"
#include "Kismet/GameplayStatics.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InputComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "GameFramework/GameUserSettings.h"
#include "Engine/StreamableManager.h"
#include "TVAPerf.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Sound/SoundWaveProcedural.h"
#include "MediaPlayer.h"
#include "MediaTexture.h"
#include "MediaSoundComponent.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"
#include "HAL/FileManager.h"
#include "Materials/Material.h"

namespace
{
    /** Jakou práci předvést podle názvu kroku zakázky. */
    const TCHAR* WorkAnim(const FString& Step)
    {
        const FString S = Step.ToLower();
        auto Has = [&S](const TCHAR* Part) { return S.Contains(Part); };
        if (Has(TEXT("měř")) || Has(TEXT("změř"))) { return FMath::RandBool() ? TEXT("Measure") : TEXT("MeterHold"); }
        if (Has(TEXT("jistič")) || Has(TEXT("vypn")) || Has(TEXT("zapn")) || Has(TEXT("odpoj"))) { return TEXT("Breaker"); }
        if (Has(TEXT("konektor")) || Has(TEXT("krimp")) || Has(TEXT("lisov"))) { return TEXT("Crimp"); }
        if (Has(TEXT("kabel")) || Has(TEXT("zapoj")) || Has(TEXT("vodič")) || Has(TEXT("svork"))) { return TEXT("Wire"); }
        if (Has(TEXT("vrt"))) { return TEXT("Drill"); }
        if (Has(TEXT("mont")) || Has(TEXT("instal")) || Has(TEXT("šroub")) || Has(TEXT("vymě"))) { return TEXT("Screw"); }
        if (Has(TEXT("nastav")) || Has(TEXT("konfig")) || Has(TEXT("program")) || Has(TEXT("adres"))) { return FMath::RandBool() ? TEXT("Typing") : TEXT("Tablet"); }
        return TEXT("RepairLoop");
    }

    bool IsTestRun()
    {
        FString Mode;
        return FParse::Param(FCommandLine::Get(), TEXT("TVAAutotest")) || FParse::Value(FCommandLine::Get(), TEXT("TVACheck="), Mode);
    }

    // -TVAId=X dovolí pustit několik automatických zkoušek vedle sebe
    FString TestSuffix()
    {
        FString Id;
        return FParse::Value(FCommandLine::Get(), TEXT("TVAId="), Id) ? TEXT("_") + Id : FString();
    }

    FString SaveSlot()
    {
        return IsTestRun() ? TEXT("TVA_autotest") + TestSuffix() : FString(TEXT("TVA"));
    }
}

// ---------------------------------------------------------------- instance

void UTVAGameInstance::Init()
{
    Super::Init();
    TVAData::LoadCity(City);
    TVAData::LoadChapters(Chapters, City);
    TVAData::LoadSkins(Skins);
    if (!IsTestRun())
    {
        Save = Cast<UTVASave>(UGameplayStatics::LoadGameFromSlot(SaveSlot(), 0));
    }
    if (!Save)
    {
        Save = Cast<UTVASave>(UGameplayStatics::CreateSaveGameObject(UTVASave::StaticClass()));
    }
    if (!FindSkin(Save->Skin) && Skins.Num())
    {
        Save->Skin = Skins[0].Id;
    }
}

UTVAGameInstance* UTVAGameInstance::Get(const UObject* Context)
{
    return Cast<UTVAGameInstance>(UGameplayStatics::GetGameInstance(Context));
}

void UTVAGameInstance::Write()
{
    if (Save)
    {
        UGameplayStatics::SaveGameToSlot(Save, SaveSlot(), 0);
    }
}

void UTVAGameInstance::ResetProgress()
{
    Save->Coins = 0;
    Save->Owned.Empty();
    Save->Chapters.Empty();
    Save->Log.Empty();
    Save->SeenCards.Empty();
    Save->bFilmSeen = false;
    Save->PlayerName.Empty();
    Save->Skin = Skins.Num() ? Skins[0].Id : FString();
    Write();
}

const FTVASkin* UTVAGameInstance::FindSkin(const FString& Id) const
{
    return Skins.FindByPredicate([&](const FTVASkin& S) { return S.Id == Id; });
}

const FTVASkin* UTVAGameInstance::CurrentSkin() const
{
    const FTVASkin* S = FindSkin(Save->Skin);
    return S ? S : (Skins.Num() ? &Skins[0] : nullptr);
}

bool UTVAGameInstance::Owns(const FTVASkin& S) const
{
    return S.Price <= 0 || Save->Owned.Contains(S.Id);
}

bool UTVAGameInstance::Buy(const FTVASkin& S)
{
    if (Owns(S) || Save->Coins < S.Price)
    {
        return false;
    }
    Save->Coins -= S.Price;
    Save->Owned.Add(S.Id);
    Write();
    return true;
}

FTVAProgress& UTVAGameInstance::Progress(const FString& ChapterId)
{
    return Save->Chapters.FindOrAdd(ChapterId);
}

int32 UTVAGameInstance::DoneCount(const FTVAChapter& C) const
{
    const FTVAProgress* P = Save->Chapters.Find(C.Id);
    if (!P)
    {
        return 0;
    }
    int32 N = 0;
    for (const FTVAMission& M : C.Missions)
    {
        N += P->Done.Contains(M.Id) ? 1 : 0;
    }
    return N;
}

// ---------------------------------------------------------------- game mode

ATVAGameMode::ATVAGameMode()
{
    PlayerControllerClass = ATVAPlayerController::StaticClass();
    DefaultPawnClass = nullptr;
}

void ATVAGameMode::StartPlay()
{
    Super::StartPlay();
}

// ---------------------------------------------------------------- controller

ATVAPlayerController::ATVAPlayerController()
{
    PrimaryActorTick.bCanEverTick = true;
    bAutoManageActiveCameraTarget = false;
}

void ATVAPlayerController::BeginPlay()
{
    Super::BeginPlay();
    GI = UTVAGameInstance::Get(this);
    if (!GI)
    {
        return;
    }
    bAutotest = FParse::Param(FCommandLine::Get(), TEXT("TVAAutotest"));
    GAreScreenMessagesEnabled = false; // hlášení enginu nepatří na obrazovku hry
    FParse::Value(FCommandLine::Get(), TEXT("TVAChapter="), AutoChapter);
    FParse::Value(FCommandLine::Get(), TEXT("TVACheck="), CheckMode);

    for (TActorIterator<ATVACity> It(GetWorld()); It; ++It)
    {
        City = *It;
        break;
    }
    if (!City)
    {
        City = GetWorld()->SpawnActor<ATVACity>(FVector::ZeroVector, FRotator::ZeroRotator);
    }
    Transit = GetWorld()->SpawnActor<ATVATransit>(FVector::ZeroVector, FRotator::ZeroRotator);
    Transit->Load(City);

    ViewCam = GetWorld()->SpawnActor<ACameraActor>(FVector::ZeroVector, FRotator::ZeroRotator);
    ViewCam->GetCameraComponent()->SetConstraintAspectRatio(false);
    ViewCam->GetCameraComponent()->SetFieldOfView(70.f);
    SetViewTarget(ViewCam);

    Media = NewObject<UMediaPlayer>(this);
    Media->SetLooping(false);
    MediaTexture = NewObject<UMediaTexture>(this);
    MediaTexture->AutoClear = true;
    MediaTexture->SetMediaPlayer(Media);
    MediaTexture->UpdateResource();
    if (UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Generated/M_Video.M_Video")))
    {
        VideoMaterial = UMaterialInstanceDynamic::Create(M, this);
        VideoMaterial->SetTextureParameterValue(TEXT("Video"), MediaTexture);
    }
    MediaSound = NewObject<UMediaSoundComponent>(this);
    MediaSound->bIsUISound = true;
    MediaSound->SetMediaPlayer(Media);
    MediaSound->RegisterComponent();

    const FDateTime Now = FDateTime::Now();
    GameSeconds = Now.GetHour() * 3600.f + Now.GetMinute() * 60.f + Now.GetSecond();
    if (Now.GetHour() < 6 || Now.GetHour() >= 22)
    {
        GameSeconds = 8 * 3600.f; // v noci jezdí málo spojů
    }

    Roads.Load(TVAData::Dir() / TEXT("map/roads.bin"));
    Streets.Load(TVAData::Dir() / TEXT("map/sit.bin"));
    Transit->SnapTrams(Roads);
    const FTVADistrict* Slatina = GI->City.FindDistrict(TEXT("Slatina"));
    MapCenter = Slatina ? Slatina->Center : FVector2D(454500, 314000);

    if (GEngine && GEngine->GameViewport)
    {
        Root = SNew(STVARoot).Owner(this);
        GEngine->GameViewport->AddViewportWidgetContent(Root.ToSharedRef());
    }
    if (!bAutotest)
    {
        ApplySettings();
    }
    MenuCamera(0.f);
    City->LoadImmediate(ViewCam->GetActorLocation() * FVector(1, 1, 0) + FVector(30000, 0, 0), 60000.f);
    Show(ETVAScreen::Menu);
}

void ATVAPlayerController::EndPlay(const EEndPlayReason::Type Reason)
{
    if (Root.IsValid() && GEngine && GEngine->GameViewport)
    {
        GEngine->GameViewport->RemoveViewportWidgetContent(Root.ToSharedRef());
        Root.Reset();
    }
    if (GI && GI->Save)
    {
        GI->Write();
    }
    Super::EndPlay(Reason);
}

void ATVAPlayerController::SetupInputComponent()
{
    Super::SetupInputComponent();
    auto Bind = [this](const FKey& K, void (ATVAPlayerController::*F)())
    {
        InputComponent->BindKey(K, IE_Pressed, this, F);
    };
    Bind(EKeys::E, &ATVAPlayerController::KeyInteract);
    Bind(EKeys::Gamepad_FaceButton_Left, &ATVAPlayerController::KeyInteract);
    Bind(EKeys::SpaceBar, &ATVAPlayerController::KeyConfirm);
    Bind(EKeys::Enter, &ATVAPlayerController::KeyConfirm);
    Bind(EKeys::Gamepad_FaceButton_Bottom, &ATVAPlayerController::KeyConfirm);
    Bind(EKeys::Escape, &ATVAPlayerController::KeyEscape);
    Bind(EKeys::P, &ATVAPlayerController::KeyEscape);
    Bind(EKeys::Gamepad_Special_Right, &ATVAPlayerController::KeyEscape);
    Bind(EKeys::M, &ATVAPlayerController::KeyMap);
    Bind(EKeys::Gamepad_Special_Left, &ATVAPlayerController::KeyMap);
    Bind(EKeys::N, &ATVAPlayerController::KeyNotebook);
    Bind(EKeys::H, &ATVAPlayerController::KeyHelp);
    Bind(EKeys::F1, &ATVAPlayerController::KeyHelp);
    Bind(EKeys::V, &ATVAPlayerController::KeyCar);
    Bind(EKeys::C, &ATVAPlayerController::KeyView);
    Bind(EKeys::F, &ATVAPlayerController::KeyTakeOver);
    Bind(EKeys::R, &ATVAPlayerController::KeyReturn);
    Bind(EKeys::G, &ATVAPlayerController::KeyEmote);
    Bind(EKeys::Gamepad_FaceButton_Top, &ATVAPlayerController::KeyTakeOver);
    Bind(EKeys::One, &ATVAPlayerController::Key1);
    Bind(EKeys::Two, &ATVAPlayerController::Key2);
    Bind(EKeys::Three, &ATVAPlayerController::Key3);
    Bind(EKeys::Four, &ATVAPlayerController::Key4);
    InputComponent->BindAxisKey(EKeys::MouseX, this, &ATVAPlayerController::TurnMouse);
    InputComponent->BindAxisKey(EKeys::MouseY, this, &ATVAPlayerController::LookMouse);
    InputComponent->BindAxisKey(EKeys::MouseWheelAxis, this, &ATVAPlayerController::Zoom);
}

void ATVAPlayerController::TurnMouse(float V)
{
    if (Screen == ETVAScreen::Play && V != 0.f)
    {
        LastLook = GetWorld()->GetTimeSeconds();
        AddYawInput(V * GI->Save->Sensitivity * CameraSet().Sens);
    }
}

void ATVAPlayerController::LookMouse(float V)
{
    if (Screen == ETVAScreen::Play && V != 0.f)
    {
        AddPitchInput(-V * GI->Save->Sensitivity * CameraSet().Sens);
    }
}

void ATVAPlayerController::Zoom(float V)
{
    if (Screen == ETVAScreen::Map && V != 0.f)
    {
        MapZoom = FMath::Clamp(MapZoom * (V > 0 ? 1.25f : 0.8f), 1.f, 24.f);
    }
}

void ATVAPlayerController::Show(ETVAScreen S)
{
    const bool bOverlay = S == ETVAScreen::Settings || S == ETVAScreen::Map || S == ETVAScreen::Notebook ||
                          S == ETVAScreen::Help || S == ETVAScreen::Sources || S == ETVAScreen::Results ||
                          S == ETVAScreen::Shop;
    if (bOverlay && (Screen == ETVAScreen::Play || Screen == ETVAScreen::Menu || Screen == ETVAScreen::Pause))
    {
        ScreenBeforeOverlay = Screen;
    }
    Screen = S;
    if (S == ETVAScreen::Map)
    {
        MapCenter = FVector2D(PlayerPos());
        MapZoom = 6.f;
    }
    if (S == ETVAScreen::Play || (S == ETVAScreen::Loading && !bLoadFilm))
    {
        SetInputMode(FInputModeGameOnly());
        bShowMouseCursor = false;
    }
    else
    {
        FInputModeGameAndUI Mode;
        Mode.SetHideCursorDuringCapture(false);
        SetInputMode(Mode);
        bShowMouseCursor = true;
    }
    if (Car && Screen != ETVAScreen::Play)
    {
        Car->Drive(0, 0, true);
    }
    if (Root.IsValid())
    {
        Root->Refresh();
    }
}

void ATVAPlayerController::Back()
{
    Show(ScreenBeforeOverlay);
}

void ATVAPlayerController::Toast(const FString& Text, float Seconds)
{
    ToastText = Text;
    ToastLeft = Seconds;
}

const FTVAChapter* ATVAPlayerController::Chapter() const
{
    return GI && GI->Chapters.IsValidIndex(ChapterIndex) ? &GI->Chapters[ChapterIndex] : nullptr;
}

int32 ATVAPlayerController::NextMission() const
{
    const FTVAChapter* C = Chapter();
    if (!C || !C->bReady)
    {
        return -1;
    }
    const FTVAProgress* P = GI->Save->Chapters.Find(C->Id);
    for (int32 I = 0; I < C->Missions.Num(); ++I)
    {
        if (!P || !P->Done.Contains(C->Missions[I].Id))
        {
            return I;
        }
    }
    return -1;
}

bool ATVAPlayerController::MissionSpot(FVector& Out) const
{
    const int32 M = NextMission();
    if (Spots.IsValidIndex(M))
    {
        Out = Spots[M];
        return true;
    }
    return false;
}

FVector ATVAPlayerController::PlayerPos() const
{
    if (const APawn* P = GetPawn())
    {
        return P->GetActorLocation();
    }
    return ViewCam ? ViewCam->GetActorLocation() : FVector::ZeroVector;
}

float ATVAPlayerController::PlayerYaw() const
{
    return GetControlRotation().Yaw;
}

bool ATVAPlayerController::IsDriving() const
{
    return Car && GetPawn() == Car;
}

bool ATVAPlayerController::IsRiding() const
{
    return Hero && Hero->IsHidden() && !IsDriving();
}

FString ATVAPlayerController::ClockText() const
{
    const int32 S = (int32)GameSeconds % 86400;
    return FString::Printf(TEXT("%d:%02d"), S / 3600, S / 60 % 60);
}

bool ATVAPlayerController::GroundAt(const FVector2D& P, FVector& Out) const
{
    float Z = 0;
    const bool bOk = City->HeightAt(P, Z);
    Out = FVector(P.X, P.Y, Z);
    return bOk;
}

FVector ATVAPlayerController::RoadAt(const FVector2D& P, bool bBridge) const
{
    FCollisionQueryParams Q(SCENE_QUERY_STAT(TVARoad), true);
    if (Hero) { Q.AddIgnoredActor(Hero); }
    if (Car) { Q.AddIgnoredActor(Car); }
    if (Client) { Q.AddIgnoredActor(Client); }
    FVector G;
    GroundAt(P, G);
    FHitResult Hit;
    if (GetWorld()->LineTraceSingleByChannel(Hit, G + FVector(0, 0, bBridge ? 4000 : 250), G - FVector(0, 0, 500), ECC_WorldStatic, Q))
    {
        G.Z = FMath::Max(G.Z, (double)Hit.Location.Z);
    }
    return G;
}

/** Místa zakázek: podle GPS z učiva, jinak ulice v městské části. */
void ATVAPlayerController::BuildSpots()
{
    Spots.Reset();
    const FTVAChapter* C = Chapter();
    if (!C)
    {
        return;
    }
    const FTVADistrict* D = GI->City.FindDistrict(C->District);
    for (int32 I = 0; I < C->Missions.Num(); ++I)
    {
        const FTVAMission& M = C->Missions[I];
        FVector2D P = D ? D->Center : MapCenter, Dir(1, 0);
        if (M.Lat > 1 && M.Lon > 1)
        {
            P = TVAData::FromLatLon(M.Lat, M.Lon);
        }
        else if (D && !City->FindStreetPoint(M.Street, *D, I * 977 + 13, P, Dir))
        {
            City->FindAnyStreetPoint(*D, I * 977 + 13, P, Dir);
        }
        Spots.Add(FVector(P.X, P.Y, 0));
    }
}

/** Výška povrchu přesně v bodě (bod se nikam neposouvá). */
FVector ATVAPlayerController::StandAt(const FVector2D& At) const
{
    FCollisionQueryParams Q(SCENE_QUERY_STAT(TVAStand), true);
    if (Hero) { Q.AddIgnoredActor(Hero); }
    if (Car) { Q.AddIgnoredActor(Car); }
    if (Client) { Q.AddIgnoredActor(Client); }
    FVector G;
    GroundAt(At, G);
    FHitResult Hit;
    if (GetWorld()->LineTraceSingleByChannel(Hit, G + FVector(0, 0, 130), G - FVector(0, 0, 500), ECC_WorldStatic, Q))
    {
        G.Z = FMath::Max(G.Z, (double)Hit.Location.Z);
    }
    return G;
}

/** Nejbližší volné místo na zemi: ne v budově, ne pod střechou a ne nalepené na zdi. */
FVector ATVAPlayerController::FreeSpot(const FVector2D& At, float Clearance) const
{
    FCollisionQueryParams Q(SCENE_QUERY_STAT(TVASpawn), true);
    if (Hero) { Q.AddIgnoredActor(Hero); }
    if (Car) { Q.AddIgnoredActor(Car); }
    if (Client) { Q.AddIgnoredActor(Client); }
    FVector Result;
    GroundAt(At, Result);
    for (int32 Try = 0; Try < 90; ++Try)
    {
        const float A = Try * 2.4f, R = Try * 45.f;
        const FVector2D P = At + FVector2D(FMath::Cos(A), FMath::Sin(A)) * R;
        FVector G;
        GroundAt(P, G);
        FHitResult Hit;
        const bool bHit = GetWorld()->LineTraceSingleByChannel(Hit, G + FVector(0, 0, 8000), G - FVector(0, 0, 500), ECC_WorldStatic, Q);
        // nízký most poblíž: kamera by v něm uvízla a zakryl by obraz. Domy se nepočítají,
        // jinak by hráč u zastávky skončil daleko od vozidla.
        bool bLow = false;
        for (int32 Side = 0; Side < 8 && !bLow && Try < 80; ++Side)
        {
            const FVector Around = G + FVector(FMath::Cos(Side * PI / 4) * 450.f, FMath::Sin(Side * PI / 4) * 450.f, 0);
            FHitResult Above;
            FCollisionQueryParams Faces = Q;
            Faces.bReturnFaceIndex = true;
            if (GetWorld()->LineTraceSingleByChannel(Above, Around + FVector(0, 0, 600), Around + FVector(0, 0, 160), ECC_WorldStatic, Faces)
                && Above.GetComponent())
            {
                int32 Section = 0;
                UMaterialInterface* M = Above.GetComponent()->GetMaterialFromCollisionFaceIndex(Above.FaceIndex, Section);
                UMaterial* Base = M ? M->GetBaseMaterial() : nullptr;
                bLow = Base && Base->GetName() == TEXT("M_Road"); // mosty; koruny stromů nevadí
            }
        }
        if (!bLow && (!bHit || Hit.Location.Z < G.Z + 120.f) &&
            !GetWorld()->OverlapBlockingTestByChannel(G + FVector(0, 0, Clearance + 40.f), FQuat::Identity, ECC_Pawn,
                                                      FCollisionShape::MakeSphere(Clearance), Q))
        {
            return bHit ? FVector(G.X, G.Y, FMath::Max(G.Z, Hit.Location.Z)) : G;
        }
    }
    return Result;
}

void ATVAPlayerController::SpawnPlayer(const FVector2D& At, const FVector2D& Dir)
{
    City->LoadImmediate(FVector(At.X, At.Y, 0), 60000.f);
    const FVector Ground = FreeSpot(At, 120.f);
    const float Yaw = FMath::RadiansToDegrees(FMath::Atan2(Dir.Y, Dir.X));
    if (!Hero)
    {
        FActorSpawnParameters Params;
        Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        Hero = GetWorld()->SpawnActor<ATVACharacter>(Ground + FVector(0, 0, 100), FRotator(0, Yaw, 0), Params);
    }
    Hero->SetActorHiddenInGame(false);
    Hero->SetActorEnableCollision(true);
    Hero->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
    Hero->GetCharacterMovement()->StopMovementImmediately();
    Hero->Arm->TargetArmLength = 380.f;
    Hero->SetActorLocationAndRotation(Ground + FVector(0, 0, 100), FRotator(0, Yaw, 0), false, nullptr, ETeleportType::TeleportPhysics);
    Possess(Hero);
    SetViewTarget(Hero);
    SetControlRotation(FRotator(-10.f, Yaw, 0));
    ApplySkin();
}

void ATVAPlayerController::ApplySkin()
{
    if (Hero)
    {
        Hero->SetSkin(GI->CurrentSkin());
    }
}

void ATVAPlayerController::SpawnClient()
{
    if (Client)
    {
        Client->Destroy();
        Client = nullptr;
    }
    const int32 M = NextMission();
    if (!Spots.IsValidIndex(M))
    {
        return;
    }
    // souřadnice zakázky bývá uvnitř domu: zákazník vyjde před něj
    City->LoadImmediate(Spots[M], 25000.f);
    // a nikdy nestojí ve vozovce ani v kolejích: hledá se nejbližší místo na chodníku.
    // Body ověřené při sestavení učiva už na chodníku jsou a neposouvají se.
    const bool bExact = Chapter() && Chapter()->Missions.IsValidIndex(M) && Chapter()->Missions[M].bExact;
    FVector G = bExact ? StandAt(FVector2D(Spots[M])) : FreeSpot(FVector2D(Spots[M]), 90.f);
    if (!bExact && Roads.Loaded() && Roads.Clearance(FVector2D(G)) < 120.0)
    {
        const FVector2D Wanted(Spots[M]);
        int32 Tries = 0;
        for (int32 I = 1; I < 700 && Tries < 16; ++I)
        {
            const float A = I * 2.4f, R = 150.f * FMath::Sqrt((float)I);
            const FVector2D P = Wanted + FVector2D(FMath::Cos(A), FMath::Sin(A)) * R;
            if (Roads.Clearance(P) < 150.0)
            {
                continue;
            }
            ++Tries;
            const FVector Free = FreeSpot(P, 60.f);
            if (Roads.Clearance(FVector2D(Free)) >= 100.0)
            {
                G = Free;
                break;
            }
        }
    }
    Spots[M] = G;
    ATVANpc* Npc = GetWorld()->SpawnActor<ATVANpc>(G, FRotator::ZeroRotator);
    // zákazníka hraje jiná postava než hráč, pokud je na výběr
    const FTVASkin* Skin = nullptr;
    TArray<const FTVASkin*> Others;
    for (const FTVASkin& S : GI->Skins)
    {
        if (S.bCommon && S.Id != GI->Save->Skin)
        {
            Others.Add(&S);
        }
    }
    if (Others.Num())
    {
        Skin = Others[M % Others.Num()];
    }
    else
    {
        Skin = GI->CurrentSkin();
    }
    Npc->SetSkin(Skin);
    Npc->SetTalking(false);
    Client = Npc;
}

void ATVAPlayerController::StartChapter(int32 Index)
{
    if (!GI->Chapters.IsValidIndex(Index))
    {
        return;
    }
    StopVoice();
    ChapterIndex = Index;
    Asked.Empty();
    bHasTarget = false;
    const FTVAChapter& C = GI->Chapters[Index];
    BuildSpots();

    const FTVADistrict* D = GI->City.FindDistrict(C.District);
    FVector2D Start = D ? D->Center : MapCenter, Dir(1, 0);
    const int32 M = NextMission();
    if (Spots.IsValidIndex(M))
    {
        Start = FVector2D(Spots[M]) - FVector2D(1800, 900);
    }
    else if (D)
    {
        City->FindAnyStreetPoint(*D, 7, Start, Dir);
    }
    if (Spots.IsValidIndex(M))
    {
        Dir = (FVector2D(Spots[M]) - Start).GetSafeNormal();
    }
    if (Car)
    {
        Car->Destroy();
        Car = nullptr;
    }
    SpawnPlayer(Start, Dir);
    SpawnClient();
    MapCenter = Start;
    // automatické zkoušky nečekají; "nacteni" zkouší právě čekání
    if (!bAutotest && (CheckMode.IsEmpty() || CheckMode == TEXT("nacteni") || CheckMode == TEXT("film") || CheckMode == TEXT("vykon")))
    {
        BeginLoading([this]() { BeginChapter(); });
    }
    else
    {
        BeginChapter();
    }
}

void ATVAPlayerController::UpdateTraffic(float DeltaSeconds)
{
    if (!bTrafficTried && Streets.Loaded())
    {
        bTrafficTried = true;
        Traffic.Load(TVAData::Dir(), &Streets);
        Signs.Load(TVAData::Dir());
    }
    if (!Hero)
    {
        Traffic.Clear();
        Signs.Clear();
        return;
    }
    if (Screen != ETVAScreen::Play && Screen != ETVAScreen::Loading)
    {
        return; // v mapě a nabídkách provoz stojí
    }
    TArray<AActor*> Ignore = {Hero, Car, Client};
    Traffic.PlayerRadius = IsDriving() ? 320.f : 230.f;
    const int32 Most = 20 + 14 * FMath::Clamp(GI->Save->Quality, 0, 2);
    Traffic.Update(GetWorld(), FMath::Min(DeltaSeconds, 0.05f), GameSeconds, PlayerPos(),
                   IsDriving() ? Car->GetActorLocation() : Hero->GetActorLocation(), Transit, Ignore, Most,
                   [this](const FVector2D& P, bool bBridge) { return RoadAt(P, bBridge); });
    Signs.Update(GetWorld(), PlayerPos(), GameSeconds, Traffic, [this](const FVector2D& P) { return RoadAt(P, false); });
}

void ATVAPlayerController::BeginLoading(TFunction<void()> Then)
{
    AfterLoading = MoveTemp(Then);
    LoadingShown = LoadingTime = LoadingStill = 0.f;
    LoadingTotal = FMath::Max(1, City->Missing(PlayerPos()));
    LoadingYaw = GetControlRotation().Yaw;
    // při každém načítání běží úvodní scéna; když skončí dřív než načítání, pokračuje čekací smyčka
    bLoadFilm = bIntroFilm = bLoadReady = false;
    if (HasFilm(TEXT("uvod")))
    {
        bLoadFilm = bIntroFilm = OpenMovie(TEXT("uvod"), false);
    }
    LoadingSmooth = 0.f;
    PreloadModels();
    Show(ETVAScreen::Loading);
}

static TSharedPtr<FStreamableHandle> GModels;

void ATVAPlayerController::PreloadModels()
{
    // vozy, auta, značky a postavy se jinak načítají až za jízdy a hra se při tom zasekne
    if (GModels.IsValid())
    {
        return;
    }
    static FStreamableManager Manager;
    TArray<FAssetData> Assets;
    IAssetRegistry& Registry = FModuleManager::LoadModuleChecked<FAssetRegistryModule>(TEXT("AssetRegistry")).Get();
    for (const TCHAR* Folder : {TEXT("/Game/Auta"), TEXT("/Game/Vozy"), TEXT("/Game/Doprava"), TEXT("/Game/Postavy")})
    {
        Registry.GetAssetsByPath(Folder, Assets, true);
    }
    TArray<FSoftObjectPath> Paths;
    for (const FAssetData& A : Assets)
    {
        Paths.Add(A.ToSoftObjectPath());
    }
    if (Paths.Num())
    {
        GModels = Manager.RequestAsyncLoad(Paths, FStreamableDelegate(), FStreamableManager::DefaultAsyncLoadPriority, true);
    }
}

bool ATVAPlayerController::ModelsLoaded() const
{
    return !GModels.IsValid() || GModels->HasLoadCompleted();
}

void ATVAPlayerController::TickLoading(float DeltaSeconds)
{
    const int32 Missing = City->Missing(PlayerPos());
    LoadingTime += DeltaSeconds;
    LoadingStill = Missing ? 0.f : LoadingStill + DeltaSeconds;
    LoadingShown = FMath::Max(LoadingShown, FMath::Min(1.f - static_cast<float>(Missing) / LoadingTotal, LoadingTime / 4.f));
    if (!bLoadReady)
    {
        // kamera se za obrazovkou jednou otočí dokola, ať se materiály a modely připraví předem
        SetControlRotation(FRotator(LoadingTime < 5.f ? -10.f : -25.f, LoadingYaw + LoadingTime * 80.f, 0));
        // hotovo, až je okolí i modely v paměti a snímky se přestanou zadrhávat
        const bool bLoaded = LoadingStill > 1.5f && ModelsLoaded();
        LoadingSmooth = bLoaded && DeltaSeconds < 0.045f ? LoadingSmooth + DeltaSeconds : 0.f;
        if ((LoadingTime > 10.f && LoadingSmooth > 2.5f) || (bLoaded && LoadingTime > 30.f) || LoadingTime > 90.f)
        {
            bLoadReady = true;
            SetControlRotation(FRotator(-10.f, LoadingYaw, 0));
        }
    }
    if (bIntroFilm)
    {
        VideoTime += DeltaSeconds;
        if (VideoTime > 1.5f && !Media->IsPlaying() && !Media->IsPreparing())
        {
            SkipIntroFilm(); // scéna dohrála: do hry, nebo do smyčky
        }
        return;
    }
    if (bLoadReady)
    {
        FinishLoading();
    }
}

void ATVAPlayerController::SkipIntroFilm()
{
    if (Screen != ETVAScreen::Loading)
    {
        return;
    }
    if (bLoadReady)
    {
        FinishLoading();
        return;
    }
    if (bIntroFilm)
    {
        bIntroFilm = false;
        GI->Save->bFilmSeen = true;
        GI->Write();
        CloseMovie();
        bLoadFilm = OpenMovie(TEXT("uvod_smycka"), true);
        Root->Refresh();
    }
}

void ATVAPlayerController::FinishLoading()
{
    if (Screen != ETVAScreen::Loading || !bLoadReady)
    {
        return;
    }
    if (bIntroFilm)
    {
        GI->Save->bFilmSeen = true;
        GI->Write();
    }
    if (bLoadFilm)
    {
        CloseMovie();
    }
    bLoadFilm = bIntroFilm = false;
    Show(ETVAScreen::Play);
    if (AfterLoading)
    {
        const TFunction<void()> Then = MoveTemp(AfterLoading);
        AfterLoading = nullptr;
        Then();
    }
}

void ATVAPlayerController::BeginChapter()
{
    const FTVAChapter& C = GI->Chapters[ChapterIndex];
    Show(ETVAScreen::Play);

    if (!C.bReady)
    {
        Toast(TEXT("Učivo pro tuto část se teprve připravuje. Můžeš ji projít pěšky, autem i MHD."), 7.f);
        return;
    }
    FTVAProgress& P = GI->Progress(C.Id);
    auto Seen = [this]()
    {
        GI->Progress(Chapter()->Id).bIntroSeen = true;
        GI->Write();
        Show(ETVAScreen::Play);
        Toast(TEXT("Jdi za oranžovou značkou. E = promluvit, V = auto, M = mapa, H = ovládání."), 8.f);
    };
    const FString Film = TEXT("film_") + C.Id;
    if (!P.bIntroSeen && HasFilm(Film))
    {
        // film nahrazuje úvodní rozhovor; u Slatiny jen jeho první tři repliky
        TArray<FTVALine> Rest;
        if (C.Id == TEXT("01-slatina"))
        {
            for (int32 I = 3; I < C.Intro.Num(); ++I)
            {
                Rest.Add(C.Intro[I]);
            }
        }
        PlayVideo(Film, [this, Rest, Seen]() { Say(Rest, Seen); });
    }
    else if (!P.bIntroSeen && C.Intro.Num())
    {
        Say(C.Intro, Seen);
    }
    else
    {
        Toast(FString::Printf(TEXT("%s – %s"), *C.District, *C.Name), 5.f);
    }
}

void ATVAPlayerController::ExitToMenu()
{
    StopVoice();
    if (Client) { Client->Destroy(); Client = nullptr; }
    if (Car) { Car->Destroy(); Car = nullptr; }
    UnPossess();
    if (Hero) { Hero->Destroy(); Hero = nullptr; }
    ChapterIndex = -1;
    Spots.Reset();
    SetViewTarget(ViewCam);
    GI->Write();
    Show(ETVAScreen::Menu);
}

// ---------------------------------------------------------------- dialogy a otázky

void ATVAPlayerController::Say(const TArray<FTVALine>& Lines, TFunction<void()> Done)
{
    if (!Lines.Num())
    {
        if (Done) { Done(); }
        return;
    }
    Dialog.Lines = Lines;
    Dialog.Index = 0;
    Dialog.Done = MoveTemp(Done);
    Show(ETVAScreen::Dialog);
    PlayVoice(Dialog.Lines[0].Voice);
}

void ATVAPlayerController::NextLine()
{
    if (Screen != ETVAScreen::Dialog)
    {
        return;
    }
    StopVoice();
    if (++Dialog.Index < Dialog.Lines.Num())
    {
        Root->Refresh();
        PlayVoice(Dialog.Lines[Dialog.Index].Voice);
        return;
    }
    TFunction<void()> Done = MoveTemp(Dialog.Done);
    Dialog = FTVADialog();
    Screen = ETVAScreen::Play;
    if (Done)
    {
        Done();
    }
    if (Screen == ETVAScreen::Play)
    {
        Show(ETVAScreen::Play);
    }
}

void ATVAPlayerController::Ask(const FTVAQuestion& Q, const FString& Title, TFunction<void(bool)> Done)
{
    // hra se neptá na nic, co předem nevysvětlila
    TArray<FTVALine> Lesson;
    TArray<FString> New;
    if (const FTVAChapter* C = Chapter())
    {
        for (const FString& CardId : Q.Cards)
        {
            const FTVACard* K = C->FindCard(CardId);
            if (!K || GI->Save->SeenCards.Contains(CardId))
            {
                continue;
            }
            FString Text = FString::Printf(TEXT("<b>%s</b>\n%s"), *K->Name, *K->Text);
            if (!K->Example.IsEmpty())
            {
                Text += TEXT("\n\n<b>Příklad:</b> ") + K->Example;
            }
            Lesson.Add({K->Who, Text, K->Id});
            New.Add(CardId);
        }
    }
    if (Lesson.Num())
    {
        Say(Lesson, [this, Q, Title, Done, New]()
        {
            for (const FString& CardId : New)
            {
                GI->Save->SeenCards.AddUnique(CardId);
            }
            GI->Write();
            Ask(Q, Title, Done);
        });
        return;
    }
    Quiz = FTVAQuiz();
    Quiz.Q = Q;
    Quiz.Title = Title;
    Quiz.Done = MoveTemp(Done);
    for (int32 I = 0; I < Q.Options.Num(); ++I)
    {
        Quiz.Order.Add(I);
    }
    for (int32 I = Quiz.Order.Num() - 1; I > 0; --I)
    {
        Quiz.Order.Swap(I, FMath::RandRange(0, I));
    }
    Show(ETVAScreen::Quiz);
}

void ATVAPlayerController::Choose(int32 Shown)
{
    if (Screen != ETVAScreen::Quiz || Quiz.Answered() || !Quiz.Order.IsValidIndex(Shown))
    {
        return;
    }
    Quiz.Chosen = Shown;
    const bool bRight = Quiz.Right();
    if (const FTVAChapter* C = Chapter())
    {
        FTVAProgress& P = GI->Progress(C->Id);
        (bRight ? P.Correct : P.Wrong) += 1;
        FTVAAnswer A;
        A.Time = FDateTime::Now().ToString(TEXT("%d.%m.%Y %H:%M:%S"));
        A.Chapter = C->Name;
        A.Question = Quiz.Q.Id;
        A.Text = Quiz.Q.Text;
        A.Chosen = Quiz.Q.Options[Quiz.Order[Shown]];
        A.bCorrect = bRight;
        GI->Save->Log.Add(A);
        GI->Write();
    }
    if (ATVANpc* Npc = Cast<ATVANpc>(Client))
    {
        Npc->React(bRight ? TEXT("Yes") : TEXT("No"), 2.5f);
    }
    if (Hero && !IsRiding() && !bRight)
    {
        Hero->Gesture(TEXT("Facepalm"), 3.f);
    }
    Root->Refresh();
}

void ATVAPlayerController::QuizContinue()
{
    if (Screen != ETVAScreen::Quiz || !Quiz.Answered())
    {
        return;
    }
    const bool bRight = Quiz.Right();
    TFunction<void(bool)> Done = MoveTemp(Quiz.Done);
    Screen = ETVAScreen::Play;
    if (Done)
    {
        Done(bRight);
    }
    if (Screen == ETVAScreen::Play)
    {
        Show(ETVAScreen::Play);
    }
}

const FTVAQuestion* ATVAPlayerController::PickQuestion(const FString& Topic)
{
    const FTVAChapter* C = Chapter();
    if (!C || !C->Questions.Num())
    {
        return nullptr;
    }
    TArray<FString> Topics;
    if (!Topic.IsEmpty())
    {
        Topics.Add(Topic);
    }
    else
    {
        const int32 M = NextMission();
        if (C->Missions.IsValidIndex(M))
        {
            Topics = C->Missions[M].Topics;
        }
    }
    TArray<const FTVAQuestion*> Fit;
    for (const FTVAQuestion& Q : C->Questions)
    {
        if (!Topics.Num() || Topics.Contains(Q.Topic))
        {
            Fit.Add(&Q);
        }
    }
    if (!Fit.Num())
    {
        for (const FTVAQuestion& Q : C->Questions)
        {
            Fit.Add(&Q);
        }
    }
    TArray<const FTVAQuestion*> Fresh = Fit.FilterByPredicate([&](const FTVAQuestion* Q) { return !Asked.Contains(Q->Id); });
    if (!Fresh.Num())
    {
        for (const FTVAQuestion* Q : Fit)
        {
            Asked.Remove(Q->Id);
        }
        Fresh = Fit;
    }
    const FTVAQuestion* Picked = Fresh[FMath::RandRange(0, Fresh.Num() - 1)];
    Asked.Add(Picked->Id);
    return Picked;
}

void ATVAPlayerController::Practice()
{
    const FTVAQuestion* Q = PickQuestion(FString());
    if (!Q)
    {
        Toast(TEXT("V této kapitole zatím nejsou otázky."));
        return;
    }
    Ask(*Q, TEXT("Procvičování"), [this](bool)
    {
        Show(ETVAScreen::Pause);
    });
}

// ---------------------------------------------------------------- zakázky

void ATVAPlayerController::RunMission(int32 M)
{
    const FTVAChapter* C = Chapter();
    if (!C || !C->Missions.IsValidIndex(M))
    {
        return;
    }
    const FTVAMission& Mi = C->Missions[M];
    if (ATVANpc* Npc = Cast<ATVANpc>(Client))
    {
        const FVector To = PlayerPos() - Npc->GetActorLocation();
        Npc->SetActorRotation(FRotator(0, To.Rotation().Yaw, 0));
        Npc->SetTalking(true);
    }
    TArray<FTVALine> Lines;
    if (!Mi.Problem.IsEmpty())
    {
        Lines.Add({TEXT("#") + Mi.Client, Mi.Problem, Mi.Id + TEXT("-problem")});
    }
    Lines.Append(Mi.Talk);
    auto Talk = [this, M, Lines]()
    {
        Say(Lines, [this, M]() { RunStep(M, 0); });
    };
    // před závěrečnou zakázkou první kapitoly běží poplachová scéna
    if (C->Id == TEXT("01-slatina") && M == C->Missions.Num() - 1)
    {
        PlayVideo(TEXT("alarm"), Talk);
    }
    else
    {
        Talk();
    }
}

void ATVAPlayerController::RunStep(int32 M, int32 S)
{
    const FTVAChapter* C = Chapter();
    if (!C || !C->Missions.IsValidIndex(M))
    {
        return;
    }
    const FTVAMission& Mi = C->Missions[M];
    if (!Mi.Steps.IsValidIndex(S))
    {
        FinishMission(M);
        return;
    }
    if (Hero)
    {
        Hero->Gesture(WorkAnim(Mi.Steps[S].Name), 8.f);
    }
    const FTVAStep& Step = Mi.Steps[S];
    TArray<FTVALine> Lines;
    Lines.Add({TEXT("ty"), FString::Printf(TEXT("<b>%s.</b> %s"), *Step.Name, *Step.Message), FString::Printf(TEXT("%s-krok-%d"), *Mi.Id, S)});
    Say(Lines, [this, M, S]() { AskStep(M, S); });
}

void ATVAPlayerController::AskStep(int32 M, int32 S)
{
    const FTVAChapter* C = Chapter();
    if (!C || !C->Missions.IsValidIndex(M) || !C->Missions[M].Steps.IsValidIndex(S))
    {
        return;
    }
    const FTVAStep& Step = C->Missions[M].Steps[S];
    const FTVAQuestion* Q = PickQuestion(Step.Topic);
    if (!Q)
    {
        RunStep(M, S + 1);
        return;
    }
    const FString Title = FString::Printf(TEXT("%s – krok %d z %d: %s"), *C->Missions[M].Name, S + 1,
                                          C->Missions[M].Steps.Num(), *Step.Name);
    Ask(*Q, Title, [this, M, S](bool bRight)
    {
        if (bRight)
        {
            RunStep(M, S + 1);
        }
        else
        {
            AskStep(M, S); // jiná otázka ke stejnému kroku
        }
    });
}

void ATVAPlayerController::FinishMission(int32 M)
{
    const FTVAChapter* C = Chapter();
    const FTVAMission Mi = C->Missions[M];
    FTVAProgress& P = GI->Progress(C->Id);
    if (!P.Done.Contains(Mi.Id))
    {
        P.Done.Add(Mi.Id);
        GI->Save->Coins += Mi.Reward;
        GI->Write();
    }
    if (Hero)
    {
        Hero->Gesture(TEXT("Cheer"), 2.6f);
    }
    if (ATVANpc* Npc = Cast<ATVANpc>(Client))
    {
        Npc->React(TEXT("Clap"), 3.f);
    }
    TArray<FTVALine> Lines = Mi.DoneLines;
    for (FTVALine& L : Lines)
    {
        if (L.Who.IsEmpty())
        {
            L.Who = TEXT("#") + Mi.Client;
        }
    }
    Lines.Add({TEXT("#Zakázka splněna"), FString::Printf(TEXT("Odměna <b>%d Kč</b>. Poznámky najdeš v zápisníku (N)."), Mi.Reward), TEXT("")});
    Say(Lines, [this]()
    {
        const int32 Next = NextMission();
        if (Next < 0)
        {
            FinishChapter();
            return;
        }
        SpawnClient();
        Show(ETVAScreen::Play);
        const FTVAMission& N = Chapter()->Missions[Next];
        Toast(FString::Printf(TEXT("Další zakázka: %s – %s"), *N.Name, *N.Street), 7.f);
    });
}

void ATVAPlayerController::FinishChapter()
{
    const FTVAChapter* C = Chapter();
    GI->Progress(C->Id).bFinished = true;
    GI->Write();
    if (Hero)
    {
        Hero->Gesture(TEXT("Dance"), 9.f);
    }
    if (Client)
    {
        Client->Destroy();
        Client = nullptr;
    }
    const TArray<FTVALine> Outro = C->Outro;
    auto Rest = [this, Outro]()
    {
        Say(Outro, [this]()
        {
            Show(ETVAScreen::Play);
            Show(ETVAScreen::Results);
            Toast(TEXT("Zápis ke kapitole je celý v zápisníku (N). Jde uložit jako PDF nebo Word."), 12.f);
        });
    };
    if (C->Id == TEXT("29-brno-stred") && HasFilm(TEXT("film_finale")))
    {
        // závěrečný film nahrazuje poslední rozhovor
        PlayVideo(TEXT("film_finale"), [this]()
        {
            Show(ETVAScreen::Play);
            Show(ETVAScreen::Results);
            Toast(TEXT("Zápis ke kapitole je celý v zápisníku (N). Jde uložit jako PDF nebo Word."), 12.f);
        });
    }
    else if (C->Id == TEXT("01-slatina"))
    {
        PlayVideo(TEXT("finale"), Rest);
    }
    else
    {
        Rest();
    }
}

// ---------------------------------------------------------------- video a hlas

void ATVAPlayerController::PlayVideo(const FString& Name, TFunction<void()> Done)
{
    if (bAutotest || !OpenMovie(Name, false))
    {
        Done();
        return;
    }
    VideoDone = MoveTemp(Done);
    Show(ETVAScreen::Video);
}

void ATVAPlayerController::ShowIntroFilm()
{
    PlayVideo(TEXT("uvod"), [this]() { Show(ETVAScreen::Menu); });
}

bool ATVAPlayerController::OpenMovie(const FString& Name, bool bLoop)
{
    const FString Path = FPaths::ConvertRelativePathToFull(FPaths::ProjectContentDir() / TEXT("Movies") / (Name + TEXT(".mp4")));
    if (!VideoMaterial || !FPaths::FileExists(Path))
    {
        return false;
    }
    Media->SetLooping(bLoop);
    if (!Media->OpenFile(Path))
    {
        return false;
    }
    TVAData::LoadSubtitles(Name, Subtitles);
    VideoTime = 0.f;
    MediaSound->SetVolumeMultiplier(GI->Save->Volume);
    MediaSound->Start();
    return true;
}

void ATVAPlayerController::CloseMovie()
{
    Media->Close();
    MediaSound->Stop();
    Subtitles.Reset();
}

bool ATVAPlayerController::HasFilm(const FString& Name)
{
    // zkoušky ostatních věcí filmy přeskakují
    FString Mode;
    if (IsTestRun() && !(FParse::Value(FCommandLine::Get(), TEXT("TVACheck="), Mode) && Mode == TEXT("film")))
    {
        return false;
    }
    return FPaths::FileExists(FPaths::ProjectContentDir() / TEXT("Movies") / (Name + TEXT(".mp4")));
}

FString ATVAPlayerController::Subtitle() const
{
    const float Now = Media ? Media->GetTime().GetTotalSeconds() : 0.f;
    for (const FTVASubtitle& S : Subtitles)
    {
        if (Now >= S.From && Now <= S.To)
        {
            return S.Who.IsEmpty() ? S.Text : S.Who + TEXT(": ") + S.Text;
        }
    }
    return FString();
}

void ATVAPlayerController::SkipVideo()
{
    if (Screen != ETVAScreen::Video)
    {
        return;
    }
    CloseMovie();
    Screen = ETVAScreen::Play;
    TFunction<void()> Done = MoveTemp(VideoDone);
    if (Done)
    {
        Done();
    }
    if (Screen == ETVAScreen::Play)
    {
        Show(ETVAScreen::Play);
    }
}

void ATVAPlayerController::PlayVoice(const FString& Key)
{
    StopVoice();
    if (Key.IsEmpty() || !GI->Save->bVoice || GI->Save->Volume <= 0.f)
    {
        return;
    }
    TArray<uint8> File;
    if (!FFileHelper::LoadFileToArray(File, *(TVAData::Dir() / TEXT("voice") / (Key + TEXT(".wav"))), FILEREAD_Silent) ||
        File.Num() < 44 || FMemory::Memcmp(File.GetData(), "RIFF", 4) != 0)
    {
        return;
    }
    int32 Pos = 12, Rate = 0, Channels = 0, Bits = 0, DataAt = 0, DataSize = 0;
    while (Pos + 8 <= File.Num())
    {
        int32 Size = 0;
        FMemory::Memcpy(&Size, &File[Pos + 4], 4);
        if (Size < 0)
        {
            break;
        }
        if (FMemory::Memcmp(&File[Pos], "fmt ", 4) == 0 && Pos + 24 <= File.Num())
        {
            uint16 C16 = 0, B16 = 0;
            FMemory::Memcpy(&C16, &File[Pos + 10], 2);
            FMemory::Memcpy(&Rate, &File[Pos + 12], 4);
            FMemory::Memcpy(&B16, &File[Pos + 22], 2);
            Channels = C16;
            Bits = B16;
        }
        else if (FMemory::Memcmp(&File[Pos], "data", 4) == 0)
        {
            DataAt = Pos + 8;
            DataSize = FMath::Min(Size, File.Num() - DataAt);
            break;
        }
        Pos += 8 + Size + (Size & 1);
    }
    if (Bits != 16 || Rate <= 0 || Channels <= 0 || DataSize <= 0)
    {
        return;
    }
    USoundWaveProcedural* Wave = NewObject<USoundWaveProcedural>(this);
    Wave->SetSampleRate(Rate);
    Wave->NumChannels = Channels;
    Wave->Duration = (float)DataSize / (Rate * Channels * 2);
    Wave->SoundGroup = SOUNDGROUP_Voice;
    Wave->bLooping = false;
    Wave->QueueAudio(&File[DataAt], DataSize);
    Voice = UGameplayStatics::SpawnSound2D(this, Wave, GI->Save->Volume);
    if (Voice)
    {
        Voice->StopDelayed(Wave->Duration + 0.3f);
    }
}

void ATVAPlayerController::StopVoice()
{
    if (Voice)
    {
        Voice->Stop();
        Voice = nullptr;
    }
}

// ---------------------------------------------------------------- akce

void ATVAPlayerController::Interact()
{
    if (Screen != ETVAScreen::Play || !Hero)
    {
        return;
    }
    if (IsRiding() && Transit->IsDriven())
    {
        int32 Reward = 0;
        const FString Text = Transit->ToggleDoors(GameSeconds, Reward);
        if (Reward > 0)
        {
            GI->Save->Coins += Reward;
            GI->Write();
        }
        Toast(Text, 4.f);
        FVector2D Door;
        if (Reward > 0 && Crowd && Transit->DoorAt(Hero->GetActorLocation() - FVector(0, 0, 250.f), Door))
        {
            const FVector2D Away = (Door - FVector2D(Hero->GetActorLocation())).GetSafeNormal();
            Crowd->Alight(Door, Away, 1 + FMath::RandHelper(3));
        }
        if (Transit->Finished())
        {
            const FTVADriveState D = Transit->Driving();
            const int32 Bonus = D.Missed == 0 && D.Served > 0 ? 200 : 0;
            GI->Save->Coins += Bonus;
            GI->Write();
            Toast(FString::Printf(TEXT("Konečná. Obslouženo %d zastávek, na čas %d, projeto %d.%s"), D.Served, D.OnTime, D.Missed,
                                  Bonus ? TEXT(" Bonus +200 Kč za jízdu bez chyby.") : TEXT("")), 9.f);
            LeaveVehicle();
        }
        return;
    }
    if (IsRiding())
    {
        FVector Pos;
        float Yaw;
        int32 Dwell, Next;
        const bool bStanding = !Transit->State(RideTrip, GameSeconds, Pos, Yaw, Dwell, Next) || Dwell >= 0;
        if (!bInside)
        {
            if (!bStanding)
            {
                Toast(TEXT("Vystoupit můžeš až v zastávce."));
                return;
            }
            LeaveVehicle();
            return;
        }
        FVector Outside;
        if (Walker.Seat >= 0)
        {
            Transit->ToggleSeat(RideTrip, Walker);
        }
        else if (bStanding && Transit->AtDoor(RideTrip, Walker, Outside))
        {
            const float Facing = GetControlRotation().Yaw;
            SetInside(false);
            RideTrip = -1;
            SpawnPlayer(FVector2D(Outside), FVector2D(FRotator(0, Facing, 0).Vector()));
        }
        else if (Transit->ToggleSeat(RideTrip, Walker))
        {
            SetControlRotation(FRotator(-8.f, RideYaw, 0));
        }
        else
        {
            Toast(bStanding ? TEXT("Dojdi ke dveřím, nebo k sedadlu.") : TEXT("Sednout si můžeš u sedadla, vystoupit v zastávce u dveří."));
        }
        return;
    }
    if (IsDriving())
    {
        if (Car->SpeedKmh() > 8.f)
        {
            Toast(TEXT("Nejdřív zastav (mezerník)."));
            return;
        }
        const FVector Side = Car->GetActorRightVector() * -170.f;
        Car->Stop();
        SpawnPlayer(FVector2D(Car->GetActorLocation() + Side), FVector2D(Car->GetActorForwardVector()));
        return;
    }
    const FVector Me = Hero->GetActorLocation();
    if (Client && FVector::Dist2D(Me, Client->GetActorLocation()) < 380.f)
    {
        RunMission(NextMission());
        return;
    }
    const int32 Trip = Transit->Boardable(Me);
    if (Trip >= 0)
    {
        BoardTrip(Trip);
        return;
    }
    if (Car && FVector::Dist2D(Me, Car->GetActorLocation()) < 420.f)
    {
        Hero->SetActorHiddenInGame(true);
        Hero->SetActorEnableCollision(false);
        Hero->GetCharacterMovement()->DisableMovement();
        const float Yaw = Car->GetActorRotation().Yaw;
        Possess(Car);
        SetViewTarget(Car);
        SetControlRotation(FRotator(Car->InCab() ? -8.f : -12.f, Yaw, 0));
        CarYaw = Yaw;
        if (Car->HasCab()) { Toast(TEXT("C = pohled z místa řidiče")); }
    }
}

void ATVAPlayerController::BoardTrip(int32 Trip)
{
    RideTrip = Trip;
    const bool bInterior = Transit->Enter(Trip, Hero->GetActorLocation(), Walker);
    Hero->SetActorHiddenInGame(true);
    Hero->SetActorEnableCollision(false);
    Hero->GetCharacterMovement()->DisableMovement();
    if (!bInterior)
    {
        Hero->Arm->TargetArmLength = 1500.f;
        Toast(FString::Printf(TEXT("Nastoupil jsi: %s. E = vystoupit v zastávce, F = převzít řízení."), *Transit->TripLabel(Trip)), 6.f);
        return;
    }
    SetInside(true);
    FVector At;
    Transit->Eye(Trip, Walker, At, RideYaw);
    SetControlRotation(FRotator(-6.f, RideYaw, 0));
    Toast(FString::Printf(TEXT("Nastoupil jsi: %s. WASD chůze · E sednout nebo vystoupit dveřmi · F řízení z kabiny vpředu."), *Transit->TripLabel(Trip)), 8.f);
}

void ATVAPlayerController::SetInside(bool bOn)
{
    bInside = bOn;
    if (!Hero)
    {
        return;
    }
    // uvnitř je kamera v očích hráče, venku zase za ním
    Hero->Arm->TargetArmLength = bOn ? 0.f : 380.f;
    Hero->Arm->SocketOffset = bOn ? FVector::ZeroVector : FVector(0, 45.f, 70.f);
    Hero->Arm->bDoCollisionTest = !bOn;
    Hero->Arm->bEnableCameraLag = !bOn;
}

void ATVAPlayerController::UpdateInside(float DeltaSeconds)
{
    if (!bInside)
    {
        return;
    }
    if (!Hero || !IsRiding())
    {
        SetInside(false);
        return;
    }
    if (Transit->IsDriven())
    {
        return;
    }
    if (Screen == ETVAScreen::Play && Walker.Seat < 0)
    {
        const float Fwd = static_cast<float>(IsInputKeyDown(EKeys::W) || IsInputKeyDown(EKeys::Up)) - static_cast<float>(IsInputKeyDown(EKeys::S) || IsInputKeyDown(EKeys::Down));
        const float Right = static_cast<float>(IsInputKeyDown(EKeys::D) || IsInputKeyDown(EKeys::Right)) - static_cast<float>(IsInputKeyDown(EKeys::A) || IsInputKeyDown(EKeys::Left));
        const FRotator Look(0, GetControlRotation().Yaw, 0);
        const FVector Dir = (Look.Vector() * Fwd + FRotationMatrix(Look).GetUnitAxis(EAxis::Y) * Right).GetSafeNormal2D();
        Transit->Walk(RideTrip, Walker, FVector2D(Dir) * 150.0 * FMath::Min(DeltaSeconds, 0.05f));
    }
    FVector At;
    float Yaw;
    if (Transit->Eye(RideTrip, Walker, At, Yaw))
    {
        Hero->SetActorLocation(At, false, nullptr, ETeleportType::TeleportPhysics);
        FRotator View = GetControlRotation();
        View.Yaw += FMath::FindDeltaAngleDegrees(RideYaw, Yaw); // pohled se točí s vozem
        SetControlRotation(View);
        RideYaw = Yaw;
    }
}

void ATVAPlayerController::KeyEmote()
{
    if (Screen == ETVAScreen::Play && Hero && GetPawn() == Hero && !IsRiding())
    {
        Hero->Gesture(TEXT("Dance"), 7.f);
    }
}

void ATVAPlayerController::KeyReturn()
{
    if (Screen == ETVAScreen::Play && IsRiding() && Transit->IsDriven())
    {
        Transit->ReturnToLine();
    }
}

void ATVAPlayerController::KeyTakeOver()
{
    if (Screen != ETVAScreen::Play || !Hero || IsDriving())
    {
        return;
    }
    if (IsRiding() && Transit->IsDriven())
    {
        if (Transit->Driving().Speed > 10.f)
        {
            Toast(TEXT("Nejdřív zastav."));
            return;
        }
        Transit->Release(GameSeconds);
        if (Transit->ToCab(RideTrip, Walker))
        {
            SetInside(true);
            FVector At;
            Transit->Eye(RideTrip, Walker, At, RideYaw);
            SetControlRotation(FRotator(-6.f, RideYaw, 0));
        }
        else
        {
            Hero->Arm->TargetArmLength = 1500.f;
        }
        Toast(TEXT("Řízení předáno. Jedeš dál jako cestující."));
        return;
    }
    if (!IsRiding())
    {
        const int32 Trip = Transit->Boardable(Hero->GetActorLocation());
        if (Trip < 0)
        {
            Toast(TEXT("Řídit můžeš vůz, ve kterém jedeš, nebo který stojí v zastávce u tebe."));
            return;
        }
        BoardTrip(Trip);
    }
    if (bInside && !Transit->AtCab(RideTrip, Walker))
    {
        Toast(TEXT("Řídit můžeš jen z kabiny: dojdi úplně dopředu a zmáčkni F."), 5.f);
        return;
    }
    if (Transit->TakeOver(RideTrip, GameSeconds))
    {
        SetInside(false);
        Hero->Arm->TargetArmLength = 2000.f;
        SetControlRotation(FRotator(-14.f, GetControlRotation().Yaw, 0));
        LastLook = 0.f;
        Toast(TEXT("Řídíš! W jízda, S brzda, mezerník záchranná brzda, A/D u šaliny přehazuje výhybky (R vrátí před špatnou), u autobusu vyhýbání, E dveře, F předat."), 10.f);
    }
}

void ATVAPlayerController::LeaveVehicle()
{
    FVector Pos;
    float Yaw = 0;
    int32 Dwell = -1, Next = 0;
    if (RideTrip < 0 || !Transit->State(RideTrip, GameSeconds, Pos, Yaw, Dwell, Next))
    {
        Pos = Hero->GetActorLocation();
    }
    RideTrip = -1;
    SetInside(false);
    const FVector2D Dir(FMath::Cos(FMath::DegreesToRadians(Yaw)), FMath::Sin(FMath::DegreesToRadians(Yaw)));
    SpawnPlayer(FVector2D(Pos) + FVector2D(-Dir.Y, Dir.X) * 270.0, Dir);
}

void ATVAPlayerController::SummonCar()
{
    if (Screen != ETVAScreen::Play || !Hero || IsDriving() || IsRiding())
    {
        return;
    }
    if (!Car)
    {
        FActorSpawnParameters Params;
        Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        Car = GetWorld()->SpawnActor<ATVACar>(Hero->GetActorLocation(), FRotator::ZeroRotator, Params);
    }
    const FVector Me = Hero->GetActorLocation();
    const float Look = GetControlRotation().Yaw;
    FCollisionQueryParams Q(SCENE_QUERY_STAT(TVACarSpot), true, Hero);
    Q.AddIgnoredActor(Car);
    // nejdřív do pravého pruhu nejbližší silnice po směru jízdy, ať se dá rovnou vyjet
    FTVASpot Spot;
    if (Streets.Nearest(FVector2D(Me), FVector2D(FRotator(0, Look, 0).Vector()), 8000.0, true, Spot))
    {
        for (const double Shift : {0.0, 700.0, -700.0, 1500.0, -1500.0, 2500.0, -2500.0})
        {
            FVector2D Lane, Ahead;
            Streets.LanePose(Spot, Shift, Lane, Ahead);
            const float Yaw = FMath::RadiansToDegrees(FMath::Atan2(Ahead.Y, Ahead.X));
            const FVector G = RoadAt(Lane, Streets.Bridge(Spot));
            // auto nesmí přistát na hráči ani o patro jinde (most nad hlavou)
            if (FVector::Dist2D(Me, G) < 420.0 || FMath::Abs(G.Z - Me.Z) > 500.0 + 0.1 * FVector::Dist2D(Me, G))
            {
                continue;
            }
            if (!GetWorld()->OverlapBlockingTestByChannel(G + FVector(0, 0, 140), FRotator(0, Yaw, 0).Quaternion(),
                                                          ECC_Pawn, FCollisionShape::MakeBox(FVector(230, 100, 60)), Q))
            {
                Car->Place(G, Yaw);
                const int32 Meters = FMath::RoundToInt(FVector::Dist2D(Me, G) / 100.0);
                Toast(Meters < 6 ? TEXT("Auto je přistavené. E = nastoupit.")
                                 : *FString::Printf(TEXT("Auto čeká na silnici %d m od tebe. E u auta = nastoupit."), Meters));
                return;
            }
        }
    }
    FVector2D Road, Dir;
    if (City && City->NearestRoad(FVector2D(Me), 8000.0, Road, Dir))
    {
        if (FVector2D::DotProduct(Dir, FVector2D(FRotator(0, Look, 0).Vector())) < 0.0)
        {
            Dir = -Dir;
        }
        const float Yaw = FMath::RadiansToDegrees(FMath::Atan2(Dir.Y, Dir.X));
        const FVector2D Lane = Road + FVector2D(-Dir.Y, Dir.X) * 160.0;
        for (const double Shift : {0.0, 700.0, -700.0, 1500.0, -1500.0})
        {
            FVector G;
            GroundAt(Lane + Dir * Shift, G);
            if (FVector::Dist2D(Me, G) < 420.0) // auto nesmí přistát na hráči
            {
                continue;
            }
            if (!GetWorld()->OverlapBlockingTestByChannel(G + FVector(0, 0, 140), FRotator(0, Yaw, 0).Quaternion(),
                                                          ECC_Pawn, FCollisionShape::MakeBox(FVector(230, 100, 60)), Q))
            {
                Car->Place(G, Yaw);
                const int32 Meters = FMath::RoundToInt(FVector::Dist2D(Me, G) / 100.0);
                Toast(Meters < 6 ? TEXT("Auto je přistavené. E = nastoupit.")
                                 : *FString::Printf(TEXT("Auto čeká na silnici %d m od tebe. E u auta = nastoupit."), Meters));
                return;
            }
        }
    }
    for (int32 Try = 0; Try < 12; ++Try)
    {
        const float Angle = Look + 90.f + Try * 30.f;
        const FVector At = Me + FRotator(0, Angle, 0).Vector() * (330.f + 40.f * (Try / 4));
        FVector G;
        GroundAt(FVector2D(At), G);
        const bool bBlocked = GetWorld()->OverlapBlockingTestByChannel(G + FVector(0, 0, 140), FRotator(0, Look, 0).Quaternion(),
                                                                       ECC_Pawn, FCollisionShape::MakeBox(FVector(230, 110, 60)), Q);
        if (!bBlocked)
        {
            Car->Place(G, Look);
            Toast(TEXT("Auto je přistavené. E = nastoupit."));
            return;
        }
    }
    Toast(TEXT("Tady není pro auto místo, popojdi na ulici."));
}

void ATVAPlayerController::FastTravel(const FVector2D& Pos)
{
    float Z;
    if (!City->HeightAt(Pos, Z))
    {
        Toast(TEXT("Tam mapa nevede."));
        return;
    }
    if (!Hero)
    {
        return;
    }
    RideTrip = -1;
    if (Car)
    {
        Car->Destroy();
        Car = nullptr;
    }
    Show(ETVAScreen::Play);
    SpawnPlayer(Pos, FVector2D(1, 0));
    SpawnClient();
}

FString ATVAPlayerController::ExportResults()
{
    const FString File = FString::Printf(TEXT("vysledky_%s.csv"), *FDateTime::Now().ToString(TEXT("%Y-%m-%d_%H-%M")));
    auto Cell = [](FString S)
    {
        S.ReplaceInline(TEXT("\""), TEXT("\"\""));
        // ať Excel buňku nevykoná jako vzorec
        if (S.StartsWith(TEXT("=")) || S.StartsWith(TEXT("+")) || S.StartsWith(TEXT("-")) || S.StartsWith(TEXT("@")))
        {
            S = TEXT("'") + S;
        }
        return TEXT("\"") + S + TEXT("\"");
    };
    FString Out = TEXT("Žák;Datum a čas;Kapitola;Otázka;Zadání;Odpověď;Správně\r\n");
    for (const FTVAAnswer& A : GI->Save->Log)
    {
        Out += Cell(GI->Save->PlayerName) + TEXT(";") + Cell(A.Time) + TEXT(";") + Cell(A.Chapter) + TEXT(";") +
               Cell(A.Question) + TEXT(";") + Cell(A.Text) + TEXT(";") + Cell(A.Chosen) + TEXT(";") +
               (A.bCorrect ? TEXT("ano") : TEXT("ne")) + TEXT("\r\n");
    }
    // Dokumenty; když je Windows chrání před zápisem (řízený přístup ke složkám), uloží se vedle uložených her
    for (const FString& Dir : {FString(FPlatformProcess::UserDir()) / TEXT("TechnikVAkci"), FPaths::ProjectSavedDir() / TEXT("Vysledky")})
    {
        IFileManager::Get().MakeDirectory(*Dir, true);
        const FString Path = Dir / File;
        if (FFileHelper::SaveStringToFile(Out, *Path, FFileHelper::EEncodingOptions::ForceUTF8))
        {
            return FPaths::ConvertRelativePathToFull(Path);
        }
    }
    return FString();
}

void ATVAPlayerController::ApplySettings()
{
    if (UGameUserSettings* S = GEngine ? GEngine->GetGameUserSettings() : nullptr)
    {
        S->SetOverallScalabilityLevel(FMath::Clamp(GI->Save->Quality + 1, 0, 3));
        S->ApplyNonResolutionSettings();
        if (!GetWorld()->IsPlayInEditor() && !FParse::Param(FCommandLine::Get(), TEXT("windowed")))
        {
            S->SetFullscreenMode(GI->Save->bFullscreen ? EWindowMode::WindowedFullscreen : EWindowMode::Windowed);
            if (!GI->Save->bFullscreen)
            {
                S->SetScreenResolution(FIntPoint(1600, 900));
            }
            S->ApplyResolutionSettings(false);
        }
    }
}

// ---------------------------------------------------------------- klávesy

void ATVAPlayerController::KeyInteract()
{
    if (Screen == ETVAScreen::Play) { Interact(); }
    else if (Screen == ETVAScreen::Dialog) { NextLine(); }
}

void ATVAPlayerController::KeyConfirm()
{
    if (Screen == ETVAScreen::Dialog) { NextLine(); }
    else if (Screen == ETVAScreen::Quiz) { QuizContinue(); }
    else if (Screen == ETVAScreen::Video) { SkipVideo(); }
    else if (Screen == ETVAScreen::Loading) { FinishLoading(); }
    else if (Screen == ETVAScreen::Play && Hero && GetPawn() == Hero && !IsRiding()) { Hero->Jump(); }
}

void ATVAPlayerController::KeyEscape()
{
    switch (Screen)
    {
    case ETVAScreen::Play: Show(ETVAScreen::Pause); break;
    case ETVAScreen::Pause: Show(ETVAScreen::Play); break;
    case ETVAScreen::Video: SkipVideo(); break;
    case ETVAScreen::Loading: SkipIntroFilm(); break;
    case ETVAScreen::Chapters: Show(ETVAScreen::Menu); break;
    case ETVAScreen::Settings:
    case ETVAScreen::Map:
    case ETVAScreen::Notebook:
    case ETVAScreen::Help:
    case ETVAScreen::Sources:
    case ETVAScreen::Results:
    case ETVAScreen::Shop: Back(); break;
    default: break; // dialog a otázku nelze přeskočit
    }
}

void ATVAPlayerController::KeyMap()
{
    if (Screen == ETVAScreen::Play) { Show(ETVAScreen::Map); }
    else if (Screen == ETVAScreen::Map) { Back(); }
}

void ATVAPlayerController::KeyNotebook()
{
    if (Screen == ETVAScreen::Play) { Show(ETVAScreen::Notebook); }
    else if (Screen == ETVAScreen::Notebook) { Back(); }
}

void ATVAPlayerController::KeyHelp()
{
    if (Screen == ETVAScreen::Play) { Show(ETVAScreen::Help); }
    else if (Screen == ETVAScreen::Help) { Back(); }
}

void ATVAPlayerController::KeyCar()
{
    SummonCar();
}

void ATVAPlayerController::KeyView()
{
    if (IsDriving() && Car->HasCab())
    {
        Car->SetCab(!Car->InCab());
        CarYaw = Car->GetActorRotation().Yaw;
        SetControlRotation(FRotator(Car->InCab() ? -8.f : -12.f, CarYaw, 0));
    }
}

void ATVAPlayerController::KeyViewNow()
{
    if (IsDriving() && Car->HasCab())
    {
        Car->SetCab(!Car->InCab());
        CarYaw = Car->GetActorRotation().Yaw;
        SetControlRotation(FRotator(Car->InCab() ? -8.f : -12.f, CarYaw, 0));
    }
}

// ---------------------------------------------------------------- tick

void ATVAPlayerController::MenuCamera(float DeltaSeconds)
{
    OrbitAngle += DeltaSeconds * 0.035f;
    const FTVADistrict* D = GI->City.FindDistrict(TEXT("Slatina"));
    FVector2D C = D ? D->Center : FVector2D(454500, 314000);
    float Z = 25000.f;
    City->HeightAt(C, Z);
    const FVector Target3(C.X, C.Y, Z);
    const FVector At = Target3 + FVector(FMath::Cos(OrbitAngle) * 42000.f, FMath::Sin(OrbitAngle) * 42000.f, 17000.f);
    ViewCam->SetActorLocationAndRotation(At, (Target3 - At).Rotation());
}

void ATVAPlayerController::MovePlayer(float DeltaSeconds)
{
    auto Axis = [this](const FKey& Plus, const FKey& Alt, const FKey& Minus, const FKey& AltMinus)
    {
        return (IsInputKeyDown(Plus) || IsInputKeyDown(Alt) ? 1.f : 0.f) - (IsInputKeyDown(Minus) || IsInputKeyDown(AltMinus) ? 1.f : 0.f);
    };
    float Fwd = Axis(EKeys::W, EKeys::Up, EKeys::S, EKeys::Down);
    float Right = Axis(EKeys::D, EKeys::Right, EKeys::A, EKeys::Left);
    const float LX = GetInputAnalogKeyState(EKeys::Gamepad_LeftX), LY = GetInputAnalogKeyState(EKeys::Gamepad_LeftY);
    const float RX = GetInputAnalogKeyState(EKeys::Gamepad_RightX), RY = GetInputAnalogKeyState(EKeys::Gamepad_RightY);
    if (FMath::Abs(LX) > 0.2f) { Right = LX; }
    if (FMath::Abs(LY) > 0.2f) { Fwd = LY; }
    if (FMath::Abs(RX) > 0.2f) { AddYawInput(RX * DeltaSeconds * 60.f); LastLook = GetWorld()->GetTimeSeconds(); }
    if (FMath::Abs(RY) > 0.2f) { AddPitchInput(-RY * DeltaSeconds * 40.f); LastLook = GetWorld()->GetTimeSeconds(); }

    // kamera se sama stáčí za směrem pohybu; myš má přednost a 2 s po ní se nic neděje
    const bool bFollow = GetWorld()->GetTimeSeconds() - LastLook > 2.f && CameraSet().bAuto;
    auto Follow = [this, DeltaSeconds](float Yaw, float Pitch, float Rate)
    {
        SetControlRotation(FMath::RInterpTo(GetControlRotation(), FRotator(Pitch, Yaw, 0), DeltaSeconds, Rate));
    };

    if (IsDriving())
    {
        Car->Drive(Fwd, Right, IsInputKeyDown(EKeys::SpaceBar));
        const float Yaw = Car->GetActorRotation().Yaw;
        if (Car->InCab())
        {
            // hlava se točí spolu s autem, rozhlédnout se dá myší
            FRotator Look = GetControlRotation();
            Look.Yaw += FMath::FindDeltaAngleDegrees(CarYaw, Yaw);
            SetControlRotation(Look);
        }
        CarYaw = Yaw;
        if (bFollow && Car->SpeedKmh() > 4.f)
        {
            Follow(Yaw, Car->InCab() ? -8.f + CameraSet().Tilt : -12.f, Car->InCab() ? 2.f : 3.f);
        }
        return;
    }
    if (Hero && IsRiding() && Transit->IsDriven())
    {
        Transit->Drive(Fwd, Right, IsInputKeyDown(EKeys::SpaceBar), GameSeconds, DeltaSeconds);
        if (!Transit->Driving().Notice.IsEmpty())
        {
            Toast(Transit->Driving().Notice, 4.f);
            Transit->ClearNotice();
        }
        FVector Pos;
        float Yaw;
        int32 Dwell, Next;
        if (bFollow && Transit->State(RideTrip, GameSeconds, Pos, Yaw, Dwell, Next))
        {
            Follow(Yaw, -14.f, 2.5f);
        }
        return;
    }
    if (Hero && IsRiding())
    {
        FVector Pos;
        float Yaw;
        int32 Dwell, Next;
        if (bFollow && Transit->State(RideTrip, GameSeconds, Pos, Yaw, Dwell, Next) && Dwell < 0)
        {
            Follow(Yaw, GetControlRotation().Pitch, 1.5f);
        }
        return;
    }
    if (!Hero)
    {
        return;
    }
    // při chůzi vpřed (i šikmo) se kamera pomalu dorovná do směru chůze
    if (bFollow && Fwd > 0.1f && Hero->GetVelocity().SizeSquared2D() > FMath::Square(60.f))
    {
        Follow(Hero->GetVelocity().Rotation().Yaw, GetControlRotation().Pitch, 1.2f);
    }
    Hero->SetRunning(IsInputKeyDown(EKeys::LeftShift) || IsInputKeyDown(EKeys::RightShift) || IsInputKeyDown(EKeys::Gamepad_LeftShoulder));
    const FRotator Yaw(0, GetControlRotation().Yaw, 0);
    Hero->AddMovementInput(Yaw.Vector(), Fwd);
    Hero->AddMovementInput(FRotationMatrix(Yaw).GetUnitAxis(EAxis::Y), Right);
}

bool ATVAPlayerController::NavGoal(FVector2D& Out) const
{
    if (bHasTarget)
    {
        Out = Target;
        return true;
    }
    FVector Spot;
    if (MissionSpot(Spot))
    {
        Out = FVector2D(Spot);
        return true;
    }
    return false;
}

/** Kolik chodců: v centru hodně, na okraji méně; na nízkých detailech polovina. */
int32 ATVAPlayerController::CrowdLimit() const
{
    const FTVADistrict* D = GI->City.DistrictAt(FVector2D(PlayerPos()));
    const FString Name = D ? D->Name : FString();
    int32 N = 30;
    if (Name.Contains(TEXT("střed")))
    {
        N = 70;
    }
    else
    {
        for (const TCHAR* Busy : {TEXT("sever"), TEXT("Židenice"), TEXT("Královo Pole"), TEXT("Žabovřesky"), TEXT("Bohunice"), TEXT("Líšeň"), TEXT("Bystrc"), TEXT("Starý Lískovec")})
        {
            if (Name.Contains(Busy)) { N = 48; }
        }
    }
    return GI->Save->Quality <= 0 ? N / 2 : N;
}

float ATVAPlayerController::CarKmh() const
{
    return Car ? Car->SpeedKmh() : 0.f;
}

void ATVAPlayerController::UpdateRoute()
{
    // při řízení MHD vede navigace po trati linky
    if (Transit && Transit->IsDriven())
    {
        Transit->DrivenPath(NavRoute);
        NavMeters = 0.0;
        for (int32 I = 1; I < NavRoute.Num(); ++I)
        {
            NavMeters += FVector2D::Distance(NavRoute[I - 1], NavRoute[I]) / 100.0;
        }
        NavFor = FVector2D::ZeroVector;
        bNavCar = true;
        return;
    }
    FVector2D Goal;
    const FVector2D Me(PlayerPos());
    if (!Roads.Loaded() || !NavGoal(Goal) || IsRiding() || ChapterIndex < 0)
    {
        NavRoute.Reset();
        NavMeters = 0.0;
        NavFor = FVector2D::ZeroVector;
        return;
    }
    if (bHasTarget && FVector2D::Distance(Me, Target) < 2000.0)
    {
        bHasTarget = false;
        Toast(TEXT("Jsi v cíli."), 3.f);
        return;
    }
    const bool bCar = IsDriving();
    // odříznout ujetou část; když hráč sjede z trasy, spočítat znovu
    int32 Best = -1;
    double BestDist = 4000.0;
    FVector2D BestPoint = Me;
    for (int32 I = 1; I < NavRoute.Num(); ++I)
    {
        const FVector2D Q = FMath::ClosestPointOnSegment2D(Me, NavRoute[I - 1], NavRoute[I]);
        const double D = FVector2D::Distance(Me, Q);
        if (D < BestDist)
        {
            BestDist = D;
            Best = I;
            BestPoint = Q;
        }
    }
    const float Now = GetWorld()->GetTimeSeconds();
    if (Best < 0 || bCar != bNavCar || FVector2D::Distance(Goal, NavFor) > 500.0)
    {
        if (Now < NavRetry && bCar == bNavCar && FVector2D::Distance(Goal, NavFor) <= 500.0)
        {
            return;
        }
        NavRetry = Now + 1.5f;
        NavFor = Goal;
        bNavCar = bCar;
        const bool bFound = bCar && Streets.Loaded() && Car
                                ? Streets.Route(Me, FVector2D(Car->GetActorForwardVector()).GetSafeNormal(), Goal, NavRoute)
                                : Roads.Route(Me, Goal, bCar, NavRoute);
        if (!bFound)
        {
            NavRoute = {Me, Goal};
        }
    }
    else
    {
        NavRoute.RemoveAt(0, Best);
        NavRoute.Insert(BestPoint, 0);
    }
    NavMeters = 0.0;
    for (int32 I = 1; I < NavRoute.Num(); ++I)
    {
        NavMeters += FVector2D::Distance(NavRoute[I - 1], NavRoute[I]) / 100.0;
    }
}

FString ATVAPlayerController::NavText() const
{
    if (NavRoute.Num() < 2)
    {
        return FString();
    }
    const FString Far = NavMeters >= 1000 ? FString::Printf(TEXT("%.1f km"), NavMeters / 1000.0)
                                          : FString::Printf(TEXT("%.0f m"), NavMeters);
    // chůze 5 km/h, auto po městě 30 km/h
    const int32 Minutes = FMath::Max(1, FMath::RoundToInt(NavMeters / (bNavCar ? 500.0 : 83.0)));
    return FString::Printf(TEXT("%s · asi %d min %s"), *Far, Minutes, bNavCar ? TEXT("jízdy") : TEXT("pěšky"));
}

void ATVAPlayerController::SetTargetAt(const FVector2D& World, double Snap)
{
    Target = World;
    bHasTarget = true;
    TargetName.Reset();
    FVector Spot;
    if (MissionSpot(Spot) && FVector2D::Distance(World, FVector2D(Spot)) < Snap)
    {
        Target = FVector2D(Spot);
        TargetName = TEXT("zakázka");
        return;
    }
    double Best = Snap;
    for (const FVector2D& P : Roads.GetParking())
    {
        const double D = FVector2D::Distance(World, P);
        if (D < Best)
        {
            Best = D;
            Target = P;
            TargetName = TEXT("parkoviště");
        }
    }
    if (Transit)
    {
        for (const FTVAStop& S : Transit->GetStops())
        {
            const double D = FVector2D::Distance(World, S.Pos);
            if (D < Best)
            {
                Best = D;
                Target = S.Pos;
                TargetName = TEXT("zastávka ") + S.Name;
            }
        }
    }
    if (TargetName.IsEmpty())
    {
        const FString Street = City ? City->StreetAt(World) : FString();
        const FTVADistrict* D = GI->City.DistrictAt(World);
        TargetName = !Street.IsEmpty() ? Street : (D ? D->Name : FString(TEXT("vybrané místo")));
    }
}

void ATVAPlayerController::UpdateHud(float DeltaSeconds)
{
    ToastLeft -= DeltaSeconds;
    HudTimer -= DeltaSeconds;
    if (HudTimer > 0.f)
    {
        return;
    }
    HudTimer = 0.2f;
    UpdateRoute();
    const FVector Me = PlayerPos();
    const FVector2D Me2(Me);
    const FString Street = City->StreetAt(Me2);
    const FTVADistrict* D = GI->City.DistrictAt(Me2);
    Place = Street + (D ? (Street.IsEmpty() ? TEXT("") : TEXT(" · ")) + D->Name : FString());

    Objective.Reset();
    const FTVAChapter* C = Chapter();
    const int32 M = NextMission();
    if (C && C->Missions.IsValidIndex(M))
    {
        const FTVAMission& Mi = C->Missions[M];
        const int32 Meters = Spots.IsValidIndex(M) ? (int32)(FVector::Dist2D(Me, Spots[M]) / 100.f) : 0;
        Objective = FString::Printf(TEXT("Zakázka %d/%d: %s\n%s, %s · %d m"), M + 1, C->Missions.Num(), *Mi.Name, *Mi.Client,
                                    *Mi.Street, Meters);
    }
    else if (C)
    {
        Objective = C->bReady ? TEXT("Kapitola dokončena. Volná jízda po městě.") : TEXT("Volná prohlídka městské části.");
    }

    Prompt.Reset();
    DepartureText.Reset();
    if (IsRiding())
    {
        FVector Pos;
        float Yaw;
        int32 Dwell, Next;
        if (Transit->IsDriven())
        {
            Prompt = Transit->DriveStatus(GameSeconds);
        }
        else if (Transit->State(RideTrip, GameSeconds, Pos, Yaw, Dwell, Next))
        {
            const FString Keys = !bInside ? (Dwell >= 0 ? TEXT("E vystoupit · F řídit") : TEXT("F řídit"))
                                 : Walker.Seat >= 0 ? TEXT("E vstát")
                                 : Transit->AtCab(RideTrip, Walker) ? TEXT("F řídit · E sednout")
                                 : Dwell >= 0 ? TEXT("E vystoupit u dveří nebo sednout") : TEXT("E sednout");
            Prompt = Dwell >= 0 ? FString::Printf(TEXT("Zastávka %s — %s"), *Transit->StopName(RideTrip, Dwell), *Keys)
                                : FString::Printf(TEXT("Příští zastávka: %s · %s"), *Transit->StopName(RideTrip, Next), *Keys);
        }
        return;
    }
    if (IsDriving())
    {
        FTVASpot Spot;
        SpeedLimit = Streets.Nearest(Me2, FVector2D(Car->GetActorForwardVector()).GetSafeNormal(), 1500.0, false, Spot) ? Streets.Limit(Spot) : 0;
        Prompt = TEXT("E — vystoupit");
        return;
    }
    if (!Hero)
    {
        return;
    }
    if (Client && FVector::Dist2D(Me, Client->GetActorLocation()) < 380.f && M >= 0)
    {
        Prompt = TEXT("E — promluvit se zákazníkem");
    }
    else if (const int32 Trip = Transit->Boardable(Me); Trip >= 0)
    {
        Prompt = TEXT("E — nastoupit · F — řídit: ") + Transit->TripLabel(Trip);
    }
    else if (Car && FVector::Dist2D(Me, Car->GetActorLocation()) < 420.f)
    {
        Prompt = TEXT("E — nastoupit do auta");
    }
    const int32 Stop = Transit->NearestStop(Me2, 2500.0);
    if (Stop >= 0)
    {
        const FString Board = Transit->Departures(Stop, GameSeconds, 5);
        if (!Board.IsEmpty())
        {
            DepartureText = Transit->GetStops()[Stop].Name + TEXT("\n") + Board;
        }
    }
}

void ATVAPlayerController::PlayerTick(float DeltaSeconds)
{
    Super::PlayerTick(DeltaSeconds);
    if (Screen == ETVAScreen::Play || Screen == ETVAScreen::Settings)
    {
        TickCamera();
    }
    if (!GI || !City)
    {
        return;
    }
    GameSeconds += DeltaSeconds;
    if (GameSeconds >= 86400.f)
    {
        GameSeconds -= 86400.f;
    }

    if (!Hero)
    {
        if (CheckMode.IsEmpty()) { MenuCamera(DeltaSeconds); }
    }
    else if (Screen == ETVAScreen::Play)
    {
        MovePlayer(DeltaSeconds);
    }
    else if (Screen == ETVAScreen::Loading)
    {
        TickLoading(DeltaSeconds);
    }

    if (Hero && IsRiding())
    {
        FVector Pos;
        float Yaw;
        int32 Dwell, Next;
        if (Transit->State(RideTrip, GameSeconds, Pos, Yaw, Dwell, Next))
        {
            if (!bInside)
            {
                Hero->SetActorLocation(Pos + FVector(0, 0, 250.f), false, nullptr, ETeleportType::TeleportPhysics);
            }
        }
        else
        {
            Toast(TEXT("Konečná. Vystup prosím."));
            LeaveVehicle();
        }
    }
    else if (Hero && IsDriving())
    {
        Hero->SetActorLocation(Car->GetActorLocation() + FVector(0, 0, 250.f), false, nullptr, ETeleportType::TeleportPhysics);
    }
    // propad pod terén (dlaždice ještě neměla kolize): vrátit na povrch
    if (Hero && GetPawn() == Hero && !IsRiding())
    {
        const FVector P = Hero->GetActorLocation();
        float Z;
        if (City->HeightAt(FVector2D(P), Z) && P.Z < Z - 250.f)
        {
            Hero->SetActorLocation(FVector(P.X, P.Y, Z + 150.f), false, nullptr, ETeleportType::TeleportPhysics);
            Hero->GetCharacterMovement()->StopMovementImmediately();
        }
    }

    if (Transit->IsDriven() && (!Hero || !IsRiding()))
    {
        Transit->Release(GameSeconds); // hráč z vozu odešel jinudy (mapa, menu, nová kapitola)
    }
    { FTVAPerfScope Perf(FTVAPerf::Transit); Transit->Update(GameSeconds, PlayerPos()); }
    { FTVAPerfScope Perf(FTVAPerf::Traffic); UpdateTraffic(DeltaSeconds); }
    UpdateInside(DeltaSeconds); // až po posunu vozu, ať se pohled netřese
    if (!Crowd && Transit->IsLoaded())
    {
        Crowd = GetWorld()->SpawnActor<ATVACrowd>();
        Crowd->Init(City, Transit, GI->Skins);
        Crowd->Roads = &Roads;
        Crowd->Streets = &Streets;
    }
    if (Crowd)
    {
        // chodci jen ve hře; v nabídce a mapě stojí, po odchodu do menu zmizí
        if (!Hero) { Crowd->Clear(); }
        else if (Screen == ETVAScreen::Play || Screen == ETVAScreen::Loading) { Crowd->Limit = CrowdLimit(); FTVAPerfScope Perf(FTVAPerf::Crowd); Crowd->Update(FMath::Min(DeltaSeconds, 0.05f), PlayerPos(), GI->Save->Skin, Client); }
    }
    if (!Sounds)
    {
        Sounds = GetWorld()->SpawnActor<ATVASound>();
        Sounds->Init();
    }
    // zvuky jen ve hře; během rozhovoru a otázky ztišené, v nabídce a mapě nic
    const bool bTalk = Screen == ETVAScreen::Dialog || Screen == ETVAScreen::Quiz;
    if (Hero && GI->Save->Volume > 0.f && (Screen == ETVAScreen::Play || bTalk))
    {
        FTVAPerfScope Perf(FTVAPerf::Sound);
        Sounds->Tick3D(FMath::Min(DeltaSeconds, 0.1f), this, bTalk ? 0.3f : 1.f);
    }
    else
    {
        Sounds->Silence(!Hero || Screen == ETVAScreen::Menu);
    }

    // jedoucí ani stojící vůz se nedá projít: chodce a auto odsune stranou
    if (Hero && !IsRiding())
    {
        FVector Out;
        if (IsDriving())
        {
            const FVector Ahead = Car->GetActorForwardVector() * 150.f;
            if (Transit->Push(Car->GetActorLocation() + Ahead, 90.f, Out) || Transit->Push(Car->GetActorLocation() - Ahead, 90.f, Out))
            {
                Car->Bump(Out);
            }
        }
        else if (Transit->Push(Hero->GetActorLocation(), 36.f, Out))
        {
            Hero->AddActorWorldOffset(Out, true);
        }
        if (IsDriving())
        {
            const FVector Ahead = Car->GetActorForwardVector() * 150.f;
            if (Traffic.Push(Car->GetActorLocation() + Ahead, 100.f, Out) || Traffic.Push(Car->GetActorLocation() - Ahead, 100.f, Out))
            {
                Car->Bump(Out);
            }
        }
        else if (Traffic.Push(Hero->GetActorLocation(), 36.f, Out))
        {
            Hero->AddActorWorldOffset(Out, true);
        }
    }

    if (Screen == ETVAScreen::Video)
    {
        VideoTime += DeltaSeconds;
        if (VideoTime > 1.5f && !Media->IsPlaying() && !Media->IsPreparing())
        {
            SkipVideo();
        }
    }
    if (Client && Hero)
    {
        // zákazník se otáčí za technikem, když je poblíž
        const FVector To = Hero->GetActorLocation() - Client->GetActorLocation();
        if (To.SizeSquared2D() < FMath::Square(1500.f))
        {
            Client->SetActorRotation(FMath::RInterpTo(Client->GetActorRotation(), FRotator(0, To.Rotation().Yaw, 0), DeltaSeconds, 5.f));
        }
    }
    if (Hero)
    {
        UpdateHud(DeltaSeconds);
    }
    if (bAutotest)
    {
        TickAutotest(DeltaSeconds);
    }
    if (!CheckMode.IsEmpty())
    {
        TickCheck(DeltaSeconds);
    }
}

// ---------------------------------------------------------------- automatický průchod

void ATVAPlayerController::TickAutotest(float DeltaSeconds)
{
    AutoWait -= DeltaSeconds;
    AutoFrames += 1;
    AutoTime += DeltaSeconds;
    if (AutoWait > 0.f)
    {
        return;
    }
    auto Shot = [this](const TCHAR* Name)
    {
        const FString Path = FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / (TEXT("Autotest") + TestSuffix()) / Name) + TEXT(".png");
        FScreenshotRequest::RequestScreenshot(Path, true, false);
        UE_LOG(LogTVA, Display, TEXT("AUTOTEST shot %s fps=%.1f screen=%d pos=%s place=%s"), Name,
               AutoTime > 0 ? AutoFrames / AutoTime : 0.f, (int32)Screen, *PlayerPos().ToCompactString(), *Place);
        AutoFrames = 0;
        AutoTime = 0.f;
    };
    auto Next = [this](float Wait)
    {
        ++AutoStep;
        AutoWait = Wait;
    };
    const int32 Ch = AutoChapter > 0 ? GI->Chapters.IndexOfByPredicate([this](const FTVAChapter& C) { return C.Order == AutoChapter; }) : 0;
    switch (AutoStep)
    {
    case 0: Next(12.f); break;
    case 1: Shot(TEXT("01_menu")); Next(1.f); break;
    case 2: Show(ETVAScreen::Chapters); Next(1.5f); break;
    case 3: Shot(TEXT("02_kapitoly")); Next(1.f); break;
    case 4: GI->Save->Coins = 7000; Show(ETVAScreen::Shop); Next(2.f); break;
    case 5: Shot(TEXT("03_obchod")); Next(1.f); break;
    case 6: Back(); StartChapter(Ch); Next(6.f); break;
    case 7: Shot(TEXT("04_uvod")); Next(1.f); break;
    case 8:
        if (Screen == ETVAScreen::Dialog) { NextLine(); AutoWait = 0.1f; }
        else { Next(3.f); }
        break;
    case 9:
        if (Hero)
        {
            const FBoxSphereBounds B = Hero->GetMesh()->Bounds;
            UE_LOG(LogTVA, Display, TEXT("AUTOTEST hero kost0=%s vyska=%.0f chodidla=%.0f (zem %.0f)"),
                   *Hero->GetMesh()->GetBoneName(0).ToString(), B.BoxExtent.Z * 2.f, B.Origin.Z - B.BoxExtent.Z,
                   Hero->GetActorLocation().Z - Hero->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
        }
        Shot(TEXT("05_hra"));
        Next(1.f);
        break;
    case 10:
        SetControlRotation(FRotator(-6.f, GetControlRotation().Yaw + 180.f, 0));
        Next(1.5f);
        break;
    case 11: Shot(TEXT("06_postava_zepredu")); Next(1.f); break;
    case 12:
    {
        FVector Spot;
        if (MissionSpot(Spot))
        {
            const FVector2D From = FVector2D(Spot) - FVector2D(260, 0);
            SpawnPlayer(From, FVector2D(1, 0));
            Next(4.f);
        }
        else
        {
            AutoStep = 20;
        }
        break;
    }
    case 13: Shot(TEXT("07_zakaznik")); Next(1.f); break;
    case 14:
        AutoMissions = 0;
        RunMission(NextMission());
        Next(1.f);
        break;
    case 15:
        // projde první dvě zakázky: odklikne dialogy a odpoví (poprvé schválně špatně)
        if (Screen == ETVAScreen::Dialog)
        {
            if (!bShotDialog) { bShotDialog = true; Shot(TEXT("08_dialog")); AutoWait = 1.f; break; }
            NextLine();
            AutoWait = 0.15f;
        }
        else if (Screen == ETVAScreen::Quiz)
        {
            if (!Quiz.Answered())
            {
                if (!bShotQuiz) { bShotQuiz = true; Shot(TEXT("09_otazka")); AutoWait = 1.f; break; }
                const int32 Right = Quiz.Order.IndexOfByKey(Quiz.Q.Correct);
                Choose(bShotAnswer ? Right : (Right + 1) % Quiz.Order.Num());
                AutoWait = 0.2f;
            }
            else
            {
                if (!bShotAnswer) { bShotAnswer = true; Shot(TEXT("10_vysvetleni")); AutoWait = 1.f; break; }
                QuizContinue();
                AutoWait = 0.15f;
            }
        }
        else
        {
            if (++AutoMissions < 2 && NextMission() >= 0)
            {
                RunMission(NextMission());
                AutoWait = 0.5f;
            }
            else
            {
                Next(2.f);
            }
        }
        break;
    case 16: Shot(TEXT("11_po_zakazkach")); Next(1.f); break;
    case 17: Show(ETVAScreen::Map); Next(1.5f); break;
    case 18: Shot(TEXT("12_mapa")); Next(1.f); break;
    case 19: Back(); Show(ETVAScreen::Notebook); Next(1.f); break;
    case 20: Shot(TEXT("13_zapisnik")); Next(1.f); break;
    case 21: Back(); SummonCar(); Next(1.5f); break;
    case 22: Shot(TEXT("14_auto")); Next(1.f); break;
    case 23:
        if (Car && Hero)
        {
            Hero->SetActorLocation(Car->GetActorLocation() + FVector(0, 0, 100) - Car->GetActorRightVector() * 200.f);
            Interact();
        }
        AutoDrive = 4.f;
        AutoStart = PlayerPos();
        Next(0.f);
        break;
    case 24:
        if (IsDriving() && AutoDrive > 0.f)
        {
            AutoDrive -= DeltaSeconds;
            Car->Drive(1.f, 0.f, false);
        }
        else
        {
            UE_LOG(LogTVA, Display, TEXT("AUTOTEST auto ujelo %.0f m, ridi=%d"), FVector::Dist2D(PlayerPos(), AutoStart) / 100.f, IsDriving() ? 1 : 0);
            Shot(TEXT("15_jizda"));
            Next(3.f);
        }
        break;
    case 25:
    {
        if (Car) { Car->Stop(); }
        if (IsDriving()) { Interact(); }
        // k nejbližší zastávce
        int32 Stop = Transit->NearestStop(FVector2D(PlayerPos()), 200000.0);
        // zkouška nečeká čtvrt hodiny: vezme nejbližší zastávku, odkud za chvíli něco jede
        double Best = 1e18;
        for (int32 I = 0; I < Transit->GetStops().Num(); ++I)
        {
            const double D = FVector2D::Distance(Transit->GetStops()[I].Pos, FVector2D(PlayerPos()));
            const float Wait = Transit->SecondsToDeparture(I, GameSeconds);
            if (D < 300000.0 && D < Best && Wait > 20.f && Wait < 170.f)
            {
                Best = D;
                Stop = I;
            }
        }
        if (Stop >= 0)
        {
            FastTravel(Transit->GetStops()[Stop].Pos + FVector2D(350, 350));
        }
        UE_LOG(LogTVA, Display, TEXT("AUTOTEST zastavka=%d doprava=%d"), Stop, Transit->IsLoaded() ? 1 : 0);
        Next(8.f);
        break;
    }
    case 26:
        Shot(TEXT("16_zastavka"));
        AutoDrive = 240.f;
        Next(1.f);
        break;
    case 27:
    {
        // počkat na spoj a svézt se
        AutoDrive -= DeltaSeconds + 1.f;
        const int32 Trip = Hero && !IsRiding() ? Transit->Boardable(Hero->GetActorLocation()) : -1;
        if (Trip >= 0)
        {
            Shot(TEXT("17_spoj"));
            Interact();
            Next(25.f);
        }
        else if (AutoDrive <= 0.f || !Transit->IsLoaded())
        {
            UE_LOG(LogTVA, Display, TEXT("AUTOTEST nepřijel žádný spoj"));
            AutoStep = 29;
        }
        else
        {
            AutoWait = 1.f;
        }
        break;
    }
    case 28: Shot(TEXT("18_jizda_mhd")); Next(1.f); break;
    case 29:
    {
        // v Shipping se UE_LOG vypustí i s argumenty, export se proto volá zvlášť
        const FString Csv = ExportResults();
        UE_LOG(LogTVA, Display, TEXT("AUTOTEST export=%s"), *Csv);
        Show(ETVAScreen::Results);
        Next(1.5f);
        break;
    }
    case 30: Shot(TEXT("19_vysledky")); Next(1.f); break;
    case 31: Back(); Show(ETVAScreen::Sources); Next(1.f); break;
    case 32: Shot(TEXT("20_zdroje")); Next(2.f); break;
    case 33:
        // zkouška přehrávání videa: v testu se jinak přeskakuje
        Back();
        bAutotest = false;
        PlayVideo(TEXT("alarm"), []() {});
        bAutotest = true;
        Next(3.f);
        break;
    case 34: Shot(TEXT("21_video")); Next(1.f); break;
    case 35: SkipVideo(); Next(1.f); break;
    default:
        UE_LOG(LogTVA, Display, TEXT("AUTOTEST hotovo, mince=%d splneno=%d"), GI->Save->Coins,
               Chapter() ? GI->DoneCount(*Chapter()) : 0);
        ConsoleCommand(TEXT("quit"));
        bAutotest = false;
        break;
    }
}
