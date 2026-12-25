#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "GameFramework/Pawn.h"
#include "TVAData.h"
#include "TVAPawns.generated.h"

class USpringArmComponent;
class UCameraComponent;
class UProceduralMeshComponent;
class UAnimSequence;
class USkeletalMeshComponent;

/** Načte skelet a animace skinu do komponenty a přehrává je podle jména. */
struct FTVABody
{
    FString Prefix;
    FString Current;
    float Lock = 0.f;

    void Apply(USkeletalMeshComponent* Mesh, const FTVASkin* Skin);
    void Play(USkeletalMeshComponent* Mesh, const FString& Name, bool bLoop = true);
};

UCLASS()
class ATVACharacter : public ACharacter
{
    GENERATED_BODY()
public:
    ATVACharacter();
    virtual void Tick(float DeltaSeconds) override;
    virtual void Landed(const FHitResult& Hit) override;

    void SetSkin(const FTVASkin* Skin);
    void SetRunning(bool bRun);
    void Gesture(const FString& Name, float Seconds);

    UPROPERTY(VisibleAnywhere) USpringArmComponent* Arm;
    UPROPERTY(VisibleAnywhere) UCameraComponent* View;

    FTVABody Body;

private:
    /** Nářadí do ruky podle animace (prázdné = schovat). */
    void SetTool(const FString& Anim);
    UPROPERTY() TArray<class UStaticMeshComponent*> Tools;
    FString ToolAnim;
    float LandTime = 0.f;
    float StillTime = 0.f; // jak dlouho hráč stojí: po chvíli vytáhne telefon
    bool bAir = false;
    float GestureTime = 0.f;
};

/** Zákazník na místě zakázky. */
UCLASS()
class ATVANpc : public AActor
{
    GENERATED_BODY()
public:
    ATVANpc();
    virtual void Tick(float DeltaSeconds) override;
    void SetSkin(const FTVASkin* Skin);
    void SetTalking(bool bTalking);
    /** Krátká reakce (přikývne, zavrtí hlavou, zatleská). */
    void React(const FString& Anim, float Seconds);

    UPROPERTY(VisibleAnywhere) USkeletalMeshComponent* Mesh;
    FTVABody Body;

private:
    bool bTalks = false;
    float Change = 0.f;
    float Reacting = 0.f;
};

/** Přivolávací auto technika. */
UCLASS()
class ATVACar : public APawn
{
    GENERATED_BODY()
public:
    ATVACar();
    virtual void Tick(float DeltaSeconds) override;
    void Drive(float Throttle, float Steer, bool bBrake);
    float SpeedKmh() const { return FMath::Abs(Speed) * 0.036f; }
    float Velocity() const { return Speed; } // cm/s, couvání záporně
    void Place(const FVector& Ground, float Yaw);
    void Stop() { Speed = 0.f; Throttle = 0.f; Steer = 0.f; SteerAngle = 0.f; VSpeed = 0.f; }
    /** Náraz do jedoucího vozu MHD: odsun a zpomalení. */
    void Bump(const FVector& Offset);
    /** Pohled z místa řidiče / zvenku. Jen s naimportovaným modelem s interiérem. */
    void SetCab(bool bOn);
    bool InCab() const { return bCab; }
    bool HasCab() const { return Shell != nullptr; }

    UPROPERTY(VisibleAnywhere) class UBoxComponent* Box;
    UPROPERTY(VisibleAnywhere) UProceduralMeshComponent* Body;
    UPROPERTY(VisibleAnywhere) USpringArmComponent* Arm;
    UPROPERTY(VisibleAnywhere) UCameraComponent* View;

private:
    void BuildBody();
    void BuildWheels();
    bool BuildModel();
    UPROPERTY() TArray<UProceduralMeshComponent*> Wheels;
    UPROPERTY() class UStaticMeshComponent* Shell = nullptr;
    UPROPERTY() TArray<class UStaticMeshComponent*> Rims;
    UPROPERTY() class UStaticMeshComponent* Helm = nullptr;   // volant
    UPROPERTY() class UStaticMeshComponent* Needle = nullptr; // ručička tachometru
    UPROPERTY() class UCameraComponent* Cab = nullptr;
    UPROPERTY() TArray<class UTextRenderComponent*> Signs;
    bool bCab = false;
    float SteerAngle = 0.f; // natočení předních kol ve stupních
    float Spin = 0.f;       // otočení kol v radiánech
    float VSpeed = 0.f;     // svislá rychlost při pádu
    float Lean = 0.f;
    float Dive = 0.f;
    float Speed = 0.f;
    float Throttle = 0.f;
    float Steer = 0.f;
    bool bBrake = false;
};
