#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TVAPawns.h"
#include "TVACrowd.generated.h"

class ATVACity;
class ATVATransit;
class UCapsuleComponent;

/** Jeden chodec: jde po chodníku, čeká na zastávce nebo nastupuje do vozu. */
UCLASS()
class ATVAWalker : public AActor
{
    GENERATED_BODY()
public:
    ATVAWalker();

    UPROPERTY(VisibleAnywhere) USkeletalMeshComponent* Mesh;
    UPROPERTY(VisibleAnywhere) UCapsuleComponent* Solid;
    FTVABody Body;

    enum class EState : uint8 { Walking, Waiting, Boarding };
    EState State = EState::Walking;
    FVector2D Dir = FVector2D(1, 0);
    FVector2D Door = FVector2D::ZeroVector; // kam jde, když nastupuje
    float Speed = 130.f;
    FString Gait = TEXT("Walk"); // styl chůze
    float Stride = 160.f;        // rychlost, pro kterou je animace udělaná
    float Side = 1.f;   // strana ulice
    float Think = 0.f;  // za kdy se znovu rozhlédne
    float Left = 0.f;   // jak dlouho ještě nastupuje, než to vzdá
    int32 Stop = -1;    // zastávka, na které čeká
};

/** Chodci kolem hráče: oživují ulice a zastávky. */
UCLASS()
class ATVACrowd : public AActor
{
    GENERATED_BODY()
public:
    void Init(ATVACity* InCity, ATVATransit* InTransit, const TArray<FTVASkin>& InSkins);
    void Update(float DeltaSeconds, const FVector& Player, const FString& PlayerSkin, const AActor* Keep);
    /** Řidič otevřel dveře v zastávce: cestující vystoupí. */
    void Alight(const FVector2D& Door, const FVector2D& Away, int32 Count);
    void Clear();
    int32 Num() const { return Walkers.Num(); }
    int32 Boarded() const { return BoardedCount; }
    const class FTVARoads* Roads = nullptr;
    const class FTVADrive* Streets = nullptr; // skutečné šířky vozovek
    int32 Limit = 30; // kolik chodců nanejvýš (podle městské části)

private:
    ATVAWalker* Spawn(const FVector& Ground, float Yaw);
    bool Ground(const FVector2D& At, FVector& Out) const;
    void Move(ATVAWalker& W, float DeltaSeconds, const FVector& Player);
    void Face(ATVAWalker& W);
    void Stand(ATVAWalker& W);
    FVector2D OffRoad(const FVector2D& Axis, const FVector2D& Out) const;
    /** O kolik cm je bod mimo vozovku i koleje. */
    double Clear(const FVector2D& P) const;
    FVector2D LastPlayer = FVector2D::ZeroVector;
    float PlayerSpeed = 0.f;

    UPROPERTY() ATVACity* City = nullptr;
    UPROPERTY() ATVATransit* Transit = nullptr;
    UPROPERTY() TArray<ATVAWalker*> Walkers;
    TArray<FTVASkin> Skins;
    FString Avoid;
    float Timer = 0.f;
    int32 BoardedCount = 0;
};
