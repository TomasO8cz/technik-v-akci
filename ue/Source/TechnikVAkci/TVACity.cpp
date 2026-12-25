#include "TVACity.h"
#include "TechnikVAkci.h"
#include "ProceduralMeshComponent.h"
#include "Engine/Texture2D.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/FileHelper.h"
#include "Misc/Compression.h"
#include "IImageWrapper.h"
#include "IImageWrapperModule.h"
#include "Modules/ModuleManager.h"
#include "Async/Async.h"
#include "TVAPerf.h"

FTVAPerf GTVAPerf;

namespace
{
    struct FReader
    {
        const uint8* P;
        const uint8* End;
        bool bOk = true;

        FReader(const TArray<uint8>& B, int64 Offset = 0) : P(B.GetData() + Offset), End(B.GetData() + B.Num()) {}

        bool Raw(void* Out, int64 Size)
        {
            if (!bOk || Size < 0 || End - P < Size)
            {
                bOk = false;
                FMemory::Memzero(Out, FMath::Max<int64>(Size, 0));
                return false;
            }
            FMemory::Memcpy(Out, P, Size);
            P += Size;
            return true;
        }

        template <class T>
        T Get()
        {
            T V{};
            Raw(&V, sizeof(T));
            return V;
        }
    };

#pragma pack(push, 1)
    struct FPackedVertex
    {
        float X, Y, Z;
        int8 NX, NY, NZ, NW;
        float U, V;
        uint8 R, G, B, A;
    };
#pragma pack(pop)

    bool Unpack(const FString& Path, TArray<uint8>& Out)
    {
        TArray<uint8> File;
        if (!FFileHelper::LoadFileToArray(File, *Path, FILEREAD_Silent) || File.Num() < 16 ||
            FMemory::Memcmp(File.GetData(), "TVAT", 4) != 0)
        {
            return false;
        }
        uint32 RawSize = 0, CompSize = 0;
        FMemory::Memcpy(&RawSize, File.GetData() + 8, 4);
        FMemory::Memcpy(&CompSize, File.GetData() + 12, 4);
        if ((int64)CompSize + 16 > File.Num())
        {
            return false;
        }
        Out.SetNumUninitialized(RawSize);
        return FCompression::UncompressMemory(NAME_Zlib, Out.GetData(), RawSize, File.GetData() + 16, CompSize);
    }

    bool DecodeJpeg(const FString& Path, int32& Size, TArray<TArray<uint8>>& Mips)
    {
        TArray<uint8> File;
        if (!FFileHelper::LoadFileToArray(File, *Path, FILEREAD_Silent))
        {
            return false;
        }
        IImageWrapperModule& Module = FModuleManager::GetModuleChecked<IImageWrapperModule>("ImageWrapper");
        TSharedPtr<IImageWrapper> Wrapper = Module.CreateImageWrapper(EImageFormat::JPEG);
        TArray64<uint8> Raw;
        if (!Wrapper.IsValid() || !Wrapper->SetCompressed(File.GetData(), File.Num()) ||
            !Wrapper->GetRaw(ERGBFormat::BGRA, 8, Raw) || Wrapper->GetWidth() != Wrapper->GetHeight())
        {
            return false;
        }
        Size = Wrapper->GetWidth();
        Mips.Reset();
        Mips.Emplace(Raw.GetData(), (int32)Raw.Num());
        for (int32 S = Size; S > 4 && S % 2 == 0; S /= 2)
        {
            const int32 H = S / 2;
            TArray<uint8> Next;
            Next.SetNumUninitialized(H * H * 4);
            const uint8* Src = Mips.Last().GetData();
            for (int32 Y = 0; Y < H; ++Y)
            {
                const uint8* A = Src + (Y * 2) * S * 4;
                const uint8* B = A + S * 4;
                uint8* D = Next.GetData() + Y * H * 4;
                for (int32 X = 0; X < H; ++X, A += 8, B += 8, D += 4)
                {
                    for (int32 C = 0; C < 4; ++C)
                    {
                        D[C] = (uint8)((A[C] + A[C + 4] + B[C] + B[C + 4] + 2) >> 2);
                    }
                }
            }
            Mips.Add(MoveTemp(Next));
        }
        return true;
    }

    UTexture2D* MakeTexture(int32 Size, const TArray<TArray<uint8>>& Mips)
    {
        if (!Size || !Mips.Num())
        {
            return nullptr;
        }
        UTexture2D* T = UTexture2D::CreateTransient(Size, Size, PF_B8G8R8A8);
        if (!T)
        {
            return nullptr;
        }
        FTexturePlatformData* Data = T->GetPlatformData();
        for (int32 I = 0; I < Mips.Num(); ++I)
        {
            if (I > 0)
            {
                FTexture2DMipMap* Mip = new FTexture2DMipMap();
                Data->Mips.Add(Mip);
                Mip->SizeX = Size >> I;
                Mip->SizeY = Size >> I;
                Mip->SizeZ = 1;
                Mip->BulkData.Lock(LOCK_READ_WRITE);
                Mip->BulkData.Realloc(Mips[I].Num());
                Mip->BulkData.Unlock();
            }
            void* Dst = Data->Mips[I].BulkData.Lock(LOCK_READ_WRITE);
            FMemory::Memcpy(Dst, Mips[I].GetData(), Mips[I].Num());
            Data->Mips[I].BulkData.Unlock();
        }
        T->SRGB = true;
        T->NeverStream = true;
        T->AddressX = TA_Clamp;
        T->AddressY = TA_Clamp;
        T->Filter = TF_Trilinear;
        T->LODGroup = TEXTUREGROUP_World;
        T->UpdateResource();
        return T;
    }

    /** Přidá trojúhelník tak, aby jeho přední strana mířila podle normály. */
    void Tri(FTVASection& S, int32 A, int32 B, int32 C)
    {
        S.I.Add(A);
        S.I.Add(B);
        S.I.Add(C);
    }

    /** Strom: zúžený kmen, tmavé jádro koruny (S) a karty s listím (L, materiál M_Leaf). */
    void AddTree(FTVASection& S, FTVASection& L, FTVASection& Trunk, const FVector& Base, float Height, float Radius, int32 Seed, bool bFine)
    {
        FRandomStream Rnd(Seed * 7919 + 17);
        const uint8 G = 84 + (Seed * 37) % 44;
        const FColor Leaf((uint8)(G * (0.55f + 0.2f * Rnd.FRand())), G, (uint8)(G * 0.4f));
        auto Shaded = [&](float K)
        { return FColor((uint8)FMath::Min(255.f, Leaf.R * K), (uint8)FMath::Min(255.f, Leaf.G * K), (uint8)FMath::Min(255.f, Leaf.B * K)); };
        const float TrunkH = Height * 0.36f;
        const float CrownH = Height - TrunkH;
        const float TR = FMath::Max(12.f, Radius * 0.1f);
        const int32 Sides = bFine ? 7 : 4;
        for (int32 K = 0; K < Sides; ++K)
        {
            const float A0 = K * 2.f * PI / Sides, A1 = (K + 1) * 2.f * PI / Sides;
            const FVector D0(FMath::Cos(A0), FMath::Sin(A0), 0), D1(FMath::Cos(A1), FMath::Sin(A1), 0);
            const int32 B = Trunk.V.Num();
            const FVector Top(0, 0, TrunkH + CrownH * 0.4f);
            Trunk.V.Append({Base + D0 * TR - FVector(0, 0, 40), Base + D1 * TR - FVector(0, 0, 40),
                            Base + D0 * TR * 0.55f + Top, Base + D1 * TR * 0.55f + Top});
            Trunk.N.Append({D0, D1, D0, D1});
            for (int32 J = 0; J < 4; ++J) { Trunk.C.Add(FColor(86, 66, 50)); Trunk.UV.Add(FVector2D::ZeroVector); }
            Tri(Trunk, B, B + 1, B + 2);
            Tri(Trunk, B + 1, B + 3, B + 2);
        }
        const FVector Center = Base + FVector(0, 0, TrunkH + CrownH * 0.45f);
        const FVector Ext(Radius, Radius, CrownH * 0.58f);

        // jádro koruny: nepravidelný dvacetistěn, aby strom neprosvítal
        static const float P = 1.618034f;
        static const FVector Ico[12] = {
            {-1, P, 0}, {1, P, 0}, {-1, -P, 0}, {1, -P, 0}, {0, -1, P}, {0, 1, P},
            {0, -1, -P}, {0, 1, -P}, {P, 0, -1}, {P, 0, 1}, {-P, 0, -1}, {-P, 0, 1}};
        static const int32 Faces[60] = {
            0, 11, 5, 0, 5, 1, 0, 1, 7, 0, 7, 10, 0, 10, 11, 1, 5, 9, 5, 11, 4, 11, 10, 2, 10, 7, 6, 7, 1, 8,
            3, 9, 4, 3, 4, 2, 3, 2, 6, 3, 6, 8, 3, 8, 9, 4, 9, 5, 2, 4, 11, 6, 2, 10, 8, 6, 7, 9, 8, 1};
        const float Core = bFine ? 0.5f : 0.7f;
        const int32 CoreBase = S.V.Num();
        for (int32 I = 0; I < 12; ++I)
        {
            const FVector D = Ico[I].GetSafeNormal();
            S.V.Add(Center + D * Ext * (Core * (0.8f + 0.4f * Rnd.FRand())));
            S.N.Add((D + FVector(0, 0, 0.35f)).GetSafeNormal());
            S.C.Add(Shaded(0.55f + 0.2f * FMath::Max(0.f, (float)D.Z)));
            S.UV.Add(FVector2D::ZeroVector);
        }
        for (int32 I = 0; I < 60; I += 3)
        {
            Tri(S, CoreBase + Faces[I], CoreBase + Faces[I + 2], CoreBase + Faces[I + 1]);
        }

        // listí: karty rozmístěné po koruně rovnoměrně (zlatý úhel) s náhodným rozhozem
        const int32 Cards = bFine ? 46 : 12;
        const float Size = Radius * (bFine ? 0.42f : 0.72f);
        for (int32 K = 0; K < Cards; ++K)
        {
            const float Z = 1.f - 2.f * (K + 0.5f) / Cards;
            const float Ring = FMath::Sqrt(FMath::Max(0.f, 1.f - Z * Z));
            const float A = K * 2.39996f + Rnd.FRand() * 0.6f;
            const FVector D(FMath::Cos(A) * Ring, FMath::Sin(A) * Ring, Z);
            const FVector At = Center + D * Ext * Rnd.FRandRange(0.68f, 0.98f);
            const FVector Face = (D + Rnd.GetUnitVector() * 0.7f).GetSafeNormal();
            FVector U, V;
            Face.FindBestAxisVectors(U, V);
            const float Turn = Rnd.FRand() * 2.f * PI;
            const FVector Right = (U * FMath::Cos(Turn) + V * FMath::Sin(Turn)) * Size;
            const FVector Up = FVector::CrossProduct(Face, Right).GetSafeNormal() * Size;
            const FVector Normal = (D + FVector(0, 0, 0.45f)).GetSafeNormal();
            const FColor Col = Shaded(0.85f + 0.35f * FMath::Max(0.f, (float)D.Z) + 0.3f * Rnd.FRand());
            const int32 B = L.V.Num();
            L.V.Append({At - Right - Up, At + Right - Up, At + Right + Up, At - Right + Up});
            L.UV.Append({FVector2D(0, 1), FVector2D(1, 1), FVector2D(1, 0), FVector2D(0, 0)});
            for (int32 J = 0; J < 4; ++J) { L.N.Add(Normal); L.C.Add(Col); }
            // obě strany karty se stejnou normálou ven z koruny, ať rub není černý
            Tri(L, B, B + 1, B + 2);
            Tri(L, B, B + 2, B + 3);
            Tri(L, B, B + 2, B + 1);
            Tri(L, B, B + 3, B + 2);
        }
    }

    /** Svislý lem pod okrajem mřížky, aby mezi dlaždicemi nebyly škvíry. */
    void AddSkirt(FTVASection& S, int32 N, float Depth)
    {
        auto Edge = [&](int32 Start, int32 Stride, bool bFlip)
        {
            int32 Prev = -1;
            for (int32 K = 0; K < N; ++K)
            {
                const int32 Top = Start + K * Stride;
                const int32 B = S.V.Num();
                const FVector TopV = S.V[Top];
                const FVector2D TopUV = S.UV[Top];
                const FColor TopC = S.C[Top];
                S.V.Add(TopV - FVector(0, 0, Depth));
                S.N.Add(FVector::UpVector);
                S.UV.Add(TopUV);
                S.C.Add(TopC);
                if (K)
                {
                    const int32 PT = Top - Stride, PB = Prev;
                    if (bFlip) { Tri(S, PT, Top, PB); Tri(S, PB, Top, B); }
                    else { Tri(S, PT, PB, Top); Tri(S, PB, B, Top); }
                }
                Prev = B;
            }
        };
        Edge(0, 1, false);
        Edge((N - 1) * N, 1, true);
        Edge(0, N, true);
        Edge(N - 1, N, false);
    }

    void AddGrid(FTVASection& S, const TArray<float>& H, int32 N, float Step, TFunctionRef<FVector2D(float, float)> UV)
    {
        for (int32 J = 0; J < N; ++J)
        {
            for (int32 I = 0; I < N; ++I)
            {
                S.V.Add(FVector(I * Step, J * Step, H[J * N + I]));
                const float DX = H[J * N + FMath::Min(I + 1, N - 1)] - H[J * N + FMath::Max(I - 1, 0)];
                const float DY = H[FMath::Min(J + 1, N - 1) * N + I] - H[FMath::Max(J - 1, 0) * N + I];
                S.N.Add(FVector(-DX, -DY, 2 * Step).GetSafeNormal());
                S.UV.Add(UV(I * Step, J * Step));
                S.C.Add(FColor::White);
            }
        }
        for (int32 J = 0; J + 1 < N; ++J)
        {
            for (int32 I = 0; I + 1 < N; ++I)
            {
                const int32 A = J * N + I, B = A + 1, C = A + N, D = C + 1;
                Tri(S, A, C, D);
                Tri(S, A, D, B);
            }
        }
    }
}

ATVACity::ATVACity()
{
    PrimaryActorTick.bCanEverTick = true;
    RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    RootComponent->SetMobility(EComponentMobility::Static);
}

bool ATVACity::EnsureMeta()
{
    FModuleManager::LoadModuleChecked<IImageWrapperModule>("ImageWrapper");
    if (!Meta.bValid)
    {
        if (!TVAData::LoadCity(Meta))
        {
            UE_LOG(LogTVA, Error, TEXT("Chybí data mapy (Content/Data/map). Spusť Tools/build_map.py."));
            return false;
        }
        Known.Append(Meta.Keys);
    }
    auto Mat = [](const TCHAR* Name)
    {
        return LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("/Game/Generated/%s.%s"), Name, Name));
    };
    MatTerrain = Mat(TEXT("M_Terrain"));
    MatWall = Mat(TEXT("M_Wall"));
    MatRoof = Mat(TEXT("M_Roof"));
    MatFlat = Mat(TEXT("M_Flat"));
    MatWater = Mat(TEXT("M_Water"));
    MatRoad = Mat(TEXT("M_Road"));
    MatLeaf = Mat(TEXT("M_Leaf"));
    if (!FarTexture)
    {
        int32 Size = 0;
        TArray<TArray<uint8>> Mips;
        if (DecodeJpeg(TVAData::Dir() / TEXT("map/far.jpg"), Size, Mips))
        {
            FarTexture = MakeTexture(Size, Mips);
        }
    }
    return true;
}

void ATVACity::BeginPlay()
{
    Super::BeginPlay();
    if (EnsureMeta())
    {
        LoadFar();
    }
}

FIntPoint ATVACity::KeyAt(const FVector2D& Pos) const
{
    const double S = Meta.TileSize * 100.0;
    return FIntPoint(FMath::FloorToInt(Pos.X / S), FMath::FloorToInt(Pos.Y / S));
}

UTexture2D* ATVACity::GetTileTexture(const FIntPoint& Key) const
{
    UTexture2D* const* T = Textures.Find(Key);
    return T ? *T : nullptr;
}

/** Rozdělí velké vrstvy na kusy nejvýš po MaxTris trojúhelnících. */
static void SplitSections(TArray<FTVASection>& Sections, int32 MaxTris)
{
    TArray<FTVASection> Out;
    for (FTVASection& Sec : Sections)
    {
        if (Sec.I.Num() <= MaxTris * 3)
        {
            if (Sec.I.Num()) { Out.Add(MoveTemp(Sec)); }
            continue;
        }
        TArray<int32> Map;
        Map.Init(INDEX_NONE, Sec.V.Num());
        for (int32 First = 0; First < Sec.I.Num(); First += MaxTris * 3)
        {
            FTVASection& Part = Out.AddDefaulted_GetRef();
            Part.Mat = Sec.Mat;
            TArray<int32> Used;
            const int32 End = FMath::Min(First + MaxTris * 3, Sec.I.Num());
            for (int32 J = First; J < End; ++J)
            {
                const int32 V = Sec.I[J];
                if (Map[V] == INDEX_NONE)
                {
                    Map[V] = Part.V.Add(Sec.V[V]);
                    Part.N.Add(Sec.N[V]);
                    Part.UV.Add(Sec.UV[V]);
                    Part.C.Add(Sec.C[V]);
                    Used.Add(V);
                }
                Part.I.Add(Map[V]);
            }
            for (int32 V : Used) { Map[V] = INDEX_NONE; }
        }
    }
    Sections = MoveTemp(Out);
}

TSharedPtr<FTVATileData> ATVACity::ReadTile(const FString& Dir, FIntPoint Key, double TileSize, double Margin, bool bTexture)
{
    TSharedPtr<FTVATileData> D = MakeShared<FTVATileData>();
    D->Key = Key;
    TArray<uint8> Raw;
    if (!Unpack(Dir / FString::Printf(TEXT("tiles/t_%d_%d.bin"), Key.X, Key.Y), Raw))
    {
        return D;
    }
    if (bTexture)
    {
        DecodeJpeg(Dir / FString::Printf(TEXT("tex/t_%d_%d.jpg"), Key.X, Key.Y), D->TexSize, D->Mips);
    }

    FReader R(Raw);
    const float X0 = R.Get<float>() * 100.f, Y0 = R.Get<float>() * 100.f;
    D->N = R.Get<uint32>();
    D->Step = R.Get<float>() * 100.f;
    if (D->N < 2 || D->N > 1024)
    {
        return D;
    }
    D->H.SetNumUninitialized(D->N * D->N);
    R.Raw(D->H.GetData(), D->H.Num() * sizeof(float));
    for (float& H : D->H)
    {
        H *= 100.f;
    }

    // terén
    {
        FTVASection& S = D->Sections.AddDefaulted_GetRef();
        S.Mat = 0;
        const double Span = (TileSize + 2 * Margin) * 100.0, M = Margin * 100.0;
        AddGrid(S, D->H, D->N, D->Step, [&](float X, float Y) { return FVector2D((X + M) / Span, (Y + M) / Span); });
        AddSkirt(S, D->N, 800.f);
    }

    const uint32 NumSec = R.Get<uint32>();
    for (uint32 K = 0; K < NumSec && R.bOk && K < 16; ++K)
    {
        const uint32 Mat = R.Get<uint32>(), NV = R.Get<uint32>(), NI = R.Get<uint32>();
        if ((int64)NV * (int64)sizeof(FPackedVertex) + (int64)NI * 4 > (int64)(R.End - R.P))
        {
            R.bOk = false;
            break;
        }
        FTVASection& S = D->Sections.AddDefaulted_GetRef();
        S.Mat = Mat;
        S.V.SetNumUninitialized(NV);
        S.N.SetNumUninitialized(NV);
        S.UV.SetNumUninitialized(NV);
        S.C.SetNumUninitialized(NV);
        for (uint32 V = 0; V < NV; ++V)
        {
            const FPackedVertex P = R.Get<FPackedVertex>();
            S.V[V] = FVector(P.X * 100.f, P.Y * 100.f, P.Z * 100.f);
            S.N[V] = FVector(P.NX, P.NY, P.NZ).GetSafeNormal();
            S.UV[V] = FVector2D(P.U, P.V);
            S.C[V] = FColor(P.R, P.G, P.B, P.A);
        }
        S.I.SetNumUninitialized(NI);
        R.Raw(S.I.GetData(), NI * sizeof(int32));
    }

    const uint32 NumTrees = R.Get<uint32>();
    if (NumTrees && (int64)NumTrees * 20 <= R.End - R.P)
    {
        FTVASection S, Leaves, Trunks;
        S.Mat = 5;
        Leaves.Mat = 6;
        Trunks.Mat = 7;
        for (uint32 T = 0; T < NumTrees; ++T)
        {
            const float X = R.Get<float>() * 100.f, Y = R.Get<float>() * 100.f, Z = R.Get<float>() * 100.f;
            const float H = R.Get<float>() * 100.f, Rad = R.Get<float>() * 100.f;
            AddTree(S, Leaves, Trunks, FVector(X, Y, Z), H, Rad, (int32)(FMath::Abs(X * 7 + Y * 13)) % 1009, NumTrees < 900);
        }
        D->Sections.Add(MoveTemp(S));
        D->Sections.Add(MoveTemp(Leaves));
        D->Sections.Add(MoveTemp(Trunks));
    }

    const uint32 NumStreets = R.Get<uint32>();
    for (uint32 K = 0; K < NumStreets && R.bOk; ++K)
    {
        const uint16 Len = R.Get<uint16>();
        TArray<ANSICHAR> Name;
        Name.SetNumZeroed(Len + 1);
        R.Raw(Name.GetData(), Len);
        FTVAStreet& S = D->Streets.AddDefaulted_GetRef();
        S.Name = UTF8_TO_TCHAR(Name.GetData());
        const uint32 NP = R.Get<uint32>();
        for (uint32 P = 0; P < NP && R.bOk; ++P)
        {
            const float X = R.Get<float>() * 100.f, Y = R.Get<float>() * 100.f;
            S.Pts.Add(FVector2D(X0 + X, Y0 + Y));
        }
    }
    SplitSections(D->Sections, 8000);
    D->bValid = R.bOk;
    if (!R.bOk)
    {
        UE_LOG(LogTVA, Error, TEXT("Poškozená dlaždice %d,%d"), Key.X, Key.Y);
    }
    return D;
}

bool ATVACity::BeginTile(const TSharedPtr<FTVATileData>& Data, bool bSyncCollision)
{
    if (!Data.IsValid() || !Data->bValid || Loaded.Contains(Data->Key))
    {
        return false;
    }
    Building = Data;
    BuildStep = 0;
    bBuildSync = bSyncCollision;
    BuildRoot = nullptr;
    BuildTexture = MakeTexture(Data->TexSize, Data->Mips);
    return true;
}

void ATVACity::StepTile()
{
    const FIntPoint Key = Building->Key;
    const double S = Meta.TileSize * 100.0;
    const FTVASection& Sec = Building->Sections[BuildStep];

    UProceduralMeshComponent* Mesh = NewObject<UProceduralMeshComponent>(this, NAME_None, RF_Transient);
    Mesh->SetupAttachment(BuildRoot ? static_cast<USceneComponent*>(BuildRoot) : RootComponent);
    Mesh->SetMobility(EComponentMobility::Movable);
    Mesh->bUseAsyncCooking = !bBuildSync;
    Mesh->SetRelativeLocation(BuildRoot ? FVector::ZeroVector : FVector(Key.X * S, Key.Y * S, 0));
    Mesh->SetCollisionProfileName(TEXT("BlockAll"));
    Mesh->SetVisibility(false); // ukáže se až celá dlaždice, do té doby je vidět vzdálený model
    Mesh->RegisterComponent();
    if (!BuildRoot)
    {
        BuildRoot = Mesh;
    }

    auto Textured = [&](UMaterialInterface* Base) -> UMaterialInterface*
    {
        if (!Base || !BuildTexture)
        {
            return Base;
        }
        UMaterialInstanceDynamic* M = UMaterialInstanceDynamic::Create(Base, Mesh);
        M->SetTextureParameterValue(TEXT("Ortho"), BuildTexture);
        return M;
    };
    // 7 = kmeny stromů // i silnice a chodníky, ať se po nich chodí a jezdí, ne skrz ně
    const bool bCollide = Sec.Mat <= 3 || Sec.Mat == 7;
    Mesh->CreateMeshSection(0, Sec.V, Sec.I, Sec.N, Sec.UV, Sec.C, TArray<FProcMeshTangent>(), bCollide);
    UMaterialInterface* Mats[8] = {MatTerrain, MatWall, MatRoof, MatRoad ? MatRoad : MatFlat, MatWater,
                                   MatFlat, MatLeaf ? MatLeaf : MatFlat, MatFlat};
    if (Sec.Mat >= 0 && Sec.Mat < 8 && Mats[Sec.Mat])
    {
        Mesh->SetMaterial(0, Sec.Mat == 0 || Sec.Mat == 2 ? Textured(Mats[Sec.Mat]) : Mats[Sec.Mat]);
    }
    ++BuildStep;
}

void ATVACity::FinishTile()
{
    const FIntPoint Key = Building->Key;
    if (BuildRoot)
    {
        BuildRoot->SetVisibility(true, true);
        Loaded.Add(Key, BuildRoot);
        if (BuildTexture)
        {
            Textures.Add(Key, BuildTexture);
        }
        Building->Sections.Empty();
        Building->Mips.Empty();
        Info.Add(Key, Building);
        SetFarVisible(Key, false);
    }
    Building.Reset();
    BuildRoot = nullptr;
    BuildTexture = nullptr;
}

void ATVACity::ApplyTile(const TSharedPtr<FTVATileData>& Data, bool bSyncCollision)
{
    // rozestavěná dlaždice se nejdřív dokončí
    while (Building.IsValid())
    {
        if (BuildStep < Building->Sections.Num()) { StepTile(); } else { FinishTile(); }
    }
    if (BeginTile(Data, bSyncCollision))
    {
        while (BuildStep < Building->Sections.Num()) { StepTile(); }
        FinishTile();
    }
}

void ATVACity::UnloadTile(const FIntPoint& Key)
{
    if (UProceduralMeshComponent** M = Loaded.Find(Key))
    {
        TArray<USceneComponent*> Parts;
        (*M)->GetChildrenComponents(true, Parts);
        for (USceneComponent* Child : Parts)
        {
            Child->DestroyComponent();
        }
        (*M)->DestroyComponent();
        Loaded.Remove(Key);
    }
    Textures.Remove(Key);
    Info.Remove(Key);
    SetFarVisible(Key, true);
}

void ATVACity::LoadImmediate(const FVector& Pos, float Radius)
{
    if (!EnsureMeta())
    {
        return;
    }
    const double S = Meta.TileSize * 100.0;
    const FVector2D P(Pos);
    const int32 R = FMath::CeilToInt(Radius / S);
    const FIntPoint C = KeyAt(P);
    for (int32 DY = -R; DY <= R; ++DY)
    {
        for (int32 DX = -R; DX <= R; ++DX)
        {
            const FIntPoint Key(C.X + DX, C.Y + DY);
            const FVector2D Near(FMath::Clamp(P.X, Key.X * S, (Key.X + 1) * S), FMath::Clamp(P.Y, Key.Y * S, (Key.Y + 1) * S));
            if (Known.Contains(Key) && !Loaded.Contains(Key) && FVector2D::Distance(Near, P) <= Radius)
            {
                ApplyTile(ReadTile(TVAData::Dir() / TEXT("map"), Key, Meta.TileSize, Meta.TexMargin), true);
            }
        }
    }
}

void ATVACity::Preview()
{
    TArray<FIntPoint> Keys;
    Loaded.GetKeys(Keys);
    for (const FIntPoint& K : Keys)
    {
        UnloadTile(K);
    }
    LoadImmediate(GetActorLocation(), PreviewRadius);
}

int32 ATVACity::Missing(const FVector& Pos) const
{
    if (!Meta.bValid)
    {
        return 0;
    }
    const double S = Meta.TileSize * 100.0;
    const FVector2D P(Pos);
    const int32 R = FMath::CeilToInt(LoadRadius / S);
    const FIntPoint C = KeyAt(P);
    int32 Count = FarLeft > 0 ? 1 : 0;
    for (int32 DY = -R; DY <= R; ++DY)
    {
        for (int32 DX = -R; DX <= R; ++DX)
        {
            const FIntPoint Key(C.X + DX, C.Y + DY);
            const FVector2D Near(FMath::Clamp(P.X, Key.X * S, (Key.X + 1) * S), FMath::Clamp(P.Y, Key.Y * S, (Key.Y + 1) * S));
            Count += Known.Contains(Key) && !Loaded.Contains(Key) && FVector2D::Distance(Near, P) <= LoadRadius;
        }
    }
    return Count;
}

void ATVACity::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (!Meta.bValid || !GetWorld() || !GetWorld()->IsGameWorld())
    {
        return;
    }
    BuildFarSome(40);

    FVector Focus = FVector::ZeroVector;
    if (APlayerController* PC = GetWorld()->GetFirstPlayerController())
    {
        FRotator Rot;
        PC->GetPlayerViewPoint(Focus, Rot);
        if (PC->GetPawn())
        {
            Focus = PC->GetPawn()->GetActorLocation();
        }
    }
    const FVector2D P(Focus);
    const double S = Meta.TileSize * 100.0;
    auto Dist = [&](const FIntPoint& K)
    {
        const FVector2D Near(FMath::Clamp(P.X, K.X * S, (K.X + 1) * S), FMath::Clamp(P.Y, K.Y * S, (K.Y + 1) * S));
        return FVector2D::Distance(Near, P);
    };

    // skládání po kusech: za snímek jen tolik, kolik se vejde do 3 ms
    if (!Building.IsValid())
    {
        TSharedPtr<FTVATileData> Data;
        if (Ready.Dequeue(Data))
        {
            if (Dist(Data->Key) <= LoadRadius + S * 0.5)
            {
                FTVAPerfScope Perf(FTVAPerf::Tiles);
                BeginTile(Data, false);
            }
            if (!Building.IsValid())
            {
                Pending.Remove(Data->Key);
            }
        }
    }
    else
    {
        FTVAPerfScope Perf(FTVAPerf::Tiles);
        const double Until = FPlatformTime::Seconds() + 0.003;
        while (BuildStep < Building->Sections.Num())
        {
            StepTile();
            if (FPlatformTime::Seconds() > Until) { break; }
        }
        if (BuildStep >= Building->Sections.Num())
        {
            Pending.Remove(Building->Key);
            FinishTile();
        }
    }

    TArray<FIntPoint> Drop;
    for (const auto& Pair : Loaded)
    {
        if (Dist(Pair.Key) > LoadRadius + S * 0.6)
        {
            Drop.Add(Pair.Key);
        }
    }
    if (Drop.Num())
    {
        UnloadTile(Drop[0]);
    }

    if (Pending.Num() >= 3)
    {
        return;
    }
    const FIntPoint C = KeyAt(P);
    const int32 R = FMath::CeilToInt(LoadRadius / S);
    FIntPoint Best;
    double BestD = TNumericLimits<double>::Max();
    for (int32 DY = -R; DY <= R; ++DY)
    {
        for (int32 DX = -R; DX <= R; ++DX)
        {
            const FIntPoint Key(C.X + DX, C.Y + DY);
            const double D = Dist(Key);
            if (D <= LoadRadius && D < BestD && Known.Contains(Key) && !Loaded.Contains(Key) && !Pending.Contains(Key))
            {
                BestD = D;
                Best = Key;
            }
        }
    }
    if (BestD < TNumericLimits<double>::Max())
    {
        Pending.Add(Best);
        const FString Dir = TVAData::Dir() / TEXT("map");
        const double Size = Meta.TileSize, Margin = Meta.TexMargin;
        TWeakObjectPtr<ATVACity> Weak(this);
        Async(EAsyncExecution::ThreadPool, [Weak, Dir, Best, Size, Margin]()
        {
            TSharedPtr<FTVATileData> Tile = ReadTile(Dir, Best, Size, Margin);
            AsyncTask(ENamedThreads::GameThread, [Weak, Tile]()
            {
                if (ATVACity* City = Weak.Get())
                {
                    City->Ready.Enqueue(Tile);
                }
            });
        });
    }
}

void ATVACity::LoadFar()
{
    if (!Unpack(TVAData::Dir() / TEXT("map/far.bin"), FarRaw) || FarRaw.Num() < 4)
    {
        return;
    }
    FMemory::Memcpy(&FarLeft, FarRaw.GetData(), 4);
    FarTotal = FarLeft;
    FarOffset = 4;
    UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Generated/M_Terrain.M_Terrain"));
    if (Base && FarTexture)
    {
        UMaterialInstanceDynamic* M = UMaterialInstanceDynamic::Create(Base, this);
        M->SetTextureParameterValue(TEXT("Ortho"), FarTexture);
        MatFar = M;
    }
}

float ATVACity::FarProgress() const
{
    return FarTotal ? 1.f - (float)FarLeft / FarTotal : 1.f;
}

void ATVACity::SetFarVisible(const FIntPoint& Key, bool bVisible)
{
    if (UProceduralMeshComponent** M = Far.Find(Key))
    {
        (*M)->SetVisibility(bVisible);
    }
}

void ATVACity::BuildFarSome(int32 Count)
{
    if (!FarLeft)
    {
        return;
    }
    FReader R(FarRaw, FarOffset);
    const double S = Meta.TileSize * 100.0;
    for (; Count > 0 && FarLeft > 0 && R.bOk; --Count, --FarLeft)
    {
        const int32 TX = R.Get<int32>(), TY = R.Get<int32>();
        const FIntPoint Key(TX, TY);
        TArray<float> H;
        H.SetNumUninitialized(121);
        R.Raw(H.GetData(), 121 * sizeof(float));
        for (float& V : H)
        {
            V *= 100.f;
        }

        FTVASection Ground, Walls, Roofs;
        const double FX = Meta.FarOrigin.X * 100.0, FY = Meta.FarOrigin.Y * 100.0, FS = Meta.FarSize * 100.0;
        AddGrid(Ground, H, 11, (float)(S / 10.0), [&](float X, float Y)
        {
            return FVector2D((TX * S + X - FX) / FS, (TY * S + Y - FY) / FS);
        });
        AddSkirt(Ground, 11, 2500.f);

        const uint32 NB = R.Get<uint32>();
        for (uint32 B = 0; B < NB && R.bOk; ++B)
        {
            const float CX = R.Get<float>() * 100.f - (float)(TX * S), CY = R.Get<float>() * 100.f - (float)(TY * S);
            const float Z0 = R.Get<float>() * 100.f - 200.f, Z1 = R.Get<float>() * 100.f;
            const float HW = R.Get<float>() * 100.f, HL = R.Get<float>() * 100.f, Yaw = R.Get<float>();
            uint8 Col[4];
            R.Raw(Col, 4);
            const FVector AX(FMath::Cos(Yaw), FMath::Sin(Yaw), 0), AY(-AX.Y, AX.X, 0);
            const FVector C(CX, CY, 0);
            const FVector Corner[4] = {C - AX * HW - AY * HL, C + AX * HW - AY * HL, C + AX * HW + AY * HL, C - AX * HW + AY * HL};
            for (int32 E = 0; E < 4; ++E)
            {
                const FVector A = Corner[E], Bn = Corner[(E + 1) % 4];
                const FVector Normal = FVector::CrossProduct(Bn - A, FVector::UpVector).GetSafeNormal();
                const float Len = FVector::Dist(A, Bn) / 100.f, Tall = (Z1 - Z0) / 100.f - 2.f;
                const int32 I0 = Walls.V.Num();
                Walls.V.Append({A + FVector(0, 0, Z0), Bn + FVector(0, 0, Z0), A + FVector(0, 0, Z1), Bn + FVector(0, 0, Z1)});
                Walls.N.Append({Normal, Normal, Normal, Normal});
                Walls.UV.Append({FVector2D(0, -2), FVector2D(Len, -2), FVector2D(0, Tall), FVector2D(Len, Tall)});
                for (int32 J = 0; J < 4; ++J) { Walls.C.Add(FColor(Col[0], Col[1], Col[2])); }
                Tri(Walls, I0, I0 + 2, I0 + 1);
                Tri(Walls, I0 + 1, I0 + 2, I0 + 3);
            }
            const int32 I0 = Roofs.V.Num();
            for (int32 E = 0; E < 4; ++E)
            {
                Roofs.V.Add(Corner[E] + FVector(0, 0, Z1));
                Roofs.N.Add(FVector::UpVector);
                Roofs.UV.Add(FVector2D::ZeroVector);
                Roofs.C.Add(FColor(128, 112, 104));
            }
            Tri(Roofs, I0, I0 + 3, I0 + 2);
            Tri(Roofs, I0, I0 + 2, I0 + 1);
        }
        FarHeights.Add(Key, MoveTemp(H));

        UProceduralMeshComponent* Mesh = NewObject<UProceduralMeshComponent>(this, NAME_None, RF_Transient);
        Mesh->SetupAttachment(RootComponent);
        Mesh->SetMobility(EComponentMobility::Movable);
        Mesh->SetRelativeLocation(FVector(TX * S, TY * S, 0));
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mesh->SetCastShadow(false);
        Mesh->RegisterComponent();
        int32 Index = 0;
        auto AddSec = [&](const FTVASection& Sec, UMaterialInterface* M)
        {
            if (Sec.V.Num())
            {
                Mesh->CreateMeshSection(Index, Sec.V, Sec.I, Sec.N, Sec.UV, Sec.C, TArray<FProcMeshTangent>(), false);
                Mesh->SetMaterial(Index++, M);
            }
        };
        AddSec(Ground, MatFar ? MatFar : MatTerrain);
        AddSec(Walls, MatWall);
        AddSec(Roofs, MatFlat);
        Mesh->SetVisibility(!Loaded.Contains(Key));
        Far.Add(Key, Mesh);
    }
    FarOffset = R.P - FarRaw.GetData();
    if (!R.bOk)
    {
        FarLeft = 0;
    }
    if (!FarLeft)
    {
        FarRaw.Empty();
    }
}

bool ATVACity::HeightAt(const FVector2D& Pos, float& OutZ) const
{
    const FIntPoint Key = KeyAt(Pos);
    const double S = Meta.TileSize * 100.0;
    const TArray<float>* H = nullptr;
    int32 N = 11;
    float Step = (float)(S / 10.0);
    if (const TSharedPtr<FTVATileData>* D = Info.Find(Key))
    {
        H = &(*D)->H;
        N = (*D)->N;
        Step = (*D)->Step;
    }
    else
    {
        H = FarHeights.Find(Key);
    }
    if (!H)
    {
        return false;
    }
    const float X = (float)(Pos.X - Key.X * S) / Step, Y = (float)(Pos.Y - Key.Y * S) / Step;
    const int32 I = FMath::Clamp(FMath::FloorToInt(X), 0, N - 2), J = FMath::Clamp(FMath::FloorToInt(Y), 0, N - 2);
    const float FX = FMath::Clamp(X - I, 0.f, 1.f), FY = FMath::Clamp(Y - J, 0.f, 1.f);
    const float H00 = (*H)[J * N + I], H10 = (*H)[J * N + I + 1], H01 = (*H)[(J + 1) * N + I], H11 = (*H)[(J + 1) * N + I + 1];
    OutZ = FY > FX ? H00 + (H11 - H01) * FX + (H01 - H00) * FY : H00 + (H10 - H00) * FX + (H11 - H10) * FY;
    return true;
}

bool ATVACity::NearestRoad(const FVector2D& Pos, double MaxDist, FVector2D& Out, FVector2D& OutDir) const
{
    const FIntPoint C = KeyAt(Pos);
    double Best = MaxDist;
    bool bFound = false;
    for (int32 DY = -1; DY <= 1; ++DY)
    {
        for (int32 DX = -1; DX <= 1; ++DX)
        {
            const TSharedPtr<FTVATileData>* D = Info.Find(FIntPoint(C.X + DX, C.Y + DY));
            if (!D)
            {
                continue;
            }
            for (const FTVAStreet& S : (*D)->Streets)
            {
                for (int32 I = 0; I + 1 < S.Pts.Num(); ++I)
                {
                    const FVector2D P = FMath::ClosestPointOnSegment2D(Pos, S.Pts[I], S.Pts[I + 1]);
                    const double Dist = FVector2D::Distance(Pos, P);
                    if (Dist < Best)
                    {
                        Best = Dist;
                        Out = P;
                        OutDir = (S.Pts[I + 1] - S.Pts[I]).GetSafeNormal();
                        bFound = true;
                    }
                }
            }
        }
    }
    return bFound;
}

FString ATVACity::StreetAt(const FVector2D& Pos) const
{
    const FIntPoint C = KeyAt(Pos);
    double Best = 3500.0;
    const FString* Name = nullptr;
    for (int32 DY = -1; DY <= 1; ++DY)
    {
        for (int32 DX = -1; DX <= 1; ++DX)
        {
            const TSharedPtr<FTVATileData>* D = Info.Find(FIntPoint(C.X + DX, C.Y + DY));
            if (!D)
            {
                continue;
            }
            for (const FTVAStreet& S : (*D)->Streets)
            {
                for (int32 I = 0; I + 1 < S.Pts.Num(); ++I)
                {
                    const double Dist = FVector2D::Distance(Pos, FMath::ClosestPointOnSegment2D(Pos, S.Pts[I], S.Pts[I + 1]));
                    if (Dist < Best)
                    {
                        Best = Dist;
                        Name = &S.Name;
                    }
                }
            }
        }
    }
    return Name ? *Name : FString();
}

namespace
{
    bool PickStreetPoint(ATVACity& City, const FString& Street, const FTVADistrict& District, int32 Seed,
                         TFunctionRef<void(TArray<TPair<FVector2D, FVector2D>>&)> Collect, FVector2D& Out, FVector2D& OutDir)
    {
        TArray<TPair<FVector2D, FVector2D>> Found;
        Collect(Found);
        if (!Found.Num())
        {
            return false;
        }
        FRandomStream Rand(Seed);
        const auto& P = Found[Rand.RandRange(0, Found.Num() - 1)];
        Out = P.Key;
        OutDir = P.Value;
        return true;
    }
}

bool ATVACity::FindStreetPoint(const FString& Street, const FTVADistrict& District, int32 Seed, FVector2D& Out, FVector2D& OutDir)
{
    if (!EnsureMeta() || District.Rings.Num() == 0)
    {
        return false;
    }
    FBox2D Box(ForceInit);
    for (const auto& Ring : District.Rings)
    {
        for (const FVector2D& P : Ring)
        {
            Box += P;
        }
    }
    const FIntPoint A = KeyAt(Box.Min), B = KeyAt(Box.Max);
    auto Collect = [&](TArray<TPair<FVector2D, FVector2D>>& Found)
    {
        for (int32 Y = A.Y; Y <= B.Y; ++Y)
        {
            for (int32 X = A.X; X <= B.X; ++X)
            {
                const FIntPoint Key(X, Y);
                if (!Known.Contains(Key))
                {
                    continue;
                }
                TSharedPtr<FTVATileData> D = Info.FindRef(Key);
                if (!D.IsValid())
                {
                    D = ReadTile(TVAData::Dir() / TEXT("map"), Key, Meta.TileSize, Meta.TexMargin, false);
                }
                for (const FTVAStreet& S : D->Streets)
                {
                    if (!Street.IsEmpty() && S.Name != Street)
                    {
                        continue;
                    }
                    for (int32 I = 0; I + 1 < S.Pts.Num(); ++I)
                    {
                        const FVector2D Mid = (S.Pts[I] + S.Pts[I + 1]) * 0.5;
                        if (District.Contains(Mid))
                        {
                            Found.Add({Mid, (S.Pts[I + 1] - S.Pts[I]).GetSafeNormal()});
                        }
                    }
                }
            }
        }
    };
    return PickStreetPoint(*this, Street, District, Seed, Collect, Out, OutDir);
}

bool ATVACity::FindAnyStreetPoint(const FTVADistrict& District, int32 Seed, FVector2D& Out, FVector2D& OutDir)
{
    return FindStreetPoint(FString(), District, Seed, Out, OutDir);
}
