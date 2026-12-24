#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TVATransit.generated.h"

class ATVACity;
class UStaticMeshComponent;

struct FTVAStop
{
    FString Name;
    FVector2D Pos;
    TArray<TPair<int32, int32>> Patterns; // vzor, pořadí zastávky
};

struct FTVABusLine
{
    FString Number;
    FString Type; // tram | trolejbus | bus
};

struct FTVARoute
{
    TArray<FVector2D> Pts;
    TArray<double> Len; // ujetá vzdálenost k bodu (cm)
    TArray<FVector2D> Hidden; // úseky v tunelu [od, do] v cm po trase
    FVector2D At(double S, FVector2D& Dir) const;
    bool IsHidden(double S) const { return Hidden.ContainsByPredicate([S](const FVector2D& H) { return S >= H.X && S <= H.Y; }); }
};

struct FTVAPattern
{
    int32 Line = 0;
    int32 Route = 0;
    FString Dest;
    TArray<int32> Stops;
    TArray<int32> Times;
    TArray<double> Dist;
    TArray<int32> Starts; // časy odjezdů z výchozí zastávky (seřazené)
};

struct FTVATrip
{
    int32 Pattern;
    int32 Start;
};

struct FTVAPart
{
    FString Mesh;
    float Length = 1000.f;
    float Gap = 80.f;
    float Base = 300.f; // rozvor podvozků / náprav
};

struct FTVAModel
{
    FString Id;
    /** Kolik kusů typu DPMB má: podle toho se vybírá vůz na spoj. */
    int32 Count = 1;
    FString Type;
    TArray<FTVAPart> Parts;
    FVector Display = FVector::ZeroVector;
};

USTRUCT()
struct FTVAVehicleActor
{
    GENERATED_BODY()
    UPROPERTY() TArray<USceneComponent*> Parts;
    UPROPERTY() TArray<class UBoxComponent*> Boxes;
    int32 Model = 0;
};

/** Městská doprava podle jízdních řádů (data KORDIS JMK). */
UCLASS()
class ATVATransit : public AActor
{
    GENERATED_BODY()
public:
    ATVATransit();

    bool Load(ATVACity* InCity);
    bool IsLoaded() const { return Trips.Num() > 0; }
    void Update(float Time, const FVector& Focus);

    /** Stojící spoj v dosahu (pro nástup). */
    int32 Boardable(const FVector& Pos) const;
    bool State(int32 Trip, float Time, FVector& Pos, float& Yaw, int32& DwellStop, int32& NextStop) const;
    FString TripLabel(int32 Trip) const;
    FString StopName(int32 Trip, int32 Index) const;
    int32 NearestStop(const FVector2D& Pos, double MaxDist) const;
    FString Departures(int32 Stop, float Time, int32 Count) const;
    /** Za kolik sekund odjede ze zastávky nejbližší spoj (pro automatickou zkoušku). */
    float SecondsToDeparture(int32 Stop, float Time) const;
    /** Zasahuje bod do vozu? Out = o kolik ho odsunout stranou. */
    bool Push(const FVector& Pos, float Radius, FVector& Out) const;
    const TArray<FTVAStop>& GetStops() const { return Stops; }
    FString Info; // zdroj a datum stažení jízdních řádů

    // kontrola vozů (-TVACheck=vozy)
    int32 ModelCount() const { return Models.Num(); }
    FString ModelName(int32 Model) const { return Models.IsValidIndex(Model) ? Models[Model].Id : FString(); }
    void Preview(int32 Model, const FTVARoute& Route, double S);
    FString PreviewReport(int32 Model) const;

private:
    FTVAVehicleActor Build(int32 Model, const FString& Number);
    void Arrange(FTVAVehicleActor& V, const FTVARoute& R, double S);
    void Destroy(FTVAVehicleActor& V);
    UPROPERTY() FTVAVehicleActor Shown;
    void LoadModels();
    bool Locate(const FTVATrip& T, float Time, double& S, int32& Dwell, int32& Next) const;
    void Spawn(int32 Trip);
    void Remove(int32 Trip);
    void Place(int32 Trip, double S);

    UPROPERTY() ATVACity* City = nullptr;
    UPROPERTY() TMap<int32, FTVAVehicleActor> Live;

    TArray<FTVAStop> Stops;
    TArray<FTVABusLine> Lines;
    TArray<FTVARoute> Routes;
    TArray<FTVAPattern> Patterns;
    TArray<FTVATrip> Trips;
    TArray<FTVAModel> Models;
    float Now = 0.f;
    float ScanTimer = 0.f;
    TArray<int32> Candidates;
};
