#pragma once

#include "CoreMinimal.h"

/** Místo v jízdním pruhu: úsek silnice, směr jízdy a vzdálenost od začátku v tom směru (cm). */
struct FTVASpot
{
    int32 Seg = -1;
    bool bRev = false;
    double S = 0.0;
    FVector2D Point = FVector2D::ZeroVector; // na ose silnice
    bool IsValid() const { return Seg >= 0; }
};

/**
 * Silniční síť pro auta (doprava/sit.json převedená na map/sit.bin): jednosměrky, pruhy,
 * zakázaná odbočení a povolená rychlost. Jezdí se vpravo. Souřadnice v cm jako svět.
 */
class FTVADrive
{
public:
    bool Load(const FString& File);
    bool Loaded() const { return Segs.Num() > 0; }

    /** Nejbližší pruh; Heading (může být nulový) rozhoduje mezi směry a mezi sousedními vozovkami. */
    bool Nearest(const FVector2D& P, const FVector2D& Heading, double MaxDist, bool bNoTunnel, FTVASpot& Out) const;
    /** Bod a směr v pravém pruhu, Shift cm dál po směru jízdy (nepřejde konec úseku). */
    void LanePose(const FTVASpot& Spot, double Shift, FVector2D& Pos, FVector2D& Dir) const;
    /** O kolik cm je bod mimo nejbližší vozovku (záporné = stojí ve vozovce), nejvýš 2000. */
    double Clearance(const FVector2D& P) const;
    /** Povolená rychlost v km/h v daném směru. */
    int32 Limit(const FTVASpot& Spot) const;
    /** Vede úsek po mostě? (vozovka je pak nad terénem) */
    bool Bridge(const FTVASpot& Spot) const;
    /** Nejrychlejší cesta autem po směru jízdy; vrací body od From do To. */
    bool Route(const FVector2D& From, const FVector2D& Heading, const FVector2D& To, TArray<FVector2D>& Out) const;

private:
    friend class FTVATraffic;
    struct FTurn
    {
        int32 Seg;
        uint8 bRev;
        uint8 Kind; // 0 rovně, 1 vlevo, 2 vpravo, 3 otočit
    };
    struct FSeg
    {
        TArray<FVector2D> Pts;
        TArray<float> Len;
        float Width = 600.f;
        uint8 Fwd = 1, Back = 1, LimitFwd = 50, LimitBack = 50, Flags = 0, Speed = 50;
        TArray<FTurn> NextB, NextA; // z konce b (po směru) a z konce a (zpět)
        FBox2D Bounds = FBox2D(ForceInit);
        double Length() const { return Len.Num() ? Len.Last() : 0.0; }
    };

    bool Allowed(const FSeg& G, bool bRev) const { return bRev ? G.Back > 0 : G.Fwd > 0; }
    /** Vzdálenost bodu od osy; S = od bodu a. */
    double Project(const FSeg& G, const FVector2D& P, double& S, FVector2D& On, FVector2D& Dir) const;
    FVector2D At(const FSeg& G, double S, FVector2D& Dir) const;
    /** Body osy mezi vzdálenostmi ve směru jízdy. */
    void Append(const FSeg& G, bool bRev, double From, double To, TArray<FVector2D>& Out) const;
    double Seconds(const FSeg& G, double Length) const;

    TArray<FSeg> Segs;
    TMap<FIntPoint, TArray<int32>> Cells;
};
