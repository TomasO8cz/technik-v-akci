#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TVATracks.h"
#include "TVAVehicle.h"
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

/** Úseky kolejí, ze kterých je složená trasa šaliny. */
struct FTVARouteWays
{
    TArray<FTVAWay> Ways;
    TArray<double> Starts; // kde úsek na trase začíná (cm)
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
    FTVADetail Detail;  // díly pro pohled zblízka
    FTVAInterior Inside; // vnitřek pro chůzi
};

struct FTVAModel
{
    FString Id;
    /** Kolik kusů typu DPMB má: podle toho se vybírá vůz na spoj. */
    int32 Count = 1;
    FString Type;
    TArray<FTVAPart> Parts;
    TArray<FTVAChain> Chain; // jak se články skládají po trati
    TArray<FTVAJoint> Joints;
    FVector Display = FVector::ZeroVector;
};

USTRUCT()
struct FTVAVehicleActor
{
    GENERATED_BODY()
    UPROPERTY() TArray<USceneComponent*> Parts;
    UPROPERTY() TArray<class UBoxComponent*> Boxes;
    int32 Model = 0;
    TArray<TArray<USceneComponent*>> Far; // model z jednoho kusu, po článcích
    TSharedPtr<FTVANear> Near;
    double LastS = -1.0e12;
    bool bOpen = false;
};

/** Vůz, který řídí hráč. */
struct FTVADriveState
{
    int32 Trip = -1;
    double S = 0.0;      // poloha na trase (cm)
    float Speed = 0.f;   // cm/s
    float Lateral = 0.f; // vyosení přední části (trolejbus a autobus)
    float Rear = 0.f;    // zadní část ho dohání
    int32 Next = 0;      // zastávka, ke které se jede (pořadí na trase)
    bool bDoors = false;
    bool bServed = false; // v této zastávce už byly dveře otevřené
    bool bBlocked = false;
    int32 Served = 0, Missed = 0, OnTime = 0;
    FString Notice; // hláška pro hráče, hra ji vyzvedne

    // ---- šalina: cesta po výhybkách
    bool bTracks = false;
    FTVARoute Path;         // kudy vůz opravdu jede
    FTVARouteWays Ways;
    int32 Switch = -1;      // úsek, na jehož konci je nejbližší výhybka před vozem
    int32 Branch = 0;       // nastavená větev
    int32 LastSide = 0;     // kvůli přehození jedním stiskem
    bool bOffRoute = false; // za špatně nastavenou výhybkou
    double Back = 0.0;      // kam se odtud vrátit
};

/** Vůz v doslechu. */
struct FTVAHeard
{
    int32 Trip = -1;
    FString Type;
    FVector Pos = FVector::ZeroVector;
    bool bDwell = false;
    double Dist = 0.0;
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

    // ---- chůze uvnitř vozu
    /** Nastoupí dveřmi nejblíž bodu From; false = vůz nemá vnitřek. */
    bool Enter(int32 Trip, const FVector& From, FTVAWalker& W);
    void Walk(int32 Trip, FTVAWalker& W, const FVector2D& Delta) const;
    /** Poloha očí ve světě a směr článku (stupně). */
    bool Eye(int32 Trip, const FTVAWalker& W, FVector& At, float& Yaw) const;
    /** Sedne na sedadlo u hráče, nebo z něj vstane. */
    bool ToggleSeat(int32 Trip, FTVAWalker& W) const;
    /** Stojí hráč u pravých dveří? Outside = kam vystoupí. */
    bool AtDoor(int32 Trip, const FTVAWalker& W, FVector& Outside) const;
    bool AtCab(int32 Trip, const FTVAWalker& W) const;
    bool ToCab(int32 Trip, FTVAWalker& W) const;
    /** Projde vozem od dveří do kabiny, na konec a ke všem sedadlům (pro zkoušku). */
    FString WalkTest(int32 Trip, FTVAWalker& W) const;
    bool State(int32 Trip, float Time, FVector& Pos, float& Yaw, int32& DwellStop, int32& NextStop) const;
    FString TripLabel(int32 Trip) const;
    FString StopName(int32 Trip, int32 Index) const;
    int32 NearestStop(const FVector2D& Pos, double MaxDist) const;
    FString Departures(int32 Stop, float Time, int32 Count) const;
    /** Za kolik sekund odjede ze zastávky nejbližší spoj (pro automatickou zkoušku). */
    float SecondsToDeparture(int32 Stop, float Time, const TCHAR* Type = nullptr) const;
    /** Zasahuje bod do vozu? Out = o kolik ho odsunout stranou. */
    bool Push(const FVector& Pos, float Radius, FVector& Out) const;

    // ---- řízení hráčem
    /** Stojí u bodu vůz s otevřenými dveřmi? Door = kam k němu dojít. */
    bool DoorAt(const FVector& Pos, FVector2D& Door) const;
    bool TakeOver(int32 Trip, float Time);
    /** Vrátí spoj jízdnímu řádu; pokračuje odtud, kam ho hráč dovezl. */
    void Release(float Time);
    void Drive(float Throttle, float Steer, bool bBrake, float Time, float DT);
    /** Otevře nebo zavře dveře; Reward = koruny za obslouženou zastávku. */
    FString ToggleDoors(float Time, int32& Reward);
    bool IsDriven() const { return Driver.Trip >= 0; }
    /** Po špatné výhybce vrátí stojící šalinu před ni. */
    bool ReturnToLine();
    /** Nejbližší výhybka před řízenou šalinou: vzdálenost v cm, nastavený a potřebný směr (-1, 0, 1). */
    bool SwitchAhead(double& Dist, int32& Side, int32& Wanted) const;
    /** Přesune řízenou šalinu těsně před nejbližší výhybku, kde linka potřebuje přehodit (pro zkoušku). */
    bool JumpToSwitch(double Before);
    /** Posune vůz po trasách linky po 15 cm a změří skoky článků (pro zkoušku klepání). */
    FString Smoothness(const FString& Line);
    bool Finished() const;
    const FTVADriveState& Driving() const { return Driver; }
    /** Trasa řízeného spoje před vozem (pro navigaci). */
    bool DrivenPath(TArray<FVector2D>& Out) const;
    /** Trasy šalin se přichytí na osy kolejí z mapy. */
    void SnapTrams(const class FTVARoads& Roads);
    /** Nejbližší vozy v doslechu (vždy i ten, ve kterém je hráč). */
    void Nearby(const FVector& At, double Radius, float Time, int32 Own, int32 Max, TArray<FTVAHeard>& Out) const;
    void TripInfo(int32 Trip, FString& Line, FString& Dest) const;
    void ClearNotice() { Driver.Notice.Reset(); }
    double StopDistance() const; // cm do další zastávky, záporné = už je za námi
    float Delay(float Time) const; // sekundy proti jízdnímu řádu, kladné = zpoždění
    FString DriveStatus(float Time) const;
    const TArray<FTVAStop>& GetStops() const { return Stops; }
    FString Info; // zdroj a datum stažení jízdních řádů

    // kontrola vozů (-TVACheck=vozy)
    int32 ModelCount() const { return Models.Num(); }
    FString ModelName(int32 Model) const { return Models.IsValidIndex(Model) ? Models[Model].Id : FString(); }
    void Preview(int32 Model, const FTVARoute& Route, double S);
    FString PreviewReport(int32 Model) const;

private:
    FTVAVehicleActor Build(int32 Model, const FString& Number);
    void Arrange(FTVAVehicleActor& V, const FTVARoute& R, double S, float Lateral = 0.f, float Rear = 0.f);
    double TotalLength(int32 Model) const;
    FTVADriveState Driver;
    FTVATracks Tracks;
    TMap<int32, FTVARouteWays> RouteWays; // index trasy -> koleje
    void BuildTrackRoutes();
    void UpdateSwitch();
    void SetBranch(int32 Branch);
    double Bogie() const; // poloha předního podvozku řízeného vozu na trase
    double NodeAt(int32 Way) const { return Driver.Ways.Starts[Way] + Tracks.Length(Driver.Ways.Ways[Way]); }
    const FTVARoute& RouteOf(int32 Trip) const;
    void Destroy(FTVAVehicleActor& V);
    /** Vymění model z jednoho kusu za díly (kola, dveře, interiér) a zpět. */
    void SetNear(FTVAVehicleActor& V, bool bNear);
    void Animate(float DT, const FVector& Focus);
    UPROPERTY() FTVAVehicleActor Shown;
    UPROPERTY() TArray<UObject*> Preloaded; // díly vozů drží v paměti, ať se za jízdy nesekají
    void LoadModels();
    /** Které soupravy jezdí na které lince (vozy/linky.json): linka -> (model, váha). */
    void LoadFleet();
    TMap<FString, TArray<TPair<int32, int32>>> Fleet;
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
