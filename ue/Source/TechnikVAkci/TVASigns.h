#pragma once

#include "CoreMinimal.h"

class AActor;
class FTVATraffic;
class UMaterialInstanceDynamic;
class UStaticMesh;
class UWorld;

/** Svislé značky a semafory z ue/doprava. Staví se jen v okolí hráče, po buňkách. */
class FTVASigns
{
public:
    /** DataDir = Content/Data. */
    bool Load(const FString& DataDir);
    bool Loaded() const { return Posts.Num() > 0 || Heads.Num() > 0; }
    void Update(UWorld* World, const FVector& Focus, float Time, const FTVATraffic& Traffic, TFunctionRef<FVector(const FVector2D&)> Ground);
    void Clear();
    /** Pro zkoušku: kolik je postavených sloupků a semaforů. */
    void Count(int32& OutPosts, int32& OutLights) const;
    bool NearestPost(const FVector2D& From, FVector2D& At, float& Yaw) const;
    /** Nejbližší semafor pro auta (poloha a kam svítí). */
    bool NearestLight(const FVector2D& From, FVector& At, float& Yaw) const;

private:
    struct FPlate
    {
        int32 Code;
        float Z;
    };
    struct FPost
    {
        FVector2D Pos;
        float Yaw;
        TArray<FPlate, TInlineAllocator<2>> Plates;
    };
    struct FHead
    {
        FVector2D Pos;
        float Yaw;
        bool bWalk;
        int32 Crossing, Group;
    };
    struct FLive
    {
        int32 Head = 0;
        int32 State = -1;
        FVector At = FVector::ZeroVector;
        UMaterialInstanceDynamic* Red = nullptr;
        UMaterialInstanceDynamic* Amber = nullptr;
        UMaterialInstanceDynamic* Green = nullptr;
    };
    struct FCell
    {
        TWeakObjectPtr<AActor> Actor;
        TArray<FLive> Lights;
        int32 Posts = 0;
    };

    void Build(UWorld* World, const FIntPoint& Key, TFunctionRef<FVector(const FVector2D&)> Ground);

    TArray<FPost> Posts;
    TArray<FHead> Heads;
    TArray<UStaticMesh*> Plates;   // podle kódu
    TArray<float> PlateHeight;
    UStaticMesh* Post = nullptr;
    UStaticMesh* CarLight = nullptr;
    UStaticMesh* WalkLight = nullptr;
    TMap<FIntPoint, TArray<int32>> PostCells, HeadCells;
    TMap<FIntPoint, FCell> Live;
};
