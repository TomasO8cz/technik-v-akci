#pragma once

#include "CoreMinimal.h"
#include "TVAVehicle.h"
#include "Engine/GameInstance.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SaveGame.h"
#include "TVAData.h"
#include "TVARoads.h"
#include "TVADrive.h"
#include "TVATraffic.h"
#include "TVASigns.h"
#include "TVAGame.generated.h"

class ATVACity;
class ATVACharacter;
class ATVACar;
class ATVATransit;
class STVARoot;
class ACameraActor;
class UAnimSequence;

USTRUCT()
struct FTVAProgress
{
    GENERATED_BODY()
    UPROPERTY() TArray<FString> Done;
    UPROPERTY() int32 Correct = 0;
    UPROPERTY() int32 Wrong = 0;
    UPROPERTY() bool bIntroSeen = false;
    UPROPERTY() bool bFinished = false;
};

USTRUCT()
struct FTVAAnswer
{
    GENERATED_BODY()
    UPROPERTY() FString Time;
    UPROPERTY() FString Chapter;
    UPROPERTY() FString Question;
    UPROPERTY() FString Text;
    UPROPERTY() FString Chosen;
    UPROPERTY() bool bCorrect = false;
};

/** Nastavení kamery ve vozidle (zvlášť pro auto, šalinu, autobus a trolejbus). */
USTRUCT()
struct FTVACam
{
    GENERATED_BODY()
    UPROPERTY() float Dist = 1.f;      // násobek vzdálenosti za vozem
    UPROPERTY() float Height = 0.f;    // cm navíc
    UPROPERTY() float Tilt = 0.f;      // stupně
    UPROPERTY() float Fov = 0.f;       // stupně navíc
    UPROPERTY() float Sens = 1.f;      // násobek citlivosti myši
    UPROPERTY() bool bAuto = true;     // samočinné stáčení za vozem
    UPROPERTY() FVector Seat = FVector::ZeroVector;  // posun sedačky v kabině, cm
};

UCLASS()
class UTVASave : public USaveGame
{
    GENERATED_BODY()
public:
    UPROPERTY() int32 Coins = 0;
    UPROPERTY() TArray<FString> Owned;
    UPROPERTY() FString Skin;
    UPROPERTY() TMap<FString, FTVAProgress> Chapters;
    UPROPERTY() TArray<FTVAAnswer> Log;
    UPROPERTY() TArray<FString> SeenCards;   // výklad, který už žák slyšel
    UPROPERTY() bool bFilmSeen = false;      // úvodní scénu při načítání už viděl
    UPROPERTY() FString PlayerName;
    UPROPERTY() float Volume = 1.f;
    UPROPERTY() float Sensitivity = 1.f;
    UPROPERTY() TMap<FString, FTVACam> Cams;
    UPROPERTY() int32 Quality = 2;
    UPROPERTY() bool bVoice = true;
    UPROPERTY() bool bFullscreen = true;
};

UCLASS()
class UTVAGameInstance : public UGameInstance
{
    GENERATED_BODY()
public:
    virtual void Init() override;

    static UTVAGameInstance* Get(const UObject* Context);

    FTVACityMeta City;
    TArray<FTVAChapter> Chapters;
    TArray<FTVASkin> Skins;

    UPROPERTY() UTVASave* Save = nullptr;

    void Write();
    /** Zahodí postup (pro dalšího žáka), nastavení ponechá. */
    void ResetProgress();
    const FTVASkin* FindSkin(const FString& Id) const;
    const FTVASkin* CurrentSkin() const;
    bool Owns(const FTVASkin& S) const;
    bool Buy(const FTVASkin& S);
    FTVAProgress& Progress(const FString& ChapterId);
    int32 DoneCount(const FTVAChapter& C) const;
};

UCLASS()
class ATVAGameMode : public AGameModeBase
{
    GENERATED_BODY()
public:
    ATVAGameMode();
    virtual void StartPlay() override;
};

enum class ETVAScreen : uint8
{
    Play, Menu, Chapters, Shop, Settings, Results, Sources, Help, Pause, Map, Notebook, Dialog, Quiz, Video, Loading
};

struct FTVAQuiz
{
    FTVAQuestion Q;
    FString Title;
    TArray<int32> Order; // pořadí zobrazených možností (správná je v datech vždy první)
    int32 Chosen = -1;   // index v Order
    bool bCards = false; // po chybě: rozbalený výklad
    TFunction<void(bool)> Done;

    bool Answered() const { return Chosen >= 0; }
    bool Right() const { return Answered() && Order[Chosen] == Q.Correct; }
};

struct FTVADialog
{
    TArray<FTVALine> Lines;
    int32 Index = 0;
    TFunction<void()> Done;
};

UCLASS()
class ATVAPlayerController : public APlayerController
{
    GENERATED_BODY()
public:
    ATVAPlayerController();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void SetupInputComponent() override;

    /** Cestující uvnitř vozu: pohled z první osoby a chůze. */
    FTVAWalker Walker;
    bool bInside = false;
    float RideYaw = 0.f;
    void SetInside(bool bOn);
    void UpdateInside(float DeltaSeconds);
    virtual void PlayerTick(float DeltaSeconds) override;

    // obrazovky
    void Show(ETVAScreen S);
    void Back();
    ETVAScreen Screen = ETVAScreen::Menu;

    // hra
    void StartChapter(int32 Index);
    void ExitToMenu();
    void Say(const TArray<FTVALine>& Lines, TFunction<void()> Done);
    void NextLine();
    void Ask(const FTVAQuestion& Q, const FString& Title, TFunction<void(bool)> Done);
    void Choose(int32 Shown);
    void QuizContinue();
    void Practice();
    void Interact();
    void SummonCar();
    void FastTravel(const FVector2D& Pos);
    void Toast(const FString& Text, float Seconds = 4.f);
    void ApplySkin();
    void ApplySettings();
    FString ExportResults();
    void PlayVoice(const FString& Key);
    void StopVoice();
    void SkipVideo();

    const FTVAChapter* Chapter() const;
    int32 NextMission() const; // -1 = vše splněno / žádná kapitola
    bool MissionSpot(FVector& Out) const;
    FVector PlayerPos() const;
    float PlayerYaw() const;
    ATVACity* GetCity() const { return City; }
    ATVATransit* GetTransit() const { return Transit; }
    UTVAGameInstance* Game() const { return GI; }
    bool IsDriving() const;
    bool IsRiding() const;
    int32 Riding() const { return RideTrip; } // spoj, ve kterém hráč sedí, jinak -1
    int32 CrowdLimit() const;
    float Clock() const { return GameSeconds; } // sekundy od půlnoci
    FString ClockText() const;
    UObject* GetVideoMaterial() const { return VideoMaterial; }

    FTVAQuiz Quiz;
    FTVADialog Dialog;
    int32 ChapterIndex = -1;
    FString Prompt;
    FString Objective;
    FString Place;
    FString DepartureText;
    FString ToastText;
    float ToastLeft = 0.f;
    float MapZoom = 1.f;
    FVector2D MapCenter = FVector2D::ZeroVector;
    bool bHasTarget = false;
    FVector2D Target = FVector2D::ZeroVector;
    TArray<FVector> Spots; // místa zakázek aktuální kapitoly

    // navigace
    FTVARoads Roads;
    FTVADrive Streets;        // síť pro auta: jednosměrky, pruhy, povolená rychlost
    FTVATraffic Traffic;      // auta v provozu
    FTVASigns Signs;          // značky a semafory
    int32 SpeedLimit = 0;     // povolená rychlost tam, kde auto právě je
    float CarKmh() const;
    bool DrivingCar() const { return IsDriving(); }

    // načítací obrazovka: hraje se, až je okolí celé načtené
    void UpdateTraffic(float DeltaSeconds);
    bool bTrafficTried = false;
    void BeginLoading(TFunction<void()> Then);
    void TickLoading(float DeltaSeconds);
    void PreloadModels();
    bool ModelsLoaded() const;
    float LoadingSmooth = 0.f;
    void BeginChapter();
    float LoadingShown = 0.f; // 0 až 1
    float LoadingTime = 0.f, LoadingStill = 0.f, LoadingYaw = 0.f;
    int32 LoadingTotal = 1;
    TFunction<void()> AfterLoading;

    // filmové scény: úvod při načítání a úvody kapitol
    static bool HasFilm(const FString& Name);
    void ShowIntroFilm();              // z hlavní nabídky
    FString Subtitle() const;          // titulek, který patří k téhle chvíli filmu
    bool bLoadFilm = false;            // při načítání běží video
    bool bIntroFilm = false;           // a je to celá úvodní scéna, ne jen smyčka
    bool bLoadReady = false;           // město je načtené, čeká se na scénu nebo tlačítko Hrát
    void SkipIntroFilm();
    void FinishLoading();
    bool OpenMovie(const FString& Name, bool bLoop);
    void CloseMovie();
    TArray<FTVASubtitle> Subtitles;
    TArray<FVector2D> NavRoute; // od hráče k cíli
    double NavMeters = 0.0;
    bool bNavCar = false;
    FString TargetName;
    bool NavGoal(FVector2D& Out) const;
    FString NavText() const;
    void SetTargetAt(const FVector2D& World, double Snap);

private:
    void LeaveVehicle();
    int32 RideTrip = -1;
    int32 AutoMissions = 0;
    float AutoDrive = 0.f;
    float AutoTime = 0.f;
    int32 AutoFrames = 0;
    FVector AutoStart = FVector::ZeroVector;
    bool bShotDialog = false;
    bool bShotQuiz = false;
    bool bShotAnswer = false;
    void KeyInteract();
    void KeyConfirm();
    void KeyEscape();
    void KeyMap();
    void KeyNotebook();
    void KeyHelp();
    void KeyCar();
    void KeyView();
    // ---- kamera ve vozidle (TVACamera.cpp)
public:
    FString CameraKind() const;        // "auto", "šalina", "autobus", "trolejbus"; prázdné, když neřídí
    FTVACam CameraSet() const;
    void ToggleCab() { KeyViewNow(); }
private:
    void KeyViewNow();
    void TickCamera();
    bool bCamApplied = false;
    float CamTilt = 0.f;               // náklon už přičtený k pohledu z kabiny
    float CarYaw = 0.f; // natočení auta v minulém snímku (pohled řidiče jede s autem)
    void KeyTakeOver();
    void KeyReturn();
    void KeyEmote();
    UPROPERTY() class ATVACrowd* Crowd = nullptr;
    UPROPERTY() class ATVASound* Sounds = nullptr;
    void BoardTrip(int32 Trip);
    float LastLook = 0.f; // kdy se naposledy hýbalo myší (kamera se pak sama nestáčí)
    void Key1() { Choose(0); }
    void Key2() { Choose(1); }
    void Key3() { Choose(2); }
    void Key4() { Choose(3); }
    void TurnMouse(float V);
    void LookMouse(float V);
    void Zoom(float V);

    void MovePlayer(float DeltaSeconds);
    void UpdateHud(float DeltaSeconds);
    void UpdateRoute();
    FVector2D NavFor = FVector2D::ZeroVector;
    float NavRetry = 0.f;
    void MenuCamera(float DeltaSeconds);
    void SpawnPlayer(const FVector2D& At, const FVector2D& Dir);
    void BuildSpots();
    FVector StandAt(const FVector2D& At) const; // povrch přesně v daném bodě
    void SpawnClient();
    void RunMission(int32 M);
    void RunStep(int32 M, int32 S);
    void AskStep(int32 M, int32 S);
    void FinishMission(int32 M);
    void FinishChapter();
    const FTVAQuestion* PickQuestion(const FString& Topic);
    void PlayVideo(const FString& Name, TFunction<void()> Done);
    void TickAutotest(float DeltaSeconds);
    void TickCheck(float DeltaSeconds); // TVACheck.cpp
    void TickPerf(float DeltaSeconds);
    bool GroundAt(const FVector2D& P, FVector& Out) const;
    /** Povrch vozovky: na mostě nejvyšší plocha nad terénem, jinak u země. */
    FVector RoadAt(const FVector2D& P, bool bBridge) const;
    FVector FreeSpot(const FVector2D& At, float Clearance) const;

    UPROPERTY() UTVAGameInstance* GI = nullptr;
    UPROPERTY() ATVACity* City = nullptr;
    UPROPERTY() ATVATransit* Transit = nullptr;
    UPROPERTY() ATVACharacter* Hero = nullptr;
    UPROPERTY() ATVACar* Car = nullptr;
    UPROPERTY() ACameraActor* ViewCam = nullptr;
    UPROPERTY() AActor* Client = nullptr;
    UPROPERTY() class UMediaPlayer* Media = nullptr;
    UPROPERTY() class UMediaTexture* MediaTexture = nullptr;
    UPROPERTY() class UMaterialInstanceDynamic* VideoMaterial = nullptr;
    UPROPERTY() class UMediaSoundComponent* MediaSound = nullptr;
    UPROPERTY() class UAudioComponent* Voice = nullptr;

    TSharedPtr<STVARoot> Root;
    TFunction<void()> VideoDone;
    float VideoTime = 0.f;
    ETVAScreen ScreenBeforeOverlay = ETVAScreen::Play;
    TSet<FString> Asked;
    float GameSeconds = 8 * 3600.f;
    float OrbitAngle = 0.f;
    float HudTimer = 0.f;

    // automatický průchod hrou (parametr -TVAAutotest)
    bool bAutotest = false;
    int32 AutoStep = 0;
    float AutoWait = 0.f;
    int32 AutoChapter = 0;
    FString CheckMode; // -TVACheck=vozy|fps|zvuk
};
