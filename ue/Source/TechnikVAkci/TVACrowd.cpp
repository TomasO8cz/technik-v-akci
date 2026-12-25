// Chodci: procházejí se po chodnících kolem hráče, čekají na zastávkách a nastupují do MHD.
#include "TVACrowd.h"
#include "TVACity.h"
#include "TVARoads.h"
#include "TVADrive.h"
#include "TVATransit.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"

namespace
{
    constexpr double Sidewalk = 420.0; // nejméně tolik od osy ulice k chodníku
}

ATVAWalker::ATVAWalker()
{
    Solid = CreateDefaultSubobject<UCapsuleComponent>(TEXT("Solid"));
    Solid->InitCapsuleSize(28.f, 88.f);
    Solid->SetCollisionProfileName(TEXT("BlockAllDynamic"));
    Solid->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
    Solid->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
    RootComponent = Solid;
    Mesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Mesh"));
    Mesh->SetupAttachment(Solid);
    Mesh->SetRelativeLocation(FVector(0, 0, -88.f));
    Mesh->SetRelativeRotation(FRotator(0, -90.f, 0));
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Mesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
}

void ATVACrowd::Init(ATVACity* InCity, ATVATransit* InTransit, const TArray<FTVASkin>& InSkins)
{
    City = InCity;
    Transit = InTransit;
    Skins = InSkins;
}

void ATVACrowd::Clear()
{
    for (ATVAWalker* W : Walkers)
    {
        if (W) { W->Destroy(); }
    }
    Walkers.Reset();
}

/** Bod vedle ulice: od osy ven, dokud není mimo vozovku (široké ulice mají chodník dál). */
FVector2D ATVACrowd::OffRoad(const FVector2D& Axis, const FVector2D& Out) const
{
    // první místo aspoň 1,3 m za obrubníkem (i širokých ulic)
    double Off = Sidewalk;
    for (int32 I = 0; I < 14 && Clear(Axis + Out * Off) < 130.0; ++I)
    {
        Off += 90.0;
    }
    return Axis + Out * Off;
}

double ATVACrowd::Clear(const FVector2D& P) const
{
    const double Rails = Roads ? Roads->Clearance(P) : 2000.0;
    return Streets && Streets->Loaded() ? FMath::Min(Rails, Streets->Clearance(P)) : Rails;
}

/** Volné místo na zemi: ne na střeše, ne v domě. */
bool ATVACrowd::Ground(const FVector2D& At, FVector& Out) const
{
    float H;
    if (!City->HeightAt(At, H))
    {
        return false;
    }
    FCollisionQueryParams Q(SCENE_QUERY_STAT(TVACrowd), true);
    for (const ATVAWalker* W : Walkers)
    {
        if (W) { Q.AddIgnoredActor(W); }
    }
    FHitResult Hit;
    if (!GetWorld()->LineTraceSingleByChannel(Hit, FVector(At.X, At.Y, H + 3000.f), FVector(At.X, At.Y, H - 400.f), ECC_WorldStatic, Q) ||
        Hit.Location.Z > H + 70.f)
    {
        return false;
    }
    Out = Hit.Location;
    return !GetWorld()->OverlapBlockingTestByChannel(Out + FVector(0, 0, 100.f), FQuat::Identity, ECC_Pawn,
                                                     FCollisionShape::MakeCapsule(32.f, 82.f), Q);
}

ATVAWalker* ATVACrowd::Spawn(const FVector& At, float Yaw)
{
    TArray<const FTVASkin*> Fit;
    for (const FTVASkin& S : Skins)
    {
        if (S.Id != Avoid) { Fit.Add(&S); }
    }
    if (!Fit.Num())
    {
        return nullptr;
    }
    FActorSpawnParameters P;
    P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    ATVAWalker* W = GetWorld()->SpawnActor<ATVAWalker>(At + FVector(0, 0, 90.f), FRotator(0, Yaw, 0), P);
    if (W)
    {
        W->Body.Apply(W->Mesh, Fit[FMath::RandHelper(Fit.Num())]);
        const float Size = FMath::FRandRange(0.94f, 1.05f);
        W->Mesh->SetRelativeScale3D(FVector(Size));
        struct FGait { const TCHAR* Name; float Stride; float Speed; };
        static const FGait Gaits[] = {{TEXT("Walk"), 160.f, 130.f}, {TEXT("Walk"), 160.f, 145.f}, {TEXT("WalkFormal"), 140.f, 130.f},
                                      {TEXT("WalkPhone"), 120.f, 100.f}, {TEXT("WalkOld"), 80.f, 70.f}, {TEXT("WalkHurry"), 220.f, 210.f},
                                      {TEXT("WalkBag"), 140.f, 120.f}, {TEXT("WalkHappy"), 160.f, 150.f}, {TEXT("WalkTired"), 110.f, 95.f}};
        const FGait& G = Gaits[FMath::RandHelper(UE_ARRAY_COUNT(Gaits))];
        W->Gait = G.Name;
        W->Stride = G.Stride;
        W->Speed = G.Speed * FMath::FRandRange(0.9f, 1.1f);
        Walkers.Add(W);
    }
    return W;
}

void ATVACrowd::Stand(ATVAWalker& W)
{
    static const TCHAR* Waits[] = {TEXT("Wait"), TEXT("Phone"), TEXT("Idle"), TEXT("Talk"), TEXT("LookAround"), TEXT("HandsOnHips")};
    W.Body.Play(W.Mesh, Waits[FMath::RandHelper(6)]);
    W.Mesh->SetPlayRate(FMath::FRandRange(0.85f, 1.1f));
}

void ATVACrowd::Face(ATVAWalker& W)
{
    W.SetActorRotation(FRotator(0, FMath::RadiansToDegrees(FMath::Atan2(W.Dir.Y, W.Dir.X)), 0));
}

void ATVACrowd::Alight(const FVector2D& Door, const FVector2D& Away, int32 Count)
{
    const FVector2D Along(-Away.Y, Away.X);
    for (int32 I = 0; I < Count && Walkers.Num() < Limit + 8; ++I)
    {
        const FVector2D At = Door + Away * (40.0 + 35.0 * I) + Along * (90.0 * I - 100.0);
        float H;
        if (!City->HeightAt(At, H))
        {
            continue;
        }
        if (ATVAWalker* W = Spawn(FVector(At.X, At.Y, H + 8.f), 0.f))
        {
            W->Dir = (Away + Along * FMath::FRandRange(-1.f, 1.f)).GetSafeNormal();
            W->Side = FMath::RandBool() ? 1.f : -1.f;
            W->Think = 3.f;
            Face(*W);
            W->Body.Play(W->Mesh, W->Gait);
            W->Mesh->SetPlayRate(W->Speed / W->Stride);
        }
    }
}

void ATVACrowd::Move(ATVAWalker& W, float DeltaSeconds, const FVector& Player)
{
    if (W.State == ATVAWalker::EState::Waiting)
    {
        return;
    }
    const FVector Pos = W.GetActorLocation();
    const FVector2D Here(Pos);
    if (W.State == ATVAWalker::EState::Boarding)
    {
        W.Dir = (W.Door - Here).GetSafeNormal();
    }
    else
    {
        W.Think -= DeltaSeconds;
        FVector2D Road, Along;
        if (W.Think <= 0.f && City->NearestRoad(Here, 1800.0, Road, Along))
        {
            W.Think = FMath::FRandRange(0.6f, 1.2f);
            if (FVector2D::DotProduct(Along, W.Dir) < 0.0)
            {
                Along = -Along;
            }
            const FVector2D Target = OffRoad(Road + Along * 500.0, FVector2D(-Along.Y, Along.X) * W.Side);
            W.Dir = (Target - Here).GetSafeNormal();
        }
    }
    const FVector2D ToPlayer = FVector2D(Player) - Here;
    // před jedoucím autem uskočí stranou
    if (PlayerSpeed > 250.f && ToPlayer.Size() < 550.0 && W.State == ATVAWalker::EState::Walking)
    {
        const FVector2D Jump = Here - ToPlayer.GetSafeNormal() * (320.0 * DeltaSeconds);
        FHitResult Below;
        FCollisionQueryParams Skip(SCENE_QUERY_STAT(TVAWalk), true, &W);
        const float Low = Pos.Z - 88.f;
        if (GetWorld()->LineTraceSingleByChannel(Below, FVector(Jump.X, Jump.Y, Low + 90.f), FVector(Jump.X, Jump.Y, Low - 160.f), ECC_WorldStatic, Skip) &&
            FMath::Abs(Below.Location.Z - Low) < 55.f)
        {
            W.SetActorLocation(FVector(Jump.X, Jump.Y, Below.Location.Z + 88.f), false, nullptr, ETeleportType::TeleportPhysics);
            W.Body.Play(W.Mesh, TEXT("Run"));
            W.Mesh->SetPlayRate(0.8f);
            return;
        }
    }
    // chodci, který mu stojí v cestě, se vyhne tím, že počká
    if (ToPlayer.Size() < 120.0 && FVector2D::DotProduct(ToPlayer.GetSafeNormal(), W.Dir) > 0.4)
    {
        W.Body.Play(W.Mesh, TEXT("Idle"));
        return;
    }
    const FVector2D Next = Here + W.Dir * W.Speed * DeltaSeconds;
    FCollisionQueryParams Q(SCENE_QUERY_STAT(TVAWalk), true, &W);
    FHitResult Hit;
    const float Feet = Pos.Z - 88.f;
    const bool bFloor = GetWorld()->LineTraceSingleByChannel(Hit, FVector(Next.X, Next.Y, Feet + 90.f), FVector(Next.X, Next.Y, Feet - 160.f),
                                                             ECC_WorldStatic, Q);
    const float Z = bFloor ? Hit.Location.Z : Feet;
    const FVector2D Ahead = Here + W.Dir * 70.0;
    const bool bWall = W.State == ATVAWalker::EState::Walking &&
                       GetWorld()->LineTraceSingleByChannel(Hit, FVector(Pos.X, Pos.Y, Feet + 70.f), FVector(Ahead.X, Ahead.Y, Feet + 70.f),
                                                            ECC_WorldStatic, Q);
    if (!bFloor || FMath::Abs(Z - Feet) > 55.f || bWall)
    {
        W.Dir = -W.Dir;
        W.Side = -W.Side;
        W.Think = 1.5f;
        Face(W);
        return;
    }
    W.SetActorLocation(FVector(Next.X, Next.Y, Z + 88.f), false, nullptr, ETeleportType::TeleportPhysics);
    Face(W);
    W.Body.Play(W.Mesh, W.Gait);
    W.Mesh->SetPlayRate(W.Speed / W.Stride);
}

void ATVACrowd::Update(float DeltaSeconds, const FVector& Player, const FString& PlayerSkin, const AActor* Keep)
{
    if (!City || !Transit)
    {
        return;
    }
    Avoid = PlayerSkin;
    const FVector2D Me(Player);
    PlayerSpeed = DeltaSeconds > 0.f ? FMath::Min(3000.0, FVector2D::Distance(Me, LastPlayer) / DeltaSeconds) : 0.f;
    LastPlayer = Me;
    for (int32 I = Walkers.Num() - 1; I >= 0; --I)
    {
        ATVAWalker* W = Walkers[I];
        const double D = W ? FVector2D::Distance(FVector2D(W->GetActorLocation()), Me) : 1e9;
        bool bGone = D > 9500.0;
        if (W && W->State == ATVAWalker::EState::Boarding)
        {
            W->Left -= DeltaSeconds;
            if (FVector2D::Distance(FVector2D(W->GetActorLocation()), W->Door) < 60.0)
            {
                ++BoardedCount;
                bGone = true;
            }
            else if (W->Left <= 0.f)
            {
                W->State = ATVAWalker::EState::Walking;
                W->Stop = -1;
            }
        }
        if (bGone)
        {
            if (W) { W->Destroy(); }
            Walkers.RemoveAtSwap(I);
            continue;
        }
        Move(*W, DeltaSeconds, Player);
    }

    Timer -= DeltaSeconds;
    if (Timer > 0.f)
    {
        return;
    }
    Timer = 0.4f;

    // čekající nastoupí do stojícího vozu
    for (ATVAWalker* W : Walkers)
    {
        FVector2D Door;
        if (W->State == ATVAWalker::EState::Waiting && Transit->DoorAt(W->GetActorLocation(), Door))
        {
            W->State = ATVAWalker::EState::Boarding;
            W->Door = Door + FVector2D(FMath::FRandRange(-60.f, 60.f), FMath::FRandRange(-60.f, 60.f));
            W->Speed = FMath::FRandRange(140.f, 190.f);
            W->Left = 14.f;
        }
    }

    // lidé na nejbližší zastávce
    const int32 Stop = Transit->NearestStop(Me, 7000.0);
    FVector2D Unused;
    if (Stop >= 0 && Walkers.Num() < Limit)
    {
        const FVector2D At = Transit->GetStops()[Stop].Pos;
        int32 There = 0;
        for (const ATVAWalker* W : Walkers) { There += W->Stop == Stop; }
        float H;
        if (There < Limit / 14 + Stop % 5 && City->HeightAt(At, H) && !Transit->DoorAt(FVector(At.X, At.Y, H), Unused))
        {
            FVector2D Road, Along;
            if (City->NearestRoad(At, 1500.0, Road, Along))
            {
                // od sloupku dál od silnice, po chodníku vedle sebe
                const FVector2D Away = (At - Road).IsNearlyZero(10.0) ? FVector2D(-Along.Y, Along.X) : (At - Road).GetSafeNormal();
                const FVector2D Spot = At + Away * FMath::FRandRange(20.f, 160.f) + Along * FMath::FRandRange(-350.f, 350.f);
                FVector G;
                if (FVector2D::Distance(Spot, Me) > 250.0 && Ground(Spot, G))
                {
                    if (ATVAWalker* W = Spawn(G, FMath::RadiansToDegrees(FMath::Atan2(-Away.Y, -Away.X)) + FMath::FRandRange(-50.f, 50.f)))
                    {
                        W->State = ATVAWalker::EState::Waiting;
                        W->Stop = Stop;
                        Stand(*W);
                    }
                }
            }
        }
    }

    // chodci po ulicích
    for (int32 Try = 0, Made = 0; Try < 24 && Made < 6 && Walkers.Num() < Limit; ++Try)
    {
        const float Angle = FMath::FRandRange(0.f, 2.f * PI);
        // napoprvé i blízko, potom jen dál od hráče, ať se neobjevují před očima
        const float R = FMath::FRandRange(Walkers.Num() < Limit / 2 ? 700.f : 3500.f, 7500.f);
        FVector2D Road, Along;
        if (!City->NearestRoad(Me + FVector2D(FMath::Cos(Angle), FMath::Sin(Angle)) * R, 2500.0, Road, Along))
        {
            continue;
        }
        const float Side = FMath::RandBool() ? 1.f : -1.f;
        if (FMath::RandBool()) { Along = -Along; }
        FVector G;
        if (!Ground(OffRoad(Road, FVector2D(-Along.Y, Along.X) * Side), G) || Clear(FVector2D(G)) < 80.0 ||
            (Keep && FVector::Dist2D(G, Keep->GetActorLocation()) < 700.0))
        {
            continue;
        }
        if (ATVAWalker* W = Spawn(G, FMath::RadiansToDegrees(FMath::Atan2(Along.Y, Along.X))))
        {
            W->Dir = Along;
            W->Side = Side;
            W->Body.Play(W->Mesh, W->Gait);
            W->Mesh->SetPlayRate(W->Speed / W->Stride);
            ++Made;
        }
    }
}
