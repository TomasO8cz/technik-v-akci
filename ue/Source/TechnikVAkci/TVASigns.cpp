#include "TVASigns.h"

#include "TVATraffic.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/FileHelper.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
    constexpr double SignCell = 10000.0;

    FIntPoint SignCellOf(const FVector2D& P)
    {
        return FIntPoint(FMath::FloorToInt(P.X / SignCell), FMath::FloorToInt(P.Y / SignCell));
    }

    TSharedPtr<FJsonObject> ReadJson(const FString& File)
    {
        FString Text;
        TSharedPtr<FJsonObject> Root;
        if (FFileHelper::LoadFileToString(Text, *File))
        {
            FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root);
        }
        return Root;
    }

    UStaticMesh* LoadSignMesh(const FString& Fbx)
    {
        const FString Name = TEXT("SM_") + FPaths::GetBaseFilename(Fbx);
        UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Doprava/%s.%s"), *Name, *Name), nullptr, LOAD_NoWarn);
        if (M)
        {
            M->AddToRoot();
        }
        return M;
    }
}

bool FTVASigns::Load(const FString& DataDir)
{
    const TSharedPtr<FJsonObject> Catalog = ReadJson(DataDir / TEXT("doprava/znacky_katalog.json"));
    const TSharedPtr<FJsonObject> Signs = ReadJson(DataDir / TEXT("doprava/znacky.json"));
    const TSharedPtr<FJsonObject> Lights = ReadJson(DataDir / TEXT("doprava/semafory.json"));
    if (!Catalog || !Signs || !Lights)
    {
        return false;
    }
    Post = LoadSignMesh(TEXT("sloupek"));
    CarLight = LoadSignMesh(TEXT("semafor_auta"));
    WalkLight = LoadSignMesh(TEXT("semafor_chodci"));

    TMap<FString, int32> Codes;
    for (const auto& Entry : Catalog->GetObjectField(TEXT("znacky"))->Values)
    {
        const TSharedPtr<FJsonObject> S = Entry.Value->AsObject();
        if (UStaticMesh* M = LoadSignMesh(S->GetStringField(TEXT("fbx"))))
        {
            Codes.Add(FString(Entry.Key), Plates.Add(M));
            PlateHeight.Add(S->GetNumberField(TEXT("vyska_cm")));
        }
    }
    for (const auto& V : Signs->GetArrayField(TEXT("sloupky")))
    {
        const TSharedPtr<FJsonObject> S = V->AsObject();
        FPost P;
        P.Pos = FVector2D(S->GetNumberField(TEXT("x")), S->GetNumberField(TEXT("y")));
        P.Yaw = S->GetNumberField(TEXT("yaw"));
        for (const auto& D : S->GetArrayField(TEXT("desky")))
        {
            if (const int32* Code = Codes.Find(D->AsObject()->GetStringField(TEXT("kod"))))
            {
                P.Plates.Add({*Code, static_cast<float>(D->AsObject()->GetNumberField(TEXT("z")))});
            }
        }
        if (Post && P.Plates.Num())
        {
            PostCells.FindOrAdd(SignCellOf(P.Pos)).Add(Posts.Add(P));
        }
    }
    const auto& Crossings = Lights->GetArrayField(TEXT("krizovatky"));
    for (int32 I = 0; I < Crossings.Num(); ++I)
    {
        for (const auto& V : Crossings[I]->AsObject()->GetArrayField(TEXT("navestidla")))
        {
            const TSharedPtr<FJsonObject> L = V->AsObject();
            FHead H;
            H.Pos = FVector2D(L->GetNumberField(TEXT("x")), L->GetNumberField(TEXT("y")));
            H.Yaw = L->GetNumberField(TEXT("yaw"));
            H.bWalk = L->GetStringField(TEXT("model")) == TEXT("semafor_chodci");
            H.Crossing = I;
            H.Group = L->GetIntegerField(TEXT("skupina"));
            if (H.bWalk ? WalkLight != nullptr : CarLight != nullptr)
            {
                HeadCells.FindOrAdd(SignCellOf(H.Pos)).Add(Heads.Add(H));
            }
        }
    }
    return Loaded();
}

void FTVASigns::Clear()
{
    for (auto& It : Live)
    {
        if (It.Value.Actor.IsValid())
        {
            It.Value.Actor->Destroy();
        }
    }
    Live.Reset();
}

void FTVASigns::Build(UWorld* World, const FIntPoint& Key, TFunctionRef<FVector(const FVector2D&)> Ground)
{
    FCell& Cell = Live.Add(Key);
    const TArray<int32>* InPosts = PostCells.Find(Key);
    const TArray<int32>* InHeads = HeadCells.Find(Key);
    if (!InPosts && !InHeads)
    {
        return;
    }
    AActor* A = World->SpawnActor<AActor>();
    USceneComponent* Base = NewObject<USceneComponent>(A);
    Base->SetMobility(EComponentMobility::Movable);
    A->SetRootComponent(Base);
    Base->RegisterComponent();
    Cell.Actor = A;

    TMap<UStaticMesh*, UInstancedStaticMeshComponent*> Groups;
    auto Instance = [&](UStaticMesh* Mesh, const FTransform& T)
    {
        UInstancedStaticMeshComponent*& C = Groups.FindOrAdd(Mesh);
        if (!C)
        {
            C = NewObject<UInstancedStaticMeshComponent>(A);
            C->SetStaticMesh(Mesh);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetMobility(EComponentMobility::Movable);
            C->SetupAttachment(Base);
            C->RegisterComponent();
        }
        C->AddInstance(T, true);
    };
    if (InPosts)
    {
        for (const int32 I : *InPosts)
        {
            const FPost& P = Posts[I];
            const FVector At = Ground(P.Pos);
            const FRotator Turn(0, P.Yaw, 0);
            const float Top = P.Plates[0].Z + PlateHeight[P.Plates[0].Code] / 2.f;
            Instance(Post, FTransform(Turn, At, FVector(1, 1, Top / 100.f)));
            for (const FPlate& D : P.Plates)
            {
                Instance(Plates[D.Code], FTransform(Turn, At + FVector(0, 0, D.Z)));
            }
            ++Cell.Posts;
        }
    }
    if (InHeads)
    {
        for (const int32 I : *InHeads)
        {
            const FHead& H = Heads[I];
            UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(A);
            C->SetStaticMesh(H.bWalk ? WalkLight : CarLight);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetMobility(EComponentMobility::Movable);
            C->SetupAttachment(Base);
            C->RegisterComponent();
            FLive L;
            L.Head = I;
            L.At = Ground(H.Pos);
            C->SetWorldLocationAndRotation(L.At, FRotator(0, H.Yaw, 0));
            const TArray<FStaticMaterial>& Mats = C->GetStaticMesh()->GetStaticMaterials();
            for (int32 M = 0; M < Mats.Num(); ++M)
            {
                const FString Slot = Mats[M].ImportedMaterialSlotName.ToString();
                UMaterialInstanceDynamic** Lamp = Slot.StartsWith(TEXT("svetlo_cervene")) || Slot.StartsWith(TEXT("svetlo_chodec_stuj")) ? &L.Red
                    : Slot.StartsWith(TEXT("svetlo_zlute")) ? &L.Amber
                    : Slot.StartsWith(TEXT("svetlo_zelene")) || Slot.StartsWith(TEXT("svetlo_chodec_volno")) ? &L.Green : nullptr;
                if (Lamp && Mats[M].MaterialInterface)
                {
                    *Lamp = UMaterialInstanceDynamic::Create(Mats[M].MaterialInterface, C);
                    C->SetMaterial(M, *Lamp);
                }
            }
            Cell.Lights.Add(L);
        }
    }
}

void FTVASigns::Update(UWorld* World, const FVector& Focus, float Time, const FTVATraffic& Traffic, TFunctionRef<FVector(const FVector2D&)> Ground)
{
    if (!Loaded())
    {
        return;
    }
    const FIntPoint Mid = SignCellOf(FVector2D(Focus));
    for (auto It = Live.CreateIterator(); It; ++It)
    {
        if (FMath::Max(FMath::Abs(It.Key().X - Mid.X), FMath::Abs(It.Key().Y - Mid.Y)) > 3)
        {
            if (It.Value().Actor.IsValid())
            {
                It.Value().Actor->Destroy();
            }
            It.RemoveCurrent();
        }
    }
    // po přesunu se postaví celé okolí hned, za chůze nejvýš jedna buňka za snímek
    int32 Budget = Live.Contains(Mid) ? 1 : 25;
    for (int32 Ring = 0; Ring <= 2 && Budget > 0; ++Ring)
    {
        for (int32 Y = -Ring; Y <= Ring && Budget > 0; ++Y)
        {
            for (int32 X = -Ring; X <= Ring && Budget > 0; ++X)
            {
                if (FMath::Max(FMath::Abs(X), FMath::Abs(Y)) == Ring && !Live.Contains(Mid + FIntPoint(X, Y)))
                {
                    Build(World, Mid + FIntPoint(X, Y), Ground);
                    --Budget;
                }
            }
        }
    }
    for (auto& It : Live)
    {
        for (FLive& L : It.Value.Lights)
        {
            const FHead& H = Heads[L.Head];
            int32 State = Traffic.Light(H.Crossing, H.Group, Time);
            if (H.bWalk)
            {
                State = State == 2 ? 2 : 0;
            }
            if (State == L.State)
            {
                continue;
            }
            L.State = State;
            auto Set = [](UMaterialInstanceDynamic* M, const FLinearColor& Color, bool bOn)
            {
                if (M)
                {
                    M->SetVectorParameterValue(TEXT("Color"), bOn ? Color : Color * 0.06f);
                    M->SetScalarParameterValue(TEXT("Glow"), bOn ? 1.3f : 0.f);
                }
            };
            Set(L.Red, FLinearColor(1.f, 0.f, 0.f), State == 0 || State == 1);
            Set(L.Amber, FLinearColor(1.f, 0.3f, 0.f), State == 1 || State == 3);
            Set(L.Green, FLinearColor(0.01f, 0.77f, 0.19f), State == 2);
        }
    }
}

void FTVASigns::Count(int32& OutPosts, int32& OutLights) const
{
    OutPosts = OutLights = 0;
    for (const auto& It : Live)
    {
        OutPosts += It.Value.Posts;
        OutLights += It.Value.Lights.Num();
    }
}

bool FTVASigns::NearestPost(const FVector2D& From, FVector2D& At, float& Yaw) const
{
    double Best = 1e18;
    for (const FPost& P : Posts)
    {
        const double D = FVector2D::DistSquared(From, P.Pos);
        if (D < Best)
        {
            Best = D;
            At = P.Pos;
            Yaw = P.Yaw;
        }
    }
    return Best < 1e18;
}

bool FTVASigns::NearestLight(const FVector2D& From, FVector& At, float& Yaw) const
{
    double Best = 1e18;
    for (const auto& It : Live)
    {
        for (const FLive& L : It.Value.Lights)
        {
            const double D = FVector2D::DistSquared(From, Heads[L.Head].Pos);
            if (!Heads[L.Head].bWalk && D < Best)
            {
                Best = D;
                At = L.At;
                Yaw = Heads[L.Head].Yaw;
            }
        }
    }
    return Best < 1e18;
}
