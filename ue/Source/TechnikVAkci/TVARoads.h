#pragma once

#include "CoreMinimal.h"

/** Silniční síť Brna (z OSM): navigace a kreslení cest na mapě. Souřadnice v cm jako svět. */
class FTVARoads
{
public:
    struct FWay
    {
        uint8 Class = 0; // 3 hlavní tahy, 2 ulice, 1 obslužné a pěší zóny, 0 chodníky
        uint8 Flags = 0; // 1 auto, 2 chodec, 4 koleje, 8 šalinové
        TArray<int32> Nodes;
        FBox2D Bounds = FBox2D(ForceInit);
    };

    bool Load(const FString& File);
    bool Loaded() const { return Ways.Num() > 0; }
    const TArray<FWay>& GetWays() const { return Ways; }
    FVector2D Node(int32 I) const { return Nodes[I]; }
    const TArray<FVector2D>& GetParking() const { return Parking; }
    /** O kolik cm je bod mimo nejbližší vozovku nebo koleje (záporné = stojí v nich). */
    double Clearance(const FVector2D& P) const;

    /** Indexy cest, které zasahují do obdélníku (bez opakování). */
    void Query(const FBox2D& Area, int32 MinClass, TArray<int32>& Out) const;

    /** Nejkratší cesta po silnicích; bCar = jen kudy smí auto. Vrací body od From do To. */
    bool Route(const FVector2D& From, const FVector2D& To, bool bCar, TArray<FVector2D>& Out) const;

private:
    struct FEdge { int32 To; float Cost; uint8 Flags; };
    struct FSnap { int32 A = -1, B = -1; FVector2D Point = FVector2D::ZeroVector; };

    bool Snap(const FVector2D& P, int32 Mode, FSnap& Out) const;

    TArray<FVector2D> Nodes;
    TArray<FVector2D> Parking;
    TArray<FWay> Ways;
    TArray<int32> First;                   // index první hrany uzlu (CSR)
    TArray<FEdge> Edges;
    TArray<uint8> Main;                    // bit 1 auto, bit 2 chodec: uzel patří do hlavní souvislé sítě
    TMap<FIntPoint, TArray<int32>> Cells;  // cesty v buňce mřížky
    mutable TArray<float> Cost;            // pracovní pole hledání
    mutable TArray<int32> Prev;
};
