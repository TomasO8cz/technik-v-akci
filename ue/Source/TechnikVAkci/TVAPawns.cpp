#include "TVAPawns.h"
#include "TechnikVAkci.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "ProceduralMeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Animation/AnimSequence.h"
#include "Engine/SkeletalMesh.h"

void FTVABody::Apply(USkeletalMeshComponent* Mesh, const FTVASkin* Skin)
{
    if (!Skin)
    {
        return;
    }
    USkeletalMesh* Asset = LoadObject<USkeletalMesh>(nullptr, *Skin->MeshPath);
    if (!Asset)
    {
        UE_LOG(LogTVA, Warning, TEXT("Chybí model postavy %s"), *Skin->MeshPath);
        return;
    }
    Mesh->SetSkeletalMesh(Asset);
    Mesh->EmptyOverrideMaterials();
    if (Skin->bTint)
    {
        // barevná varianta: přebarví jen pracovní oblečení
        const TArray<FSkeletalMaterial>& Mats = Asset->GetMaterials();
        for (int32 I = 0; I < Mats.Num(); ++I)
        {
            if (Mats[I].MaterialSlotName.ToString().Contains(TEXT("Obleceni")) && Mats[I].MaterialInterface)
            {
                UMaterialInstanceDynamic* M = UMaterialInstanceDynamic::Create(Mats[I].MaterialInterface, Mesh);
                M->SetVectorParameterValue(TEXT("Odstin"), Skin->Tint);
                Mesh->SetMaterial(I, M);
            }
        }
    }
    Prefix = Skin->AnimPrefix;
    const FString Keep = Current;
    Current.Empty();
    Play(Mesh, Keep.IsEmpty() ? TEXT("Idle") : Keep);
}

void FTVABody::Play(USkeletalMeshComponent* Mesh, const FString& Name, bool bLoop)
{
    if (Name == Current || Prefix.IsEmpty())
    {
        return;
    }
    const FString Path = FString::Printf(TEXT("%s%s.A_%s"), *Prefix, *Name, *Name);
    UAnimSequence* Anim = LoadObject<UAnimSequence>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
    if (Anim)
    {
        Current = Name;
        Mesh->PlayAnimation(Anim, bLoop);
    }
}

ATVACharacter::ATVACharacter()
{
    PrimaryActorTick.bCanEverTick = true;
    GetCapsuleComponent()->InitCapsuleSize(34.f, 90.f);
    GetMesh()->SetRelativeLocation(FVector(0, 0, -90.f));
    GetMesh()->SetRelativeRotation(FRotator(0, -90.f, 0));
    GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);

    bUseControllerRotationYaw = false;
    UCharacterMovementComponent* Move = GetCharacterMovement();
    Move->bOrientRotationToMovement = true;
    Move->RotationRate = FRotator(0, 540.f, 0);
    Move->MaxWalkSpeed = 220.f;
    Move->JumpZVelocity = 420.f;
    Move->AirControl = 0.25f;
    Move->MaxStepHeight = 45.f;
    Move->SetWalkableFloorAngle(55.f);

    Arm = CreateDefaultSubobject<USpringArmComponent>(TEXT("Arm"));
    Arm->SetupAttachment(RootComponent);
    Arm->TargetArmLength = 380.f;
    Arm->SocketOffset = FVector(0, 45.f, 70.f);
    Arm->bUsePawnControlRotation = true;
    Arm->bEnableCameraLag = true;
    Arm->CameraLagSpeed = 12.f;

    View = CreateDefaultSubobject<UCameraComponent>(TEXT("View"));
    View->SetupAttachment(Arm);
    View->FieldOfView = 78.f;
}

void ATVACharacter::SetSkin(const FTVASkin* Skin)
{
    Body.Apply(GetMesh(), Skin);
}

void ATVACharacter::SetRunning(bool bRun)
{
    GetCharacterMovement()->MaxWalkSpeed = bRun ? 620.f : 220.f;
}

void ATVACharacter::Gesture(const FString& Name, float Seconds)
{
    GestureTime = Seconds;
    Body.Play(GetMesh(), Name, true);
}

void ATVACharacter::Landed(const FHitResult& Hit)
{
    Super::Landed(Hit);
    LandTime = 0.25f;
}

void ATVACharacter::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    LandTime -= DeltaSeconds;
    GestureTime -= DeltaSeconds;
    const float Speed = GetVelocity().Size2D();
    if (GetCharacterMovement()->IsFalling())
    {
        Body.Play(GetMesh(), TEXT("JumpLoop"));
        GestureTime = 0.f;
    }
    else if (Speed > 10.f)
    {
        GestureTime = 0.f;
        const bool bRun = Speed > 330.f;
        Body.Play(GetMesh(), bRun ? TEXT("Run") : TEXT("Walk"));
        GetMesh()->SetPlayRate(FMath::Clamp(Speed / (bRun ? 480.f : 160.f), 0.6f, 1.5f));
        return;
    }
    else if (GestureTime <= 0.f && LandTime <= 0.f)
    {
        Body.Play(GetMesh(), TEXT("Idle"));
    }
    GetMesh()->SetPlayRate(1.f);
}

ATVANpc::ATVANpc()
{
    RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    Mesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Mesh"));
    Mesh->SetupAttachment(RootComponent);
    Mesh->SetRelativeRotation(FRotator(0, -90.f, 0));
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
}

void ATVANpc::SetSkin(const FTVASkin* Skin)
{
    Body.Apply(Mesh, Skin);
}

void ATVANpc::SetTalking(bool bTalking)
{
    Body.Play(Mesh, bTalking ? TEXT("Talk") : TEXT("Wait"));
}

namespace
{
    struct FBuild
    {
        TArray<FVector> V;
        TArray<int32> I;
        TArray<FVector> N;
        TArray<FColor> C;

        void Quad(const FVector& A, const FVector& B, const FVector& Cc, const FVector& D, const FColor& Col)
        {
            // A-B-C-D po obvodu při pohledu zvenku
            const FVector Normal = FVector::CrossProduct(Cc - A, B - A).GetSafeNormal();
            const int32 S = V.Num();
            V.Append({A, B, Cc, D});
            for (int32 K = 0; K < 4; ++K)
            {
                N.Add(Normal);
                C.Add(Col);
            }
            I.Append({S, S + 1, S + 2, S, S + 2, S + 3});
        }

        /** Vytažení bočního profilu (body X,Z po směru hodin při pohledu zprava) do šířky. */
        void Extrude(const TArray<FVector2D>& P, float HalfWidth, float TopInset, float InsetFrom, const FColor& Side,
                     const FColor& Top)
        {
            auto At = [&](const FVector2D& Q, float Sign)
            {
                const float W = Q.Y > InsetFrom ? HalfWidth - TopInset : HalfWidth;
                return FVector(Q.X, Sign * W, Q.Y);
            };
            for (int32 K = 0; K < P.Num(); ++K)
            {
                const FVector2D A = P[K], B = P[(K + 1) % P.Num()];
                Quad(At(A, 1), At(B, 1), At(B, -1), At(A, -1), Top);
            }
            FVector2D Mid(0, 0);
            for (const FVector2D& Q : P)
            {
                Mid += Q / P.Num();
            }
            for (int32 K = 0; K < P.Num(); ++K)
            {
                const FVector2D A = P[K], B = P[(K + 1) % P.Num()];
                Quad(At(Mid, 1), At(B, 1), At(A, 1), At(Mid, 1), Side);
                Quad(At(Mid, -1), At(A, -1), At(B, -1), At(Mid, -1), Side);
            }
        }

        void Wheel(const FVector& Center, float Radius, float Width, const FColor& Tyre, const FColor& Hub)
        {
            const int32 Seg = 14;
            for (int32 K = 0; K < Seg; ++K)
            {
                const float A0 = 2 * PI * K / Seg, A1 = 2 * PI * (K + 1) / Seg;
                const FVector R0(FMath::Cos(A0) * Radius, 0, FMath::Sin(A0) * Radius);
                const FVector R1(FMath::Cos(A1) * Radius, 0, FMath::Sin(A1) * Radius);
                const FVector W(0, Width * 0.5f, 0);
                Quad(Center + R0 - W, Center + R1 - W, Center + R1 + W, Center + R0 + W, Tyre);
                for (const float S : {-1.f, 1.f})
                {
                    const FVector O = Center + W * S;
                    if (S > 0)
                    {
                        Quad(O + R0 * 0.62f, O + R0, O + R1, O + R1 * 0.62f, Tyre);
                        Quad(O, O + R0 * 0.62f, O + R1 * 0.62f, O, Hub);
                    }
                    else
                    {
                        Quad(O + R1 * 0.62f, O + R1, O + R0, O + R0 * 0.62f, Tyre);
                        Quad(O, O + R1 * 0.62f, O + R0 * 0.62f, O, Hub);
                    }
                }
            }
        }
    };
}

ATVACar::ATVACar()
{
    PrimaryActorTick.bCanEverTick = true;
    Box = CreateDefaultSubobject<UBoxComponent>(TEXT("Box"));
    Box->InitBoxExtent(FVector(215.f, 92.f, 60.f));
    Box->SetCollisionProfileName(TEXT("Pawn"));
    RootComponent = Box;

    Body = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Body"));
    Body->SetupAttachment(Box);
    Body->SetRelativeLocation(FVector(0, 0, -95.f));
    Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);

    Arm = CreateDefaultSubobject<USpringArmComponent>(TEXT("Arm"));
    Arm->SetupAttachment(Box);
    Arm->TargetArmLength = 720.f;
    Arm->SocketOffset = FVector(0, 0, 180.f);
    Arm->bUsePawnControlRotation = true;
    Arm->bEnableCameraLag = true;
    Arm->CameraLagSpeed = 8.f;

    View = CreateDefaultSubobject<UCameraComponent>(TEXT("View"));
    View->SetupAttachment(Arm);
    View->FieldOfView = 80.f;
}

void ATVACar::BuildBody()
{
    if (Body->GetNumSections() > 0)
    {
        return;
    }
    const FColor Paint(232, 120, 20), Dark(30, 34, 40), Glass(40, 60, 78), Tyre(18, 18, 18), Hub(170, 175, 180);
    FBuild B;
    B.Extrude({{-220, 40}, {-222, 95}, {-214, 112}, {-70, 114}, {95, 110}, {212, 88}, {222, 62}, {218, 36}}, 92.f, 4.f, 100.f, Paint, Paint);
    // servisní dodávka: skříň kabiny
    B.Extrude({{-214, 112}, {-206, 196}, {20, 198}, {72, 186}, {130, 112}}, 88.f, 0.f, 150.f, Paint, Paint);
    // okna a detaily
    for (const float S : {-1.f, 1.f})
    {
        float Y = 88.8f * S;
        auto Panel = [&](float X0, float Z0, float X1, float Z1, float X2, float Z2, float X3, float Z3, const FColor& Col)
        {
            const FVector A(X0, Y, Z0), Bb(X1, Y, Z1), C(X2, Y, Z2), D(X3, Y, Z3);
            if (S < 0) { B.Quad(A, Bb, C, D, Col); }
            else { B.Quad(D, C, Bb, A, Col); }
        };
        Panel(108, 118, 18, 118, 18, 176, 62, 172, Glass);
        Panel(8, 118, -72, 118, -72, 176, 8, 176, Glass);
        Y = 92.8f * S;
        Panel(222, 66, 196, 66, 196, 82, 216, 82, FColor(235, 240, 255));
        Panel(-206, 72, -222, 72, -222, 94, -206, 94, FColor(190, 20, 20));
    }
    B.Quad({130, -74, 116}, {77, -68, 182}, {77, 68, 182}, {130, 74, 116}, Glass);
    B.Quad({223, -50, 44}, {223, -50, 70}, {223, 50, 70}, {223, 50, 44}, Dark);
    B.Quad({60, -30, 199}, {-20, -30, 199}, {-20, 30, 199}, {60, 30, 199}, FColor(250, 170, 0));
    // záď: nárazník, značka, koncová světla, okna a spára dveří
    auto Rear = [&](float X0, float Z0, float X1, float Z1, float Y0, float Y1, const FColor& Col)
    {
        B.Quad({X0, Y1, Z0}, {X1, Y1, Z1}, {X1, Y0, Z1}, {X0, Y0, Z0}, Col);
    };
    Rear(-224.f, 40.f, -224.f, 58.f, -90.f, 90.f, Dark);
    Rear(-224.f, 68.f, -224.f, 81.f, -26.f, 26.f, FColor(235, 238, 240));
    for (const float S : {-1.f, 1.f})
    {
        Rear(-224.f, 68.f, -224.f, 92.f, S < 0 ? -86.f : 66.f, S < 0 ? -66.f : 86.f, FColor(190, 20, 20));
        Rear(-214.f, 128.f, -209.8f, 180.f, S < 0 ? -68.f : 6.f, S < 0 ? -6.f : 68.f, Glass);
    }
    Rear(-216.f, 112.f, -207.8f, 195.f, -1.2f, 1.2f, Dark);
    for (const float X : {140.f, -140.f})
    {
        for (const float Y : {-84.f, 84.f})
        {
            B.Wheel(FVector(X, Y, 36), 36.f, 24.f, Tyre, Hub);
        }
    }
    TArray<FVector2D> UV;
    UV.SetNumZeroed(B.V.Num());
    Body->CreateMeshSection(0, B.V, B.I, B.N, UV, B.C, TArray<FProcMeshTangent>(), false);
    if (UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Generated/M_Flat.M_Flat")))
    {
        Body->SetMaterial(0, M);
    }
}

void ATVACar::Place(const FVector& Ground, float Yaw)
{
    BuildBody();
    Stop();
    SetActorLocationAndRotation(Ground + FVector(0, 0, 97.f), FRotator(0, Yaw, 0), false, nullptr, ETeleportType::TeleportPhysics);
}

void ATVACar::Drive(float InThrottle, float InSteer, bool bInBrake)
{
    Throttle = InThrottle;
    Steer = InSteer;
    bBrake = bInBrake;
}

void ATVACar::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    BuildBody();
    const float DT = FMath::Min(DeltaSeconds, 0.05f);
    // zrychlení a brzdění; nejvýš 70 km/h dopředu, 20 km/h vzad
    if (bBrake)
    {
        Speed = FMath::FInterpConstantTo(Speed, 0.f, DT, 2200.f);
    }
    else if (Throttle > 0.f)
    {
        Speed += (Speed < 0.f ? 1400.f : 520.f) * DT;
    }
    else if (Throttle < 0.f)
    {
        Speed -= (Speed > 0.f ? 1400.f : 320.f) * DT;
    }
    else
    {
        Speed = FMath::FInterpConstantTo(Speed, 0.f, DT, 320.f);
    }
    Speed = FMath::Clamp(Speed, -560.f, 1950.f);

    const float Turn = Steer * 75.f * FMath::Clamp(Speed / 600.f, -1.f, 1.f) / (1.f + FMath::Abs(Speed) / 2600.f);
    FRotator Rot = GetActorRotation();
    Rot.Yaw += Turn * DT;

    FVector Pos = GetActorLocation();
    const FVector Forward = FRotator(0, Rot.Yaw, 0).Vector();
    FVector Next = Pos + Forward * Speed * DT;

    // podloží pod přední a zadní nápravou
    FCollisionQueryParams Params(SCENE_QUERY_STAT(TVACar), true, this);
    auto Ground = [&](const FVector& At, float& Z)
    {
        FHitResult Hit;
        if (GetWorld()->LineTraceSingleByChannel(Hit, At + FVector(0, 0, 80.f), At - FVector(0, 0, 600.f), ECC_WorldStatic, Params))
        {
            Z = Hit.Location.Z;
            return true;
        }
        return false;
    };
    float ZF = Pos.Z - 97.f, ZB = Pos.Z - 97.f;
    Ground(Next + Forward * 140.f, ZF);
    Ground(Next - Forward * 140.f, ZB);
    Next.Z = FMath::FInterpTo(Pos.Z, (ZF + ZB) * 0.5f + 97.f, DT, 15.f);
    Rot.Pitch = FMath::FInterpTo(Rot.Pitch, FMath::RadiansToDegrees(FMath::Atan2(ZF - ZB, 280.f)), DT, 8.f);
    Rot.Roll = 0.f;

    FHitResult Hit;
    SetActorRotation(Rot);
    SetActorLocation(Next, true, &Hit);
    if (Hit.bBlockingHit && FMath::Abs(Hit.ImpactNormal.Z) < 0.6f)
    {
        Speed *= -0.15f;
    }
}
