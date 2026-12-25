#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Containers/Queue.h"
#include "TVAData.h"
#include "TVACity.generated.h"

class UProceduralMeshComponent;
class UMaterialInterface;
class UTexture2D;

struct FTVASection
{
    int32 Mat = 0;
    TArray<FVector> V;
    TArray<int32> I;
    TArray<FVector> N;
    TArray<FVector2D> UV;
    TArray<FColor> C;
};

struct FTVAStreet
{
    FString Name;
    TArray<FVector2D> Pts; // cm, světové
};

/** Obsah jedné dlaždice připravený na pracovním vlákně. */
struct FTVATileData
{
    FIntPoint Key;
    bool bValid = false;
    int32 N = 0;
    float Step = 400.f;            // cm
    TArray<float> H;               // cm
    TArray<FTVASection> Sections;
    TArray<FTVAStreet> Streets;
    int32 TexSize = 0;
    TArray<TArray<uint8>> Mips;    // BGRA
};

/** Mapa Brna 1:1: streamuje dlaždice s terénem, budovami, silnicemi a stromy kolem hráče. */
UCLASS()
class ATVACity : public AActor
{
    GENERATED_BODY()

public:
    ATVACity();
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;

    /** Načte okolí bodu hned (při startu a teleportu). */
    void LoadImmediate(const FVector& Pos, float Radius);
    /** Kolik dlaždic kolem místa ještě chybí načíst (pro načítací obrazovku). */
    int32 Missing(const FVector& Pos) const;

    /** Výška terénu v cm; vrací false mimo mapu. */
    bool HeightAt(const FVector2D& Pos, float& OutZ) const;
    FString StreetAt(const FVector2D& Pos) const;
    /** Nejbližší bod pojmenované silnice a její směr. */
    bool NearestRoad(const FVector2D& Pos, double MaxDist, FVector2D& Out, FVector2D& OutDir) const;
    /** Nejbližší bod ulice s daným názvem v městské části; false když se nenajde. */
    bool FindStreetPoint(const FString& Street, const FTVADistrict& District, int32 Seed, FVector2D& Out, FVector2D& OutDir);
    /** Náhodný bod na některé ulici v městské části. */
    bool FindAnyStreetPoint(const FTVADistrict& District, int32 Seed, FVector2D& Out, FVector2D& OutDir);

    const FTVACityMeta& GetMeta() const { return Meta; }
    UTexture2D* GetFarTexture() const { return FarTexture; }
    UTexture2D* GetTileTexture(const FIntPoint& Key) const;
    FIntPoint KeyAt(const FVector2D& Pos) const;
    float FarProgress() const;
    int32 PendingCount() const { return Pending.Num(); }

    /** Náhled v editoru: postaví okolí polohy aktéra. */
    UFUNCTION(CallInEditor, BlueprintCallable, Category = "TVA")
    void Preview();

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "TVA")
    float PreviewRadius = 90000.f;

    float LoadRadius = 130000.f;

private:
    bool EnsureMeta();
    void ApplyTile(const TSharedPtr<FTVATileData>& Data, bool bSyncCollision);
    bool BeginTile(const TSharedPtr<FTVATileData>& Data, bool bSyncCollision);
    void StepTile();                   // jeden kus rozestavěné dlaždice
    void FinishTile();

    /** Dlaždice se skládá po kusech přes víc snímků, ať se hra nezadrhává. */
    TSharedPtr<FTVATileData> Building;
    int32 BuildStep = 0;
    bool bBuildSync = false;
    UPROPERTY(Transient)
    UProceduralMeshComponent* BuildRoot = nullptr;
    UPROPERTY(Transient)
    UTexture2D* BuildTexture = nullptr;
    void UnloadTile(const FIntPoint& Key);
    void LoadFar();
    void BuildFarSome(int32 Count);
    void SetFarVisible(const FIntPoint& Key, bool bVisible);
    static TSharedPtr<FTVATileData> ReadTile(const FString& Dir, FIntPoint Key, double TileSize, double Margin, bool bTexture = true);

    FTVACityMeta Meta;
    TSet<FIntPoint> Known;

    UPROPERTY(Transient)
    TMap<FIntPoint, UProceduralMeshComponent*> Loaded;
    UPROPERTY(Transient)
    TMap<FIntPoint, UTexture2D*> Textures;
    UPROPERTY(Transient)
    TMap<FIntPoint, UProceduralMeshComponent*> Far;
    UPROPERTY(Transient)
    UTexture2D* FarTexture = nullptr;
    UPROPERTY(Transient)
    UMaterialInterface* MatTerrain = nullptr;
    UPROPERTY(Transient)
    UMaterialInterface* MatWall = nullptr;
    UPROPERTY(Transient)
    UMaterialInterface* MatRoof = nullptr;
    UPROPERTY(Transient)
    UMaterialInterface* MatFlat = nullptr;
    UPROPERTY(Transient)
    UMaterialInterface* MatLeaf = nullptr;
    UPROPERTY(Transient)
    UMaterialInterface* MatWater = nullptr;
    UPROPERTY(Transient)
    UMaterialInterface* MatFar = nullptr;
    UPROPERTY(Transient)
    UMaterialInterface* MatRoad = nullptr;

    TMap<FIntPoint, TSharedPtr<FTVATileData>> Info; // výšky a ulice načtených dlaždic
    TSet<FIntPoint> Pending;
    TQueue<TSharedPtr<FTVATileData>, EQueueMode::Mpsc> Ready;

    TArray<uint8> FarRaw;
    int64 FarOffset = 0;
    int32 FarLeft = 0;
    int32 FarTotal = 0;
    TMap<FIntPoint, TArray<float>> FarHeights;
};
