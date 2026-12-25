#pragma once

#include "CoreMinimal.h"

/** Trasa vozu jako lomená čára s ujetou vzdáleností. */
struct FTVARoute
{
    TArray<FVector2D> Pts;
    TArray<double> Len; // ujetá vzdálenost k bodu (cm)
    TArray<FVector2D> Hidden; // úseky v tunelu [od, do] v cm po trase
    FVector2D At(double S, FVector2D& Dir) const;
    TArray<float> Z;   // výška koleje v bodech (cm); prázdné = bere se terén
    bool Height(double S, float& Out) const;
    bool bOnRail = false; // body leží na koleji, vůz se neodsazuje od osy
    bool IsHidden(double S) const { return Hidden.ContainsByPredicate([S](const FVector2D& H) { return S >= H.X && S <= H.Y; }); }
};

/** Úsek koleje s určeným směrem jízdy. */
struct FTVAWay
{
    int32 Track = -1;
    bool bRev = false;
    int32 Key() const { return Track * 2 + (bRev ? 1 : 0); }
    bool operator==(const FTVAWay& O) const { return Track == O.Track && bRev == O.bRev; }
    bool operator!=(const FTVAWay& O) const { return !(*this == O); }
};

struct FTVABranch
{
    FTVAWay Way;
    int32 Side = 0; // -1 vlevo, 0 rovně, 1 vpravo
};

struct FTVASwitch
{
    TArray<FTVABranch> Branches; // zleva doprava
    int32 Default = 0;
};

/** Trasa linky po konkrétních kolejích. */
struct FTVALineTrack
{
    TArray<FTVAWay> Ways;
    double Start = 0.0;    // první zastávka od začátku prvního úseku
    TArray<double> Stops;  // od první zastávky
};

/** Tramvajová síť z ue/doprava/koleje.json (osy kolejí, výhybky, trasy linek). */
class FTVATracks
{
public:
    bool Load(const FString& Path);
    /** Husté osy s plynulou výškou z mapy (map/koleje_vysky.json). */
    void LoadHeights(const FString& Path);
    bool IsLoaded() const { return Tracks.Num() > 0; }
    const FTVASwitch* Switch(const FTVAWay& From) const { return Switches.Find(From.Key()); }
    /** Kam se jede dál, když se nic nepřehazuje. */
    bool Follow(const FTVAWay& From, FTVAWay& Out) const;
    /** Některý úsek, ze kterého se sem přijíždí. */
    bool Before(const FTVAWay& Way, FTVAWay& Out) const;
    double Length(const FTVAWay& Way) const { return Tracks.IsValidIndex(Way.Track) ? Tracks[Way.Track].Len : 0.0; }
    /** Připojí úsek na konec trasy. */
    void Append(FTVARoute& Route, const FTVAWay& Way) const;

    TArray<FTVALineTrack> Lines;
    TMap<int32, int32> PatternLine; // vzor jízdního řádu -> index v Lines

private:
    struct FTrack
    {
        TArray<FVector2D> Pts;
        TArray<float> Z;
        double Len = 0.0;
        TArray<FTVAWay> NextB, NextA; // z konce b (dopředu) a z konce a (obráceně)
        bool bTunnel = false;
    };
    TArray<FTrack> Tracks;
    TMap<int32, FTVASwitch> Switches;
    TMap<int32, FTVAWay> Previous;
};
