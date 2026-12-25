#include "TVATraffic.h"

#include "TVADrive.h"
#include "TVATransit.h"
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
    constexpr double CellSize = 25000.0;

    FIntPoint CellOf(const FVector2D& P)
    {
        return FIntPoint(FMath::FloorToInt(P.X / CellSize), FMath::FloorToInt(P.Y / CellSize));
    }

    UStaticMesh* LoadCarMesh(const FString& Fbx)
    {
        const FString Name = TEXT("SM_") + FPaths::GetBaseFilename(Fbx);
        UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Auta/%s.%s"), *Name, *Name), nullptr, LOAD_NoWarn);
        if (M)
        {
            M->AddToRoot(); // modely drží hra po celou dobu, ať se za jízdy nenačítají
        }
        return M;
    }

    UStaticMeshComponent* Add(AActor* Owner, UStaticMesh* Mesh, bool bShadow)
    {
        UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Owner);
        C->SetStaticMesh(Mesh);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetMobility(EComponentMobility::Movable);
        C->SetCastShadow(bShadow);
        C->SetupAttachment(Owner->GetRootComponent());
        C->RegisterComponent();
        C->SetVisibility(false);
        return C;
    }
}

bool FTVATraffic::Load(const FString& DataDir, const FTVADrive* InDrive)
{
    Types.Reset();
    Paints.Reset();
    Drive = InDrive;
    FString Text;
    TSharedPtr<FJsonObject> Root;
    if (!Drive || !Drive->Loaded() || !FFileHelper::LoadFileToString(Text, *(DataDir / TEXT("auta/katalog.json"))) ||
        !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root.IsValid())
    {
        return false;
    }
    for (const auto& V : Root->GetArrayField(TEXT("barvy")))
    {
        const TSharedPtr<FJsonObject> B = V->AsObject();
        const FColor Hex = FColor::FromHex(B->GetStringField(TEXT("barva")));
        Paints.Add({FLinearColor(Hex), static_cast<float>(B->GetNumberField(TEXT("vaha")))});
    }
    for (const auto& V : Root->GetArrayField(TEXT("auta")))
    {
        const TSharedPtr<FJsonObject> A = V->AsObject();
        FType T;
        T.Body = LoadCarMesh(A->GetStringField(TEXT("fbx")));
        T.Lod1 = LoadCarMesh(A->GetStringField(TEXT("lod1")));
        T.Lod2 = LoadCarMesh(A->GetStringField(TEXT("lod2")));
        T.Wheel = LoadCarMesh(A->GetStringField(TEXT("kolo")));
        if (!T.Body || !T.Lod1 || !T.Lod2 || !T.Wheel)
        {
            continue;
        }
        T.Length = A->GetNumberField(TEXT("delka_cm"));
        T.Width = A->GetNumberField(TEXT("sirka_cm"));
        T.Radius = A->GetNumberField(TEXT("polomer_kola_cm"));
        T.Weight = A->GetNumberField(TEXT("vaha"));
        for (const auto& WV : A->GetArrayField(TEXT("kola")))
        {
            const TSharedPtr<FJsonObject> W = WV->AsObject();
            // v katalogu je y kladně doleva, v Unrealu doprava
            T.WheelAt.Add(FVector(W->GetNumberField(TEXT("x")), -W->GetNumberField(TEXT("y")), W->GetNumberField(TEXT("z"))));
            T.WheelYaw.Add(W->GetNumberField(TEXT("otoceni_z")));
            T.Steers.Add(W->GetBoolField(TEXT("ridi")));
        }
        Types.Add(T);
    }

    // řízení křižovatek a fáze semaforů
    TArray<uint8> D;
    if (FFileHelper::LoadFileToArray(D, *(DataDir / TEXT("map/provoz.bin")), FILEREAD_Silent) && D.Num() > 12 &&
        FMemory::Memcmp(D.GetData(), "TVAP", 4) == 0)
    {
        int64 At = 8;
        auto Read = [&](void* To, int32 Size)
        {
            if (At + Size <= D.Num())
            {
                FMemory::Memcpy(To, D.GetData() + At, Size);
            }
            else
            {
                FMemory::Memzero(To, Size);
            }
            At += Size;
        };
        int32 Count = 0;
        Read(&Count, 4);
        if (Count == Drive->Segs.Num())
        {
            Controls.SetNum(Count * 2);
            for (FControl& K : Controls)
            {
                Read(&K.Kind, 1);
                Read(&K.Stop, 4);
                Read(&K.Crossing, 2);
                Read(&K.Group, 1);
            }
            int32 N = 0;
            Read(&N, 4);
            Crossings.SetNum(FMath::Clamp(N, 0, 10000));
            for (FCrossing& X : Crossings)
            {
                Read(&X.Cycle, 4);
                Read(&X.Shift, 4);
                uint8 G = 0;
                Read(&G, 1);
                for (int32 I = 0; I < G; ++I)
                {
                    FPhase P;
                    Read(&P.Id, 4);
                    Read(&P.From, 4);
                    Read(&P.To, 4);
                    X.Phases.Add(P);
                }
            }
        }
    }

    Grid.Reset();
    for (int32 I = 0; I < Drive->Segs.Num(); ++I)
    {
        const auto& G = Drive->Segs[I];
        // jen ulice hlavní sítě: ne tunely, ne „jen k cíli“, ne úzké a ne krátké spojky
        if (G.Pts.Num() < 2 || (G.Flags & (1 | 2 | 4)) || !(G.Flags & 24) || G.Length() < 2500.0)
        {
            continue;
        }
        Grid.FindOrAdd(CellOf(G.Pts[G.Pts.Num() / 2])).Add(I);
    }
    return Loaded();
}

void FTVATraffic::Clear()
{
    for (FCar& C : Cars)
    {
        if (C.Actor.IsValid())
        {
            C.Actor->Destroy();
        }
    }
    Cars.Reset();
}

double FTVATraffic::Length(int32 Seg) const
{
    return Drive->Segs[Seg].Length();
}

int32 FTVATraffic::Lanes(int32 Seg, bool bRev) const
{
    return bRev ? Drive->Segs[Seg].Back : Drive->Segs[Seg].Fwd;
}

void FTVATraffic::LaneAt(int32 Seg, bool bRev, int32 Lane, double S, FVector2D& Pos, FVector2D& Dir) const
{
    const auto& G = Drive->Segs[Seg];
    const FVector2D On = Drive->At(G, bRev ? G.Length() - S : S, Dir);
    if (bRev)
    {
        Dir = -Dir;
    }
    // pruh 0 je nejvíc vpravo
    const int32 All = FMath::Max(1, G.Fwd + G.Back);
    const double Off = (G.Flags & 4) ? 0.0 : G.Width / 2.0 - (Lane + 0.5) * G.Width / All;
    Pos = On + FVector2D(-Dir.Y, Dir.X) * Off;
}

double FTVATraffic::Inset(int32 Seg) const
{
    return FMath::Min(700.0, Length(Seg) * 0.4);
}

void FTVATraffic::ChooseNext(FCar& C) const
{
    const auto& G = Drive->Segs[C.Seg];
    const auto& List = C.bRev ? G.NextA : G.NextB;
    TArray<int32, TInlineAllocator<8>> Fit;
    TArray<float, TInlineAllocator<8>> Weight;
    float Sum = 0.f;
    for (int32 I = 0; I < List.Num(); ++I)
    {
        const auto& T = List[I];
        const auto& N = Drive->Segs[T.Seg];
        if (T.Kind == 3 || (N.Flags & (1 | 2)) || Lanes(T.Seg, T.bRev != 0) <= 0)
        {
            continue;
        }
        Fit.Add(I);
        Weight.Add(T.Kind == 0 ? 3.f : (T.Kind == 2 ? 1.5f : 1.f));
        Sum += Weight.Last();
    }
    C.NextSeg = -1;
    float R = FMath::FRand() * Sum;
    for (int32 I = 0; I < Fit.Num(); ++I)
    {
        R -= Weight[I];
        if (R <= 0.f || I == Fit.Num() - 1)
        {
            const auto& T = List[Fit[I]];
            C.NextSeg = T.Seg;
            C.bNextRev = T.bRev != 0;
            C.NextKind = T.Kind;
            const int32 N = Lanes(T.Seg, C.bNextRev);
            C.NextLane = T.Kind == 2 ? 0 : (T.Kind == 1 ? N - 1 : FMath::Min(C.Lane, N - 1));
            return;
        }
    }
}

bool FTVATraffic::Red(const FControl& K, float Time, double Distance) const
{
    if (K.Kind != 5 || !Crossings.IsValidIndex(K.Crossing))
    {
        return false;
    }
    const FCrossing& X = Crossings[K.Crossing];
    const float Phase = FMath::Fmod(Time + X.Shift, FMath::Max(1.f, X.Cycle));
    for (const FPhase& P : X.Phases)
    {
        if (P.Id == K.Group)
        {
            if (Phase >= P.From && Phase < P.To)
            {
                return false;
            }
            // na žlutou dojede, kdo už by nezastavil
            return !(Phase >= P.To && Phase < P.To + 3.f && Distance < 1500.0);
        }
    }
    return false;
}

int32 FTVATraffic::Light(int32 Crossing, int32 Group, float Time) const
{
    if (!Crossings.IsValidIndex(Crossing))
    {
        return 0;
    }
    const FCrossing& X = Crossings[Crossing];
    const float Cycle = FMath::Max(1.f, X.Cycle);
    const float Phase = FMath::Fmod(Time + X.Shift, Cycle);
    for (const FPhase& P : X.Phases)
    {
        if (P.Id == Group)
        {
            if (Phase >= P.From && Phase < P.To) { return 2; }
            if (FMath::Fmod(Phase - P.To + Cycle, Cycle) < 3.f) { return 3; }
            if (FMath::Fmod(P.From - Phase + Cycle, Cycle) <= 2.f) { return 1; }
        }
    }
    return 0;
}

void FTVATraffic::Build(UWorld* World, FCar& C)
{
    const FType& T = Types[C.Type];
    AActor* A = World->SpawnActor<AActor>();
    USceneComponent* Base = NewObject<USceneComponent>(A);
    Base->SetMobility(EComponentMobility::Movable);
    A->SetRootComponent(Base);
    Base->RegisterComponent();
    C.Actor = A;
    C.Body = Add(A, T.Body, true);
    C.Lod1 = Add(A, T.Lod1, true);
    C.Lod2 = Add(A, T.Lod2, false);
    for (int32 I = 0; I < T.WheelAt.Num(); ++I)
    {
        UStaticMeshComponent* W = Add(A, T.Wheel, false);
        W->AttachToComponent(C.Body, FAttachmentTransformRules::KeepRelativeTransform);
        W->SetRelativeLocationAndRotation(T.WheelAt[I], FRotator(0, T.WheelYaw[I], 0));
        C.Wheels.Add(W);
    }

    float Sum = 0.f;
    for (const FPaint& P : Paints)
    {
        Sum += P.Weight;
    }
    float R = FMath::FRand() * Sum;
    for (const FPaint& P : Paints)
    {
        R -= P.Weight;
        if (R <= 0.f)
        {
            for (UStaticMeshComponent* Part : {C.Body, C.Lod1, C.Lod2})
            {
                const TArray<FStaticMaterial>& Mats = Part->GetStaticMesh()->GetStaticMaterials();
                for (int32 I = 0; I < Mats.Num(); ++I)
                {
                    if (Mats[I].ImportedMaterialSlotName.ToString().StartsWith(TEXT("lak")) && Mats[I].MaterialInterface)
                    {
                        UMaterialInstanceDynamic* M = UMaterialInstanceDynamic::Create(Mats[I].MaterialInterface, Part);
                        M->SetVectorParameterValue(TEXT("Color"), P.Color);
                        Part->SetMaterial(I, M);
                    }
                }
            }
            break;
        }
    }
}

bool FTVATraffic::Spawn(UWorld* World, const FVector& Focus, bool bAnywhere, TFunctionRef<FVector(const FVector2D&, bool)> Ground)
{
    const FVector2D F(Focus);
    const FIntPoint Mid = CellOf(F);
    TArray<int32> Near;
    for (int32 Y = -1; Y <= 1; ++Y)
    {
        for (int32 X = -1; X <= 1; ++X)
        {
            if (const TArray<int32>* L = Grid.Find(Mid + FIntPoint(X, Y)))
            {
                Near.Append(*L);
            }
        }
    }
    for (int32 Try = 0; Try < 12 && Near.Num(); ++Try)
    {
        FCar C;
        C.Seg = Near[FMath::RandRange(0, Near.Num() - 1)];
        const auto& G = Drive->Segs[C.Seg];
        // víc aut na širších a rychlejších ulicích
        if (FMath::FRand() > FMath::Clamp((G.Speed - 15) / 50.f, 0.15f, 1.f) * FMath::Clamp((G.Fwd + G.Back) / 3.f, 0.4f, 1.f))
        {
            continue;
        }
        C.bRev = FMath::RandBool();
        if (!Lanes(C.Seg, C.bRev) || !(G.Flags & (C.bRev ? 16 : 8)))
        {
            C.bRev = !C.bRev;
        }
        if (!Lanes(C.Seg, C.bRev))
        {
            continue;
        }
        C.Lane = FMath::RandRange(0, Lanes(C.Seg, C.bRev) - 1);
        C.S = FMath::FRandRange(Inset(C.Seg), G.Length() - Inset(C.Seg));
        LaneAt(C.Seg, C.bRev, C.Lane, C.S, C.Pos, C.Dir);
        const double Far = FVector2D::Distance(C.Pos, F);
        // ne hráči před nosem: dál než 70 m (na začátku hry stačí 25 m)
        if (Far < (bAnywhere ? 2500.0 : 7000.0) || Far > 28000.0)
        {
            continue;
        }
        bool bFree = true;
        for (const FCar& O : Cars)
        {
            bFree &= FVector2D::DistSquared(O.Pos, C.Pos) > FMath::Square(1400.0);
        }
        if (!bFree)
        {
            continue;
        }
        float Sum = 0.f;
        for (const FType& T : Types)
        {
            Sum += T.Weight;
        }
        float R = FMath::FRand() * Sum;
        for (C.Type = 0; C.Type < Types.Num() - 1; ++C.Type)
        {
            R -= Types[C.Type].Weight;
            if (R <= 0.f)
            {
                break;
            }
        }
        ChooseNext(C);
        C.V = G.Speed * 22.f;
        C.Z = Ground(C.Pos, (G.Flags & 32) != 0).Z;
        Build(World, C);
        Cars.Add(MoveTemp(C));
        return true;
    }
    return false;
}

void FTVATraffic::Step(FCar& C, float DT, float Time, const FVector& Focus, const FVector& Player, const ATVATransit* Transit)
{
    const FType& T = Types[C.Type];
    const auto& G = Drive->Segs[C.Seg];
    double Want = G.Speed * 27.8;
    double Gap = 1e9;
    bool bHeld = false; // stojí kvůli hráči

    if (C.bTurning)
    {
        if (C.NextKind != 0)
        {
            Want = FMath::Min(Want, 600.0);
        }
    }
    else
    {
        const double ToEnd = G.Length() - C.S;
        const FControl K = Controls.IsValidIndex(C.Seg * 2 + 1) ? Controls[C.Seg * 2 + (C.bRev ? 1 : 0)] : FControl();
        if (C.NextKind != 0 && ToEnd < 2500.0)
        {
            Want = FMath::Min(Want, 750.0);
        }
        const double Line = ToEnd - FMath::Max<double>(K.Stop, Inset(C.Seg)) - T.Length / 2.0;
        if (Red(K, Time, Line) && Line > -150.0)
        {
            Gap = FMath::Max(0.0, Line) + 150.0;
        }
        else if ((K.Kind == 2 || K.Kind == 3 || K.Kind == 4) && ToEnd < 2200.0)
        {
            Want = FMath::Min(Want, 550.0);
            if (ToEnd < Inset(C.Seg) + 500.0 && C.Waited < 5.f)
            {
                // stojí, dokud se v křižovatce něco hýbe; na stopce aspoň chvíli
                FVector2D End, D;
                LaneAt(C.Seg, C.bRev, C.Lane, G.Length(), End, D);
                bool bBusy = K.Kind == 3 && C.Waited < 1.2f;
                for (const FCar& O : Cars)
                {
                    if (&O != &C && O.Seg != C.Seg && O.V > 150.f && FVector2D::DistSquared(O.Pos, End) < FMath::Square(1300.0))
                    {
                        bBusy = true;
                    }
                }
                if (bBusy)
                {
                    Gap = 150.0;
                    C.Waited += DT;
                }
            }
        }
    }

    // auto před námi: ve stejném pruhu (i když už vjíždí do křižovatky), nebo v pruhu, kam jedeme
    const double Mine = C.bTurning ? G.Length() - Inset(C.Seg) + C.BezS : C.S;
    const bool bHasNext = C.NextSeg >= 0;
    const double Ahead0 = C.bTurning ? C.BezLength - C.BezS : G.Length() - Inset(C.Seg) - C.S + 1200.0;
    const double MineNext = bHasNext ? Inset(C.NextSeg) - Ahead0 : 0.0;
    for (const FCar& O : Cars)
    {
        if (&O == &C)
        {
            continue;
        }
        const double Both = (T.Length + Types[O.Type].Length) / 2.0;
        if (O.Seg == C.Seg && O.bRev == C.bRev && O.Lane == C.Lane)
        {
            const double His = O.bTurning ? G.Length() - Inset(O.Seg) + O.BezS : O.S;
            if (His > Mine || (His == Mine && &O < &C))
            {
                Gap = FMath::Min(Gap, His - Mine - Both);
            }
        }
        else if (bHasNext)
        {
            double His = -1e9;
            if (!O.bTurning && O.Seg == C.NextSeg && O.bRev == C.bNextRev && O.Lane == C.NextLane)
            {
                His = O.S;
            }
            else if (O.bTurning && O.NextSeg == C.NextSeg && O.bNextRev == C.bNextRev && O.NextLane == C.NextLane)
            {
                His = Inset(O.NextSeg) - (O.BezLength - O.BezS);
            }
            if (His > MineNext || (His == MineNext && &O < &C))
            {
                Gap = FMath::Min(Gap, His - MineNext - Both);
            }
        }
    }

    // hráč a vozy MHD v cestě
    if (FVector2D::DistSquared(C.Pos, FVector2D(Focus)) < FMath::Square(15000.0))
    {
        for (double Ahead : {200.0, 600.0, 1000.0, 1500.0})
        {
            const FVector2D P = C.Pos + C.Dir * (T.Length / 2.0 + Ahead);
            FVector Out;
            const bool bPlayer = FVector2D::DistSquared(P, FVector2D(Player)) < FMath::Square((double)PlayerRadius) && FMath::Abs(Player.Z - C.Z) < 400.0;
            if (bPlayer || (Transit && Transit->Push(FVector(P.X, P.Y, C.Z + 100.0), 90.f, Out)))
            {
                Gap = FMath::Min(Gap, Ahead - 100.0);
                bHeld |= bPlayer;
                break;
            }
        }
    }

    const double Safe = FMath::Sqrt(2.0 * 300.0 * FMath::Max(0.0, Gap - 150.0));
    Want = FMath::Min(Want, Safe);
    C.V = Want < C.V ? FMath::Max<float>(Want, C.V - 900.f * DT) : FMath::Min<float>(Want, C.V + 230.f * DT);
    C.Stuck = (C.V < 50.f && !bHeld) ? C.Stuck + DT : 0.f; // před hráčem počká, jak dlouho chce

    const double Go = C.V * DT;
    C.Spin = FMath::Fmod(C.Spin + static_cast<float>(FMath::RadiansToDegrees(Go / T.Radius)), 360.f);
    const FVector2D Old = C.Dir;
    if (C.bTurning)
    {
        C.BezS += Go;
        const double U = FMath::Clamp(C.BezS / FMath::Max(1.0, C.BezLength), 0.0, 1.0);
        C.Pos = FMath::Square(1 - U) * C.B0 + 2 * (1 - U) * U * C.B1 + U * U * C.B2;
        const FVector2D Tan = 2 * (1 - U) * (C.B1 - C.B0) + 2 * U * (C.B2 - C.B1);
        if (!Tan.IsNearlyZero())
        {
            C.Dir = Tan.GetSafeNormal();
        }
        if (U >= 1.0)
        {
            C.bTurning = false;
            C.Seg = C.NextSeg;
            C.bRev = C.bNextRev;
            C.Lane = C.NextLane;
            C.S = Inset(C.Seg);
            C.Waited = 0.f;
            ChooseNext(C);
        }
    }
    else
    {
        C.S += Go;
        const double Out = G.Length() - Inset(C.Seg);
        if (C.S >= Out)
        {
            if (C.NextSeg < 0)
            {
                C.Stuck = 1000.f; // slepá ulice: auto zmizí
                C.V = 0.f;
                return;
            }
            FVector2D D0, D2;
            LaneAt(C.Seg, C.bRev, C.Lane, Out, C.B0, D0);
            LaneAt(C.NextSeg, C.bNextRev, C.NextLane, Inset(C.NextSeg), C.B2, D2);
            const double Cross = D0.X * D2.Y - D0.Y * D2.X;
            C.B1 = (C.B0 + C.B2) / 2.0;
            if (FMath::Abs(Cross) > 0.2)
            {
                const FVector2D R = C.B2 - C.B0;
                const double Along = (R.X * D2.Y - R.Y * D2.X) / Cross;
                if (Along > 0.0 && Along < 3000.0)
                {
                    C.B1 = C.B0 + D0 * Along;
                }
            }
            C.BezLength = (FVector2D::Distance(C.B0, C.B1) + FVector2D::Distance(C.B1, C.B2) + FVector2D::Distance(C.B0, C.B2)) / 2.0;
            C.BezS = C.S - Out;
            C.bTurning = true;
            C.Pos = C.B0;
            C.Dir = D0;
        }
        else
        {
            LaneAt(C.Seg, C.bRev, C.Lane, C.S, C.Pos, C.Dir);
        }
    }
    // natočení předních kol podle toho, jak se stáčí směr
    const double Turn = FMath::Atan2(Old.X * C.Dir.Y - Old.Y * C.Dir.X, FVector2D::DotProduct(Old, C.Dir));
    const float Angle = Go > 0.5 ? FMath::Clamp(static_cast<float>(FMath::RadiansToDegrees(FMath::Atan(270.0 * Turn / Go))), -32.f, 32.f) : C.Wheel;
    C.Wheel = FMath::FInterpTo(C.Wheel, Angle, DT, 8.f);
}

void FTVATraffic::Pose(UWorld* World, FCar& C, float DT, const FVector& Focus, const TArray<AActor*>& Ignore)
{
    const FType& T = Types[C.Type];
    const double Far = FVector2D::Distance(C.Pos, FVector2D(Focus));
    const bool bClose = Far < 8000.0;
    if (bClose || (Frame + C.Type) % 6 == 0 || C.Lod < 0)
    {
        FCollisionQueryParams Q(SCENE_QUERY_STAT(TVACarGround), true);
        Q.AddIgnoredActors(Ignore);
        auto Height = [&](const FVector2D& P, double& Z)
        {
            FHitResult Hit;
            if (World->LineTraceSingleByChannel(Hit, FVector(P.X, P.Y, C.Z + 160.0), FVector(P.X, P.Y, C.Z - 400.0), ECC_WorldStatic, Q))
            {
                Z = Hit.Location.Z;
                return true;
            }
            return false;
        };
        const double Half = T.Length * 0.3;
        double Front, Back;
        if (bClose && Height(C.Pos + C.Dir * Half, Front) && Height(C.Pos - C.Dir * Half, Back))
        {
            C.Z = (Front + Back) / 2.0;
            C.Pitch = FMath::RadiansToDegrees(FMath::Atan2(Front - Back, 2.0 * Half));
        }
        else
        {
            Height(C.Pos, C.Z);
        }
    }
    C.Actor->SetActorLocationAndRotation(FVector(C.Pos.X, C.Pos.Y, C.Z),
                                         FRotator(C.Pitch, FMath::RadiansToDegrees(FMath::Atan2(C.Dir.Y, C.Dir.X)), 0));
    const int32 Lod = Far < 3500.0 ? 0 : (Far < 10000.0 ? 1 : 2);
    if (Lod != C.Lod)
    {
        C.Lod = Lod;
        C.Body->SetVisibility(Lod == 0);
        for (UStaticMeshComponent* W : C.Wheels)
        {
            W->SetVisibility(Lod == 0);
        }
        C.Lod1->SetVisibility(Lod == 1);
        C.Lod2->SetVisibility(Lod == 2);
    }
    if (Lod == 0)
    {
        for (int32 I = 0; I < C.Wheels.Num(); ++I)
        {
            // kutálí se kolem příčné osy auta, přední se navíc natáčejí
            const FQuat Steer(FRotator(0, T.Steers[I] ? C.Wheel : 0.f, 0));
            const FQuat Roll(FRotator(-C.Spin, 0, 0));
            const FQuat Side(FRotator(0, T.WheelYaw[I], 0));
            C.Wheels[I]->SetRelativeRotation(Steer * Roll * Side);
        }
    }
}

void FTVATraffic::Update(UWorld* World, float DT, float Time, const FVector& Focus, const FVector& Player, const ATVATransit* Transit,
                         const TArray<AActor*>& Ignore, int32 MaxCars, TFunctionRef<FVector(const FVector2D&, bool)> Ground)
{
    if (!Loaded())
    {
        return;
    }
    ++Frame;
    for (int32 I = Cars.Num() - 1; I >= 0; --I)
    {
        FCar& C = Cars[I];
        const bool bFar = FVector2D::DistSquared(C.Pos, FVector2D(Focus)) > FMath::Square(34000.0);
        // zaseknuté auto zmizí: z dohledu po 40 s, zblízka až po minutě a půl
        const bool bStuck = C.Stuck > 90.f || (C.Stuck > 40.f && FVector2D::DistSquared(C.Pos, FVector2D(Focus)) > FMath::Square(9000.0));
        if (!C.Actor.IsValid() || bFar || bStuck)
        {
            if (C.Actor.IsValid())
            {
                C.Actor->Destroy();
            }
            Cars.RemoveAtSwap(I);
        }
    }
    // na začátku (po přesunu) se ulice naplní hned, jinak přibývá po jednom mimo dohled
    if (Cars.Num() < MaxCars / 4)
    {
        for (int32 I = 0; I < MaxCars && Cars.Num() < MaxCars; ++I)
        {
            Spawn(World, Focus, true, Ground);
        }
    }
    else if (Cars.Num() < MaxCars && Frame % 8 == 0)
    {
        Spawn(World, Focus, false, Ground);
    }
    const float Small = FMath::Min(DT, 0.1f);
    for (FCar& C : Cars)
    {
        Step(C, Small, Time, Focus, Player, Transit);
        Pose(World, C, Small, Focus, Ignore);
    }
}

bool FTVATraffic::Push(const FVector& Pos, float Radius, FVector& Out) const
{
    for (const FCar& C : Cars)
    {
        const FVector2D Rel = FVector2D(Pos) - C.Pos;
        if (Rel.SizeSquared() > FMath::Square(600.0) || Pos.Z < C.Z - 100.0 || Pos.Z > C.Z + 300.0)
        {
            continue;
        }
        const FVector2D Right(-C.Dir.Y, C.Dir.X);
        const double X = FVector2D::DotProduct(Rel, C.Dir), Y = FVector2D::DotProduct(Rel, Right);
        const double Px = Types[C.Type].Length / 2.0 + Radius - FMath::Abs(X);
        const double Py = Types[C.Type].Width / 2.0 + Radius - FMath::Abs(Y);
        if (Px > 0.0 && Py > 0.0)
        {
            const FVector2D Away = Px < Py ? C.Dir * (X < 0 ? -Px : Px) : Right * (Y < 0 ? -Py : Py);
            Out = FVector(Away.X, Away.Y, 0);
            return true;
        }
    }
    return false;
}

void FTVATraffic::Stats(int32& Moving, int32& Waiting, int32& Overlaps) const
{
    Moving = Waiting = Overlaps = 0;
    for (int32 I = 0; I < Cars.Num(); ++I)
    {
        (Cars[I].V > 100.f ? Moving : Waiting) += 1;
        for (int32 J = I + 1; J < Cars.Num(); ++J)
        {
            Overlaps += FVector2D::DistSquared(Cars[I].Pos, Cars[J].Pos) < FMath::Square(150.0) ? 1 : 0;
        }
    }
}
