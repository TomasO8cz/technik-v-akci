#include "TVAPawns.h"
#include "Camera/PlayerCameraManager.h"
#include "AnimationRuntime.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "TechnikVAkci.h"
#include "Camera/CameraComponent.h"
#include "Components/TextRenderComponent.h"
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
    SetTool(Name);
}

void ATVACharacter::SetTool(const FString& Anim)
{
    for (UStaticMeshComponent* T : Tools)
    {
        if (T) { T->DestroyComponent(); }
    }
    Tools.Reset();
    ToolAnim = Anim;
    struct FHeld { const TCHAR* Anim; const TCHAR* Model; const TCHAR* Bone; };
    static const FHeld Held[] = {
        {TEXT("Measure"), TEXT("SM_Hrot_R"), TEXT("hand_r")}, {TEXT("Measure"), TEXT("SM_Hrot_L"), TEXT("hand_l")},
        {TEXT("MeterHold"), TEXT("SM_Multimetr"), TEXT("hand_l")}, {TEXT("Screw"), TEXT("SM_Sroubovak"), TEXT("hand_r")},
        {TEXT("Wire"), TEXT("SM_Vodic_R"), TEXT("hand_r")}, {TEXT("Wire"), TEXT("SM_Vodic_L"), TEXT("hand_l")},
        {TEXT("Crimp"), TEXT("SM_Kleste"), TEXT("hand_r")}, {TEXT("Crimp"), TEXT("SM_Vodic_L"), TEXT("hand_l")},
        {TEXT("Drill"), TEXT("SM_Vrtacka"), TEXT("hand_r")}, {TEXT("Tablet"), TEXT("SM_Tablet"), TEXT("hand_l")},
        {TEXT("RepairLoop"), TEXT("SM_Sroubovak"), TEXT("hand_r")}, {TEXT("Phone"), TEXT("SM_Mobil"), TEXT("hand_r")}};
    const USkeletalMesh* Skin = GetMesh()->GetSkeletalMeshAsset();
    if (!Skin)
    {
        return;
    }
    const FReferenceSkeleton& Bones = Skin->GetRefSkeleton();
    for (const FHeld& H : Held)
    {
        if (Anim != H.Anim)
        {
            continue;
        }
        UStaticMesh* Model = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Postavy/Rekvizity/%s.%s"), H.Model, H.Model),
                                                     nullptr, LOAD_NoWarn | LOAD_Quiet);
        const int32 Bone = Bones.FindBoneIndex(H.Bone);
        if (!Model || Bone == INDEX_NONE)
        {
            continue;
        }
        UStaticMeshComponent* T = NewObject<UStaticMeshComponent>(this);
        T->SetStaticMesh(Model);
        T->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        T->AttachToComponent(GetMesh(), FAttachmentTransformRules::KeepRelativeTransform, H.Bone);
        // nářadí je vymodelované tam, kde by v klidové póze bylo v ruce
        T->SetRelativeTransform(FAnimationRuntime::GetComponentSpaceTransformRefPose(Bones, Bone).Inverse());
        T->RegisterComponent();
        Tools.Add(T);
    }
}

void ATVACharacter::Landed(const FHitResult& Hit)
{
    Super::Landed(Hit);
    LandTime = 0.25f;
    Body.Play(GetMesh(), TEXT("JumpLand"), false);
}

void ATVACharacter::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    LandTime -= DeltaSeconds;
    GestureTime -= DeltaSeconds;
    if (Tools.Num() && Body.Current != ToolAnim)
    {
        SetTool(FString()); // pohyb nebo jiná animace: nářadí zmizí
    }
    const float Speed = GetVelocity().Size2D();
    if (GetCharacterMovement()->IsFalling())
    {
        if (!bAir && GetVelocity().Z > 100.f)
        {
            Body.Play(GetMesh(), TEXT("JumpStart"), false);
            LandTime = 0.3f;
        }
        else if (LandTime <= 0.f)
        {
            Body.Play(GetMesh(), TEXT("JumpLoop"));
        }
        bAir = true;
        GestureTime = 0.f;
        StillTime = 0.f;
    }
    else if (Speed > 10.f)
    {
        bAir = false;
        GestureTime = 0.f;
        StillTime = 0.f;
        const bool bRun = Speed > 330.f;
        const bool bSprint = Speed > 560.f;
        Body.Play(GetMesh(), bSprint ? TEXT("Sprint") : bRun ? TEXT("Run") : TEXT("Walk"));
        GetMesh()->SetPlayRate(FMath::Clamp(Speed / (bSprint ? 620.f : bRun ? 480.f : 160.f), 0.6f, 1.5f));
        return;
    }
    else
    {
        bAir = false;
        if (GestureTime <= 0.f && LandTime <= 0.f)
        {
            StillTime += DeltaSeconds;
            if (StillTime > 20.f)
            {
                StillTime = 0.f;
                Gesture(TEXT("Phone"), 6.f);
            }
            else
            {
                Body.Play(GetMesh(), TEXT("Idle"));
            }
        }
    }
    GetMesh()->SetPlayRate(1.f);
}

ATVANpc::ATVANpc()
{
    PrimaryActorTick.bCanEverTick = true;
    RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    Mesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Mesh"));
    Mesh->SetupAttachment(RootComponent);
    Mesh->SetRelativeRotation(FRotator(0, -90.f, 0));
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    UCapsuleComponent* Solid = CreateDefaultSubobject<UCapsuleComponent>(TEXT("Solid"));
    Solid->SetupAttachment(RootComponent);
    Solid->InitCapsuleSize(30.f, 88.f);
    Solid->SetRelativeLocation(FVector(0, 0, 90.f));
    Solid->SetCollisionProfileName(TEXT("BlockAllDynamic"));
    Solid->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
}

void ATVANpc::SetSkin(const FTVASkin* Skin)
{
    Body.Apply(Mesh, Skin);
}

void ATVANpc::SetTalking(bool bTalking)
{
    bTalks = bTalking;
    Reacting = 0.f;
    Change = 0.f;
}

void ATVANpc::React(const FString& Anim, float Seconds)
{
    Reacting = Seconds;
    Body.Play(Mesh, Anim, false);
}

void ATVANpc::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (Reacting > 0.f)
    {
        Reacting -= DeltaSeconds;
        Change = 0.f;
        return;
    }
    Change -= DeltaSeconds;
    if (Change > 0.f)
    {
        return;
    }
    // střídá postoje, ať zákazník nevypadá jako figurína
    static const TCHAR* Talking[] = {TEXT("Talk"), TEXT("Explain"), TEXT("Talk"), TEXT("Listen")};
    static const TCHAR* Waiting[] = {TEXT("Wait"), TEXT("HandsOnHips"), TEXT("LookAround"), TEXT("Wait"), TEXT("CheckWatch"), TEXT("Think")};
    Body.Play(Mesh, bTalks ? Talking[FMath::RandHelper(4)] : Waiting[FMath::RandHelper(6)]);
    Change = FMath::FRandRange(4.f, 8.f);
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

    Cab = CreateDefaultSubobject<UCameraComponent>(TEXT("Cab"));
    Cab->SetupAttachment(Body);
    Cab->FieldOfView = 82.f;
    Cab->bUsePawnControlRotation = true;
    Cab->bAutoActivate = false;
}

void ATVACar::SetCab(bool bOn)
{
    bCab = bOn && HasCab();
    View->SetActive(!bCab);
    Cab->SetActive(bCab);
}

/** Servisní dodávka z ue/auta (Transporter) i s kabinou, volantem a tachometrem. */
bool ATVACar::BuildModel()
{
    auto Mesh = [](const TCHAR* Name)
    {
        return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Auta/%s.%s"), Name, Name), nullptr, LOAD_NoWarn);
    };
    UStaticMesh* Van = Mesh(TEXT("SM_transporter"));
    UStaticMesh* Tyre = Mesh(TEXT("SM_kolo_335_215_5"));
    if (!Van || !Tyre)
    {
        return false;
    }
    auto Add = [this](UStaticMesh* M, USceneComponent* To, const FVector& At, const FRotator& Rot)
    {
        UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
        C->SetStaticMesh(M);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetMobility(EComponentMobility::Movable);
        C->SetupAttachment(To);
        C->SetRelativeLocationAndRotation(At, Rot);
        C->RegisterComponent();
        return C;
    };
    Body->SetRelativeLocation(FVector(0, 0, -97.f)); // počátek modelu je na zemi
    Box->SetBoxExtent(FVector(245.f, 96.f, 60.f));
    Shell = Add(Van, Body, FVector::ZeroVector, FRotator::ZeroRotator);
    const TArray<FStaticMaterial>& Mats = Van->GetStaticMaterials();
    for (int32 I = 0; I < Mats.Num(); ++I)
    {
        if (Mats[I].ImportedMaterialSlotName.ToString().StartsWith(TEXT("lak")) && Mats[I].MaterialInterface)
        {
            UMaterialInstanceDynamic* Lacquer = UMaterialInstanceDynamic::Create(Mats[I].MaterialInterface, this);
            Lacquer->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.80f, 0.19f, 0.006f));
            Shell->SetMaterial(I, Lacquer);
        }
    }
    for (const float X : {154.6f, -145.4f}) // nejdřív přední pár
    {
        for (const float S : {-1.f, 1.f})
        {
            Rims.Add(Add(Tyre, Box, FVector(X, S * 80.9f, 33.5f - 97.f), FRotator(0, S > 0 ? 180.f : 0.f, 0)));
        }
    }
    if (UStaticMesh* M = Mesh(TEXT("SM_volant")))
    {
        Helm = Add(M, Body, FVector(87.6f, -37.f, 113.5f), FRotator(-22.f, 0, 0));
    }
    if (UStaticMesh* M = Mesh(TEXT("SM_rucicka")))
    {
        Needle = Add(M, Body, FVector(114.4f, -30.2f, 109.f), FRotator(-12.f, 0, -120.f));
    }
    Cab->SetRelativeLocation(FVector(43.6f, -37.f, 146.f));

    // nápis firmy na bocích
    for (const float S : {-1.f, 1.f})
    {
        UTextRenderComponent* T = NewObject<UTextRenderComponent>(this);
        T->SetupAttachment(Body);
        T->SetRelativeLocation(FVector(-95.f, S * 97.f, 92.f));
        T->SetRelativeRotation(FRotator(0, S * 90.f, 0));
        T->SetHorizontalAlignment(EHTA_Center);
        T->SetVerticalAlignment(EVRTA_TextCenter);
        T->SetWorldSize(27.f);
        T->SetTextRenderColor(FColor::White);
        T->SetText(FText::FromString(TEXT("ELEKTRO SERVIS")));
        T->RegisterComponent();
        Signs.Add(T);
    }
    return true;
}

void ATVACar::BuildBody()
{
    if (Shell || Body->GetNumSections() > 0 || BuildModel())
    {
        return;
    }
    // servisní dodávka: každá část má vlastní materiál (lak, sklo, plast, pryž, kov, světla)
    enum { Paint, Glass, Trim, Tyre, Metal, White, LightF, LightR, Amber, Count };
    FBuild B[Count];
    const FColor Any(255, 255, 255);

    // boční profil (x dopředu, z nahoru): karoserie dole, kabina s nákladovým prostorem nahoře
    const TArray<FVector2D> Lower = {{-220, 35}, {-222, 130}, {158, 132}, {212, 116}, {222, 95}, {222, 48}, {212, 35}};
    const TArray<FVector2D> Upper = {{-222, 130}, {-214, 205}, {-196, 216}, {70, 216}, {92, 208}, {158, 132}};
    const TArray<FVector2D> Outline = {{-220, 35}, {-222, 130}, {-214, 205}, {-196, 216}, {70, 216}, {92, 208},
                                       {158, 132}, {212, 116}, {222, 95}, {222, 48}, {212, 35}};
    // nahoře se boky sbíhají
    auto Half = [](float Z) { return Z <= 132.f ? 92.f : FMath::Lerp(92.f, 81.f, FMath::Clamp((Z - 132.f) / 84.f, 0.f, 1.f)); };
    auto At = [&](const FVector2D& Q, float S, float Out = 0.f) { return FVector(Q.X, S * (Half(Q.Y) + Out), Q.Y); };

    for (int32 K = 0; K < Outline.Num(); ++K)
    {
        const FVector2D A = Outline[K], C = Outline[(K + 1) % Outline.Num()];
        B[Paint].Quad(At(A, 1), At(C, 1), At(C, -1), At(A, -1), Any);
    }
    for (const TArray<FVector2D>* P : {&Lower, &Upper})
    {
        FVector2D Mid(0, 0);
        for (const FVector2D& Q : *P)
        {
            Mid += Q / P->Num();
        }
        for (int32 K = 0; K < P->Num(); ++K)
        {
            const FVector2D A = (*P)[K], C = (*P)[(K + 1) % P->Num()];
            B[Paint].Quad(At(Mid, 1), At(C, 1), At(A, 1), At(Mid, 1), Any);
            B[Paint].Quad(At(Mid, -1), At(A, -1), At(C, -1), At(Mid, -1), Any);
        }
    }

    // plocha na boku: body v pořadí zadní dolní, zadní horní, přední horní, přední dolní
    auto Side = [&](int32 M, FVector2D P0, FVector2D P1, FVector2D P2, FVector2D P3, float Out)
    {
        B[M].Quad(At(P3, 1, Out), At(P2, 1, Out), At(P1, 1, Out), At(P0, 1, Out), Any);
        B[M].Quad(At(P0, -1, Out), At(P1, -1, Out), At(P2, -1, Out), At(P3, -1, Out), Any);
    };
    auto Rect = [&](int32 M, float X0, float X1, float Z0, float Z1, float Out)
    { Side(M, {X0, Z0}, {X0, Z1}, {X1, Z1}, {X1, Z0}, Out); };
    auto Front = [&](int32 M, float X, float Y0, float Y1, float Z0, float Z1)
    { B[M].Quad({X, Y1, Z1}, {X, Y1, Z0}, {X, Y0, Z0}, {X, Y0, Z1}, Any); };
    auto Back = [&](int32 M, float X0, float X1, float Y0, float Y1, float Z0, float Z1)
    { B[M].Quad({X1, Y0, Z1}, {X0, Y0, Z0}, {X0, Y1, Z0}, {X1, Y1, Z1}, Any); };
    auto Cube = [&](int32 M, FVector A, FVector C)
    {
        FBuild& T = B[M];
        T.Quad({A.X, C.Y, C.Z}, {C.X, C.Y, C.Z}, {C.X, A.Y, C.Z}, {A.X, A.Y, C.Z}, Any);
        T.Quad({A.X, A.Y, A.Z}, {C.X, A.Y, A.Z}, {C.X, C.Y, A.Z}, {A.X, C.Y, A.Z}, Any);
        T.Quad({C.X, C.Y, C.Z}, {C.X, C.Y, A.Z}, {C.X, A.Y, A.Z}, {C.X, A.Y, C.Z}, Any);
        T.Quad({A.X, A.Y, C.Z}, {A.X, A.Y, A.Z}, {A.X, C.Y, A.Z}, {A.X, C.Y, C.Z}, Any);
        T.Quad({A.X, C.Y, C.Z}, {A.X, C.Y, A.Z}, {C.X, C.Y, A.Z}, {C.X, C.Y, C.Z}, Any);
        T.Quad({C.X, A.Y, C.Z}, {C.X, A.Y, A.Z}, {A.X, A.Y, A.Z}, {A.X, A.Y, C.Z}, Any);
    };

    // čelní sklo (kousek před lakem)
    {
        const FVector2D N = FVector2D(76, 66).GetSafeNormal() * 0.9f;
        const FVector2D A = FMath::Lerp(FVector2D(92, 208), FVector2D(158, 132), 0.07f) + N;
        const FVector2D C = FMath::Lerp(FVector2D(92, 208), FVector2D(158, 132), 0.93f) + N;
        const float Wa = Half(A.Y) - 6.f, Wc = Half(C.Y) - 7.f;
        B[Glass].Quad({A.X, Wa, A.Y}, {C.X, Wc, C.Y}, {C.X, -Wc, C.Y}, {A.X, -Wa, A.Y}, Any);
    }
    // boční okna kabiny, spáry dveří, kliky, pruh
    Side(Glass, {44, 138}, {44, 202}, {93, 202}, {147, 138}, 0.8f);
    Rect(Trim, 36, 38, 48, 204, 0.7f);
    Rect(Trim, 154, 156, 48, 128, 0.7f);
    Rect(Trim, 50, 66, 118, 124, 1.6f);
    Rect(Trim, -92, -90, 48, 204, 0.7f);
    Rect(Trim, -82, -66, 118, 124, 1.6f);
    Rect(White, -219, 214, 96, 110, 0.9f);
    Rect(Trim, -219, 214, 35, 52, 0.9f);

    // nárazníky, maska, světla
    Cube(Trim, {212, -94, 32}, {229, 94, 56});
    Cube(Trim, {-231, -94, 32}, {-216, 94, 56});
    Front(Trim, 222.8f, -44, 44, 62, 88);
    for (const float Z : {68.f, 76.f})
    {
        Front(Metal, 223.4f, -40, 40, Z, Z + 3.f);
    }
    for (const float S : {-1.f, 1.f})
    {
        Front(LightF, 223.f, FMath::Min(S * 52, S * 84), FMath::Max(S * 52, S * 84), 70, 90);
        Front(Amber, 223.f, FMath::Min(S * 85, S * 91), FMath::Max(S * 85, S * 91), 70, 90);
        Back(LightR, -223.f, -223.f, FMath::Min(S * 72, S * 88), FMath::Max(S * 72, S * 88), 70, 118);
    }
    // zadní dveře: okna, spára, značka
    auto RearX = [](float Z) { return FMath::Lerp(-222.f, -214.f, FMath::Clamp((Z - 130.f) / 75.f, 0.f, 1.f)) - 1.f; };
    Back(Glass, RearX(142), RearX(196), -66, -7, 142, 196);
    Back(Glass, RearX(142), RearX(196), 7, 66, 142, 196);
    Back(Trim, -223.f, -223.f, -1.2f, 1.2f, 56, 130);
    Back(Trim, RearX(130), RearX(203), -1.2f, 1.2f, 130, 203);
    Back(White, -223.4f, -223.4f, -26, 26, 66, 80);

    // zrcátka
    for (const float S : {-1.f, 1.f})
    {
        Cube(Trim, {140, FMath::Min(S * 90, S * 103), 138}, {146, FMath::Max(S * 90, S * 103), 142});
        Cube(Trim, {132, FMath::Min(S * 100, S * 112), 132}, {146, FMath::Max(S * 100, S * 112), 164});
    }
    // střešní nosič se žebříkem a maják
    for (const float X : {-176.f, -108.f, -40.f, 28.f})
    {
        Cube(Metal, {X - 2, -66, 216}, {X + 2, 66, 222});
    }
    for (const float Y : {-62.f, 58.f, 14.f, 36.f})
    {
        Cube(Metal, {-188, Y, 222}, {40, Y + 4, 226});
    }
    for (float X = -176.f; X <= 30.f; X += 26.f)
    {
        Cube(Metal, {X, 16, 222.5f}, {X + 4, 40, 224.5f});
    }
    Cube(Amber, {48, -30, 216}, {64, 30, 227});

    // podběhy a kola
    for (const float X : {140.f, -140.f})
    {
        for (const float S : {-1.f, 1.f})
        {
            const float Y = S * 92.9f;
            const FVector Hub(X, Y, 36);
            for (int32 K = 0; K < 10; ++K)
            {
                const float A0 = PI * K / 10, A1 = PI * (K + 1) / 10;
                const FVector P0(X + FMath::Cos(A0) * 46.f, Y, 36 + FMath::Sin(A0) * 46.f);
                const FVector P1(X + FMath::Cos(A1) * 46.f, Y, 36 + FMath::Sin(A1) * 46.f);
                if (S > 0) { B[Trim].Quad(Hub, P0, P1, Hub, Any); }
                else { B[Trim].Quad(Hub, P1, P0, Hub, Any); }
            }
        }
    }

    UMaterialInterface* Flat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Generated/M_Flat.M_Flat"));
    UMaterialInterface* Vehicle = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Vozy/M_Vuz.M_Vuz"));
    static const TCHAR* Names[Count] = {nullptr, TEXT("sklo"), TEXT("cerna"), TEXT("podvozek"), TEXT("kov"), TEXT("bila"),
                                        TEXT("svetla_predni"), TEXT("svetla_zadni"), TEXT("oranzova")};
    for (int32 M = 0; M < Count; ++M)
    {
        TArray<FVector2D> UV;
        UV.SetNumZeroed(B[M].V.Num());
        Body->CreateMeshSection(M, B[M].V, B[M].I, B[M].N, UV, B[M].C, TArray<FProcMeshTangent>(), false);
        UMaterialInterface* Mat = nullptr;
        if (Names[M])
        {
            Mat = LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("/Game/Vozy/Materialy/MI_%s.MI_%s"), Names[M], Names[M]));
        }
        else if (Vehicle)
        {
            UMaterialInstanceDynamic* Lacquer = UMaterialInstanceDynamic::Create(Vehicle, this);
            Lacquer->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.80f, 0.19f, 0.006f));
            Lacquer->SetScalarParameterValue(TEXT("Rough"), 0.25f);
            Mat = Lacquer;
        }
        Body->SetMaterial(M, Mat ? Mat : Flat);
    }

    // nápis firmy na bocích
    for (const float S : {-1.f, 1.f})
    {
        UTextRenderComponent* T = NewObject<UTextRenderComponent>(this);
        T->SetupAttachment(Body);
        T->SetRelativeLocation(FVector(-90.f, S * (Half(160.f) + 2.5f), 160.f));
        T->SetRelativeRotation(FRotator(0, S * 90.f, 0));
        T->SetHorizontalAlignment(EHTA_Center);
        T->SetVerticalAlignment(EVRTA_TextCenter);
        T->SetWorldSize(27.f);
        T->SetTextRenderColor(FColor::White);
        T->SetText(FText::FromString(TEXT("ELEKTRO SERVIS")));
        T->RegisterComponent();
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

void ATVACar::BuildWheels()
{
    UMaterialInterface* Flat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Generated/M_Flat.M_Flat"));
    static const TCHAR* Names[3] = {TEXT("podvozek"), TEXT("kov"), TEXT("cerna")};
    const FColor Any(255, 255, 255);
    for (const float X : {140.f, -140.f}) // nejdřív přední pár
    {
        for (const float S : {-1.f, 1.f})
        {
            UProceduralMeshComponent* W = NewObject<UProceduralMeshComponent>(this);
            W->SetupAttachment(Box);
            W->SetRelativeLocation(FVector(X, S * 84.f, 36.f - 95.f));
            W->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            W->RegisterComponent();
            FBuild B[3];
            B[0].Wheel(FVector::ZeroVector, 36.f, 28.f, Any, Any);          // pneumatika
            B[1].Wheel(FVector(0, S * 1.f, 0), 22.f, 28.f, Any, Any);       // disk
            for (int32 K = 0; K < 5; ++K)                                   // otvory v disku, ať je vidět otáčení
            {
                const float A = K * 2.f * PI / 5.f;
                const FVector Out(FMath::Cos(A), 0, FMath::Sin(A)), Side(-FMath::Sin(A), 0, FMath::Cos(A));
                const FVector O(0, S * 15.6f, 0);
                const FVector P0 = O + Out * 7.f - Side * 2.5f, P1 = O + Out * 19.f - Side * 4.5f;
                const FVector P2 = O + Out * 19.f + Side * 4.5f, P3 = O + Out * 7.f + Side * 2.5f;
                B[2].Quad(P0, P1, P2, P3, Any);
                B[2].Quad(P3, P2, P1, P0, Any);
            }
            for (int32 M = 0; M < 3; ++M)
            {
                TArray<FVector2D> UV;
                UV.SetNumZeroed(B[M].V.Num());
                W->CreateMeshSection(M, B[M].V, B[M].I, B[M].N, UV, B[M].C, TArray<FProcMeshTangent>(), false);
                UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("/Game/Vozy/Materialy/MI_%s.MI_%s"), Names[M], Names[M]));
                W->SetMaterial(M, Mat ? Mat : Flat);
            }
            Wheels.Add(W);
        }
    }
}

void ATVACar::Bump(const FVector& Offset)
{
    AddActorWorldOffset(Offset, true);
    Speed *= 0.5f;
}

void ATVACar::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    BuildBody();
    if (!Shell && !Wheels.Num())
    {
        BuildWheels();
    }
    const float DT = FMath::Min(DeltaSeconds, 0.05f);
    const float OldSpeed = Speed;
    // zrychlení, brzdění a odpor; nejvýš 130 km/h dopředu, 20 km/h vzad
    if (bBrake)
    {
        Speed = FMath::FInterpConstantTo(Speed, 0.f, DT, 2200.f);
    }
    else if (Throttle > 0.f)
    {
        Speed += (Speed < 0.f ? 1400.f : 600.f * (1.f - FMath::Square(FMath::Max(0.f, Speed) / 4000.f))) * DT;
    }
    else if (Throttle < 0.f)
    {
        Speed -= (Speed > 0.f ? 1400.f : 320.f) * DT;
    }
    else
    {
        Speed = FMath::FInterpConstantTo(Speed, 0.f, DT, 90.f + FMath::Abs(Speed) * 0.12f);
    }
    Speed = FMath::Clamp(Speed, -560.f, 3611.f);

    // natočení předních kol: za rychlosti menší, ať auto neudělá smyk
    const float MaxSteer = 32.f / (1.f + FMath::Square(Speed / 700.f));
    SteerAngle = FMath::FInterpTo(SteerAngle, Steer * MaxSteer, DT, 7.f);
    const float YawRate = Speed / (Shell ? 300.f : 280.f) * FMath::Tan(FMath::DegreesToRadians(SteerAngle)); // rad/s, rozvor 2,8 m

    FRotator Rot = GetActorRotation();
    Rot.Yaw += FMath::RadiansToDegrees(YawRate) * DT;
    const FRotator Heading(0, Rot.Yaw, 0);
    const FVector Forward = Heading.Vector(), Right = FRotationMatrix(Heading).GetUnitAxis(EAxis::Y);
    FVector Pos = GetActorLocation();
    const float GroundNow = Pos.Z - 97.f;

    // nárazy: kvádr nad úrovní obrubníků, po stěně se auto sveze, čelní náraz ho zastaví
    FCollisionQueryParams Params(SCENE_QUERY_STAT(TVACar), true, this);
    const FCollisionShape Shape = FCollisionShape::MakeBox(Shell ? FVector(248.f, 97.f, 38.f) : FVector(225.f, 94.f, 38.f));
    FVector Move = Forward * Speed * DT;
    FVector From(Pos.X, Pos.Y, GroundNow + 108.f);
    for (int32 Pass = 0; Pass < 2 && !Move.IsNearlyZero(0.01f); ++Pass)
    {
        FHitResult Hit;
        if (!GetWorld()->SweepSingleByProfile(Hit, From, From + Move, Heading.Quaternion(), TEXT("Pawn"), Shape, Params) ||
            (!Hit.bStartPenetrating && FMath::Abs(Hit.ImpactNormal.Z) > 0.6f))
        {
            From += Move;
            break;
        }
        const FVector Wall = FVector(Hit.Normal.X, Hit.Normal.Y, 0).GetSafeNormal();
        if (Hit.bStartPenetrating)
        {
            From += Wall * FMath::Min(Hit.PenetrationDepth + 1.f, 30.f);
            Speed *= 0.6f;
            break;
        }
        From += Move * FMath::Max(0.f, Hit.Time - 0.02f);
        const float Head = FMath::Abs(FVector::DotProduct(Forward, Wall));
        if (Head > 0.75f)
        {
            Speed *= -0.18f;
            break;
        }
        Speed *= 1.f - 0.6f * Head;
        Move = FVector::VectorPlaneProject(Move * (1.f - Hit.Time), Wall);
    }
    Pos.X = From.X;
    Pos.Y = From.Y;

    // podloží pod každým kolem; z mostu nebo schodu se padá, na zeď se nevyjíždí
    float Heights[4] = {GroundNow, GroundNow, GroundNow, GroundNow};
    int32 Found = 0;
    for (int32 K = 0; K < 4; ++K)
    {
        const FVector At = Pos + Forward * (K < 2 ? 140.f : -140.f) + Right * (K % 2 ? 84.f : -84.f);
        FHitResult Hit;
        if (GetWorld()->LineTraceSingleByChannel(Hit, FVector(At.X, At.Y, GroundNow + 70.f), FVector(At.X, At.Y, GroundNow - 800.f),
                                                 ECC_WorldStatic, Params))
        {
            Heights[K] = Hit.Location.Z;
            ++Found;
        }
    }
    const float Front = (Heights[0] + Heights[1]) * 0.5f, Back = (Heights[2] + Heights[3]) * 0.5f;
    const float Target = Found ? (Front + Back) * 0.5f : GroundNow;
    float Ground = GroundNow;
    if (Target < GroundNow - 45.f)
    {
        VSpeed -= 980.f * DT;
        Ground = FMath::Max(Target, GroundNow + VSpeed * DT);
    }
    else
    {
        VSpeed = 0.f;
        Ground = FMath::FInterpTo(GroundNow, Target, DT, 18.f);
    }
    Pos.Z = Ground + 97.f;
    const float Pitch = FMath::RadiansToDegrees(FMath::Atan2(Front - Back, 280.f));
    const float Roll = FMath::RadiansToDegrees(FMath::Atan2((Heights[0] + Heights[2] - Heights[1] - Heights[3]) * 0.5f, 168.f));
    Rot.Pitch = FMath::FInterpTo(Rot.Pitch, FMath::Clamp(Pitch, -25.f, 25.f), DT, 8.f);
    Rot.Roll = FMath::FInterpTo(Rot.Roll, FMath::Clamp(Roll, -12.f, 12.f), DT, 8.f);
    SetActorLocationAndRotation(Pos, Rot, false, nullptr, ETeleportType::TeleportPhysics);

    // pérování: v zatáčce se karoserie nakloní ven, při brzdění se předek zhoupne
    const float Lateral = Speed * YawRate, Forwards = (Speed - OldSpeed) / FMath::Max(DT, 0.001f);
    Lean = FMath::FInterpTo(Lean, FMath::Clamp(-Lateral / 280.f, -3.5f, 3.5f), DT, 5.f);
    Dive = FMath::FInterpTo(Dive, FMath::Clamp(Forwards / 900.f, -2.f, 2.f), DT, 5.f);
    Body->SetRelativeRotation(FRotator(Dive, 0, Lean));

    // kola: otáčí se podle ujeté dráhy, přední se natáčí
    Spin = FMath::Fmod(Spin + Speed * DT / (Shell ? 33.5f : 36.f), 2.f * PI);
    for (int32 K = 0; K < Rims.Num(); ++K)
    {
        const FQuat Turn(FRotator(0, K < 2 ? SteerAngle : 0.f, 0));
        const FQuat Rolling(FRotator(-FMath::RadiansToDegrees(Spin), 0, 0));
        Rims[K]->SetRelativeRotation(Turn * Rolling * FQuat(FRotator(0, K % 2 ? 180.f : 0.f, 0)));
    }
    // nápis je jen na té straně, ze které se na auto díváš, jinak by prosvítal oknem zrcadlově
    const APlayerController* Viewer = GetWorld()->GetFirstPlayerController();
    if (Viewer && Viewer->PlayerCameraManager)
    {
        const double Where = FVector::DotProduct(Viewer->PlayerCameraManager->GetCameraLocation() - GetActorLocation(), GetActorRightVector());
        for (int32 K = 0; K < Signs.Num(); ++K)
        {
            Signs[K]->SetVisibility(!bCab && Where * (K ? 1.0 : -1.0) > 90.0);
        }
    }
    if (Helm)
    {
        Helm->SetRelativeRotation(FRotator(-22.f, 0, FMath::Clamp(SteerAngle * 12.f, -420.f, 420.f)));
    }
    if (Needle)
    {
        Needle->SetRelativeRotation(FRotator(-12.f, 0, -120.f + 240.f * FMath::Min(1.f, SpeedKmh() / 220.f)));
    }
    for (int32 K = 0; K < Wheels.Num(); ++K)
    {
        const FQuat Steering(FVector::UpVector, K < 2 ? FMath::DegreesToRadians(SteerAngle) : 0.f);
        Wheels[K]->SetRelativeRotation(Steering * FQuat(FVector::RightVector, Spin));
    }
}
