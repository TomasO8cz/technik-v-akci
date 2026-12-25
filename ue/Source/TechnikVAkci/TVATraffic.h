#pragma once

#include "CoreMinimal.h"

class AActor;
class ATVATransit;
class FTVADrive;
class UStaticMesh;
class UStaticMeshComponent;
class UWorld;

/**
 * Provoz osobních aut kolem hráče: 20 nejčastějších modelů v Brně, jízda v pruzích po síti
 * z doprava/sit.json, semafory, rozestupy, zastavení před hráčem a MHD.
 */
class FTVATraffic
{
public:
    /** DataDir = Content/Data. Bez dat nebo modelů se provoz prostě nespustí. */
    bool Load(const FString& DataDir, const FTVADrive* InDrive);
    bool Loaded() const { return Types.Num() > 0 && Drive != nullptr; }
    float PlayerRadius = 230.f; // větší, když hráč sedí v autě

    /** Time = herní čas v sekundách (řídí semafory). Ground vrátí výšku vozovky pro nové auto. */
    void Update(UWorld* World, float DT, float Time, const FVector& Focus, const FVector& Player, const ATVATransit* Transit,
                const TArray<AActor*>& Ignore, int32 MaxCars, TFunctionRef<FVector(const FVector2D&, bool)> Ground);
    void Clear();
    /** Stav semaforu: 0 červená, 1 červená se žlutou, 2 zelená, 3 žlutá. */
    int32 Light(int32 Crossing, int32 Group, float Time) const;
    /** Vytlačí hráče nebo jeho auto z karoserie. */
    bool Push(const FVector& Pos, float Radius, FVector& Out) const;

    int32 Count() const { return Cars.Num(); }
    /** Pro zkoušku: kolik aut jede, kolik stojí a kolik dvojic se prolíná. */
    void Stats(int32& Moving, int32& Waiting, int32& Overlaps) const;

private:
    struct FType
    {
        UStaticMesh* Body = nullptr;
        UStaticMesh* Lod1 = nullptr;
        UStaticMesh* Lod2 = nullptr;
        UStaticMesh* Wheel = nullptr;
        TArray<FVector> WheelAt;
        TArray<float> WheelYaw;
        TArray<bool> Steers;
        float Length = 440.f, Width = 180.f, Radius = 31.f, Weight = 1.f;
    };
    struct FPaint
    {
        FLinearColor Color;
        float Weight;
    };
    struct FControl
    {
        uint8 Kind = 0; // 0 volno, 1 hlavní, 2 dej přednost, 3 stop, 4 přednost zprava, 5 semafor
        uint8 Group = 0;
        int16 Crossing = -1;
        float Stop = 0.f;
    };
    struct FPhase
    {
        int32 Id;
        float From, To;
    };
    struct FCrossing
    {
        float Cycle = 60.f, Shift = 0.f;
        TArray<FPhase> Phases;
    };
    struct FCar
    {
        int32 Type = 0;
        int32 Seg = 0;
        bool bRev = false;
        int32 Lane = 0;
        double S = 0.0;          // od začátku úseku ve směru jízdy
        float V = 0.f;           // cm/s
        int32 NextSeg = -1;
        bool bNextRev = false;
        int32 NextLane = 0;
        uint8 NextKind = 0;
        bool bTurning = false;
        FVector2D B0, B1, B2;
        double BezLength = 0.0, BezS = 0.0;
        float Waited = 0.f, Stuck = 0.f, Spin = 0.f, Wheel = 0.f;
        double Z = 0.0;
        float Pitch = 0.f;
        FVector2D Pos = FVector2D::ZeroVector;
        FVector2D Dir = FVector2D(1, 0);
        int32 Lod = -1;
        TWeakObjectPtr<AActor> Actor;
        UStaticMeshComponent* Body = nullptr;
        UStaticMeshComponent* Lod1 = nullptr;
        UStaticMeshComponent* Lod2 = nullptr;
        TArray<UStaticMeshComponent*> Wheels;
    };

    double Length(int32 Seg) const;
    int32 Lanes(int32 Seg, bool bRev) const;
    void LaneAt(int32 Seg, bool bRev, int32 Lane, double S, FVector2D& Pos, FVector2D& Dir) const;
    void ChooseNext(FCar& C) const;
    double Inset(int32 Seg) const;
    bool Red(const FControl& K, float Time, double Distance) const;
    bool Spawn(UWorld* World, const FVector& Focus, bool bAnywhere, TFunctionRef<FVector(const FVector2D&, bool)> Ground);
    void Build(UWorld* World, FCar& C);
    void Step(FCar& C, float DT, float Time, const FVector& Focus, const FVector& Player, const ATVATransit* Transit);
    void Pose(UWorld* World, FCar& C, float DT, const FVector& Focus, const TArray<AActor*>& Ignore);

    const FTVADrive* Drive = nullptr;
    TArray<FType> Types;
    TArray<FPaint> Paints;
    TArray<FControl> Controls;   // 2 na úsek: konec b, konec a
    TArray<FCrossing> Crossings;
    TMap<FIntPoint, TArray<int32>> Grid;
    TArray<FCar> Cars;
    int32 Frame = 0;
};
