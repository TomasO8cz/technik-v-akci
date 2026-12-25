#include "TVAVehicle.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"

namespace
{
    typedef TSharedPtr<FJsonObject> FObj;
    typedef TArray<TSharedPtr<FJsonValue>> FArr;

    FArr ArrayOf(const FObj& O, const TCHAR* Key)
    {
        const FArr* A = nullptr;
        return O.IsValid() && O->TryGetArrayField(Key, A) ? *A : FArr();
    }

    double Number(const FArr& A, int32 I) { return A.IsValidIndex(I) ? A[I]->AsNumber() : 0.0; }

    FVector Vec(const FObj& O, const TCHAR* Key)
    {
        const FArr A = ArrayOf(O, Key);
        return FVector(Number(A, 0), Number(A, 1), Number(A, 2));
    }

    FString Str(const FObj& O, const TCHAR* Key)
    {
        FString S;
        O->TryGetStringField(Key, S);
        return S;
    }

    /** Kořen rostoucí funkce poblíž S: rozšířit meze, pak půlit. */
    double FindRoot(TFunctionRef<double(double)> F, double S, double Step = 60.0)
    {
        double A = S - Step, B = S + Step;
        for (int32 I = 0; I < 40; ++I)
        {
            if (F(A) > 0) { A -= Step; }
            else if (F(B) < 0) { B += Step; }
            else { break; }
        }
        for (int32 I = 0; I < 28; ++I)
        {
            const double M = (A + B) * 0.5;
            if (F(M) < 0) { A = M; }
            else { B = M; }
        }
        return (A + B) * 0.5;
    }

    UStaticMeshComponent* Add(AActor* Owner, USceneComponent* Parent, const FString& Path, const FVector& At)
    {
        UStaticMesh* Mesh = Path.IsEmpty() ? nullptr : LoadObject<UStaticMesh>(nullptr, *Path);
        if (!Mesh)
        {
            return nullptr;
        }
        UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Owner);
        C->SetMobility(EComponentMobility::Movable);
        C->SetStaticMesh(Mesh);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetupAttachment(Parent);
        C->SetRelativeLocation(At);
        C->RegisterComponent();
        return C;
    }
}

FString TVAVehicle::AssetPath(const FString& Fbx, const TCHAR* Prefix)
{
    if (Fbx.IsEmpty())
    {
        return FString();
    }
    const FString Name = Prefix + FPaths::GetBaseFilename(Fbx);
    const FString Folder = FString(Prefix) == TEXT("SK_") ? FString(TEXT("mech")) : FPaths::GetPath(Fbx);
    return FString::Printf(TEXT("/Game/Vozy/%s/%s.%s"), *Folder, *Name, *Name);
}

void TVAVehicle::ParseDetail(const FObj& Part, FTVADetail& Out)
{
    const FObj* D = nullptr;
    if (!Part->TryGetObjectField(TEXT("detail"), D))
    {
        return;
    }
    Out.Body = AssetPath(Str(*D, TEXT("karoserie")));
    Out.Glass = AssetPath(Str(*D, TEXT("skla")));
    Out.Interior = AssetPath(Str(*D, TEXT("interier")));
    for (const auto& V : ArrayOf(*D, TEXT("kola")))
    {
        const FObj O = V->AsObject();
        FTVAWheel W;
        W.Mesh = AssetPath(Str(O, TEXT("fbx")));
        W.Pos = Vec(O, TEXT("poloha_cm"));
        O->TryGetNumberField(TEXT("polomer_cm"), W.Radius);
        O->TryGetNumberField(TEXT("podvozek"), W.Bogie);
        O->TryGetBoolField(TEXT("ridici"), W.bSteer);
        Out.Wheels.Add(W);
    }
    for (const auto& V : ArrayOf(*D, TEXT("podvozky")))
    {
        const FObj O = V->AsObject();
        Out.Bogies.Add({AssetPath(Str(O, TEXT("fbx"))), Vec(O, TEXT("poloha_cm"))});
    }
    for (const auto& V : ArrayOf(*D, TEXT("dvere")))
    {
        const FObj Door = V->AsObject();
        const bool bRight = Str(Door, TEXT("strana")) != TEXT("L");
        for (const auto& LV : ArrayOf(Door, TEXT("kridla")))
        {
            const FObj O = LV->AsObject();
            FTVALeaf L;
            L.Mesh = AssetPath(Str(O, TEXT("fbx")));
            L.Pos = Vec(O, TEXT("poloha_cm"));
            L.bRight = bRight;
            for (const auto& KV : ArrayOf(O, TEXT("otevreni")))
            {
                const FObj K = KV->AsObject();
                L.Keys.Add({static_cast<float>(K->GetNumberField(TEXT("t"))), Vec(K, TEXT("posun_cm")),
                            static_cast<float>(K->GetNumberField(TEXT("yaw")))});
            }
            Out.Leaves.Add(MoveTemp(L));
        }
    }
}

void TVAVehicle::ParseChain(const FObj& Vehicle, TArray<FTVAChain>& Chain, TArray<FTVAJoint>& Joints)
{
    for (const auto& V : ArrayOf(Vehicle, TEXT("klouby")))
    {
        const FObj O = V->AsObject();
        const FArr Parts = ArrayOf(O, TEXT("clanky"));
        FTVAJoint J;
        J.Front = static_cast<int32>(Number(Parts, 0));
        J.Rear = static_cast<int32>(Number(Parts, 1));
        J.FrontX = Number(ArrayOf(O, TEXT("osa_predni_cm")), 0);
        J.RearX = Number(ArrayOf(O, TEXT("osa_zadni_cm")), 0);
        J.Mesh = AssetPath(Str(O, TEXT("mech")), TEXT("SK_"));
        Joints.Add(J);
    }
    for (const auto& V : ArrayOf(Vehicle, TEXT("razeni")))
    {
        const FObj O = V->AsObject();
        FTVAChain C;
        O->TryGetNumberField(TEXT("clanek"), C.Part);
        O->TryGetNumberField(TEXT("soused"), C.Neighbour);
        const FString Mode = Str(O, TEXT("zpusob"));
        const FArr Points = ArrayOf(O, TEXT("body_cm"));
        C.A = Number(Points, 0);
        C.B = Number(Points, 1);
        if (Mode == TEXT("za_kloub"))
        {
            C.Mode = FTVAChain::EMode::BehindJoint;
            O->TryGetNumberField(TEXT("bod_cm"), C.A);
        }
        else if (Mode == TEXT("pres_clanek"))
        {
            C.Mode = FTVAChain::EMode::OverPart;
            O->TryGetNumberField(TEXT("pres"), C.Other);
        }
        else if (Mode != TEXT("na_trati"))
        {
            C.Mode = FTVAChain::EMode::BetweenJoints;
            const FArr N = ArrayOf(O, TEXT("sousedi"));
            C.Neighbour = static_cast<int32>(FMath::Min(Number(N, 0), Number(N, 1)));
            C.Other = static_cast<int32>(FMath::Max(Number(N, 0), Number(N, 1)));
        }
        Chain.Add(C);
    }
}

void TVAVehicle::Solve(const TArray<FTVAChain>& Chain, const TArray<FTVAJoint>& Joints, const TArray<double>& Mids,
                       TFunctionRef<FVector2D(double)> At, TArray<FTVAPose>& Out)
{
    Out.SetNum(Mids.Num());
    // osa kloubu mezi články K a M v souřadnicích článku K
    auto Axis = [&](int32 K, int32 M)
    {
        for (const FTVAJoint& J : Joints)
        {
            if (J.Front == FMath::Min(K, M) && J.Rear == FMath::Max(K, M))
            {
                return K < M ? J.FrontX : J.RearX;
            }
        }
        return 0.0;
    };
    // článek, jehož body XA > XB leží v A a B
    auto FromPoints = [](const FVector2D& A, double XA, const FVector2D& B, double XB)
    {
        const FVector2D E = (A - B).GetSafeNormal();
        FTVAPose P;
        P.Pos = A - E * XA;
        P.Yaw = FMath::Atan2(E.Y, E.X);
        return P;
    };
    auto PointOf = [&](int32 K, double X) { return Out[K].Pos + FVector2D(FMath::Cos(Out[K].Yaw), FMath::Sin(Out[K].Yaw)) * X; };
    auto OnTrack = [&](double SA, double XA, double XB)
    {
        const FVector2D A = At(SA);
        const double Want = XA - XB;
        const double SB = -FindRoot([&](double Q) { return FVector2D::Distance(A, At(-Q)) - Want; }, -(SA - Want));
        return FromPoints(A, XA, At(SB), XB);
    };
    for (const FTVAChain& C : Chain)
    {
        const int32 K = C.Part;
        if (!Out.IsValidIndex(K))
        {
            continue;
        }
        if (C.Mode == FTVAChain::EMode::OnTrack)
        {
            Out[K] = OnTrack(Mids[K] + C.A, C.A, C.B);
        }
        else if (C.Mode == FTVAChain::EMode::BehindJoint)
        {
            const FVector2D J = PointOf(C.Neighbour, Axis(C.Neighbour, K));
            const double XJ = Axis(K, C.Neighbour), X = C.A;
            const double Sign = X > XJ ? 1.0 : -1.0;
            const double S = Sign * FindRoot([&](double T) { return FVector2D::Distance(At(Sign * T), J) - FMath::Abs(X - XJ); },
                                             Sign * (Mids[K] + X));
            Out[K] = Sign > 0 ? FromPoints(At(S), X, J, XJ) : FromPoints(J, XJ, At(S), X);
        }
        else if (C.Mode == FTVAChain::EMode::OverPart)
        {
            const int32 M = C.Neighbour, P = C.Other;
            const FVector2D J = PointOf(M, Axis(M, P));
            const double L = FMath::Abs(Axis(P, M) - Axis(P, K));
            const double Sign = K < M ? 1.0 : -1.0;
            auto F = [&](double T)
            {
                Out[K] = OnTrack(Sign * T, C.A, C.B);
                return FVector2D::Distance(PointOf(K, Axis(K, P)), J) - L;
            };
            F(FindRoot(F, Sign * (Mids[K] + C.A)));
        }
        else
        {
            const int32 A = C.Neighbour, B = C.Other;
            Out[K] = FromPoints(PointOf(A, Axis(A, K)), Axis(K, A), PointOf(B, Axis(B, K)), Axis(K, B));
        }
    }
}

void TVAVehicle::Build(AActor* Owner, const TArray<USceneComponent*>& Holders, const TArray<const FTVADetail*>& Parts,
                       const TArray<FTVAJoint>& Joints, FTVANear& Out)
{
    for (int32 I = 0; I < Holders.Num() && I < Parts.Num(); ++I)
    {
        const FTVADetail& D = *Parts[I];
        USceneComponent* Root = NewObject<USceneComponent>(Owner);
        Root->SetMobility(EComponentMobility::Movable);
        Root->SetupAttachment(Holders[I]);
        Root->RegisterComponent();
        Out.Roots.Add(Root);
        Add(Owner, Root, D.Body, FVector::ZeroVector);
        Add(Owner, Root, D.Interior, FVector::ZeroVector);
        if (UStaticMeshComponent* G = Add(Owner, Root, D.Glass, FVector::ZeroVector))
        {
            G->SetCastShadow(false);
        }
        for (const FTVAWheel& W : D.Wheels)
        {
            if (UStaticMeshComponent* C = Add(Owner, Root, W.Mesh, W.Pos))
            {
                Out.Wheels.Add({C, W, I});
            }
        }
        for (int32 B = 0; B < D.Bogies.Num(); ++B)
        {
            if (UStaticMeshComponent* C = Add(Owner, Root, D.Bogies[B].Mesh, D.Bogies[B].Pos))
            {
                Out.Bogies.Add({C, D.Bogies[B].Pos, I, B, 0.f});
            }
        }
        for (const FTVALeaf& L : D.Leaves)
        {
            if (UStaticMeshComponent* C = Add(Owner, Root, L.Mesh, L.Pos))
            {
                Out.Leaves.Add({C, L});
            }
        }
    }
    for (const FTVAJoint& J : Joints)
    {
        USkeletalMesh* Mesh = J.Mesh.IsEmpty() || !Out.Roots.IsValidIndex(J.Front) || !Out.Roots.IsValidIndex(J.Rear)
            ? nullptr : LoadObject<USkeletalMesh>(nullptr, *J.Mesh);
        if (!Mesh)
        {
            continue;
        }
        UPoseableMeshComponent* C = NewObject<UPoseableMeshComponent>(Owner);
        C->SetMobility(EComponentMobility::Movable);
        C->SetSkinnedAssetAndUpdate(Mesh);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetupAttachment(Out.Roots[J.Front]);
        C->SetRelativeLocation(FVector(J.FrontX, 0, 0));
        C->RegisterComponent();
        const FQuat Rest = C->GetBoneRotationByName(TEXT("zadni"), EBoneSpaces::ComponentSpace).Quaternion();
        Out.Joints.Add({C, J.Front, J.Rear, Rest});
    }
}

void TVAVehicle::ParseInterior(const FObj& Part, FTVAInterior& Out)
{
    auto Box = [](const FArr& A)
    {
        return FBox(FVector(Number(A, 0), Number(A, 2), Number(A, 4)), FVector(Number(A, 1), Number(A, 3), Number(A, 5)));
    };
    for (const auto& V : ArrayOf(Part, TEXT("podlaha_cm")))
    {
        const FArr& A = V->AsArray();
        Out.Floor.Add({static_cast<float>(Number(A, 0)), static_cast<float>(Number(A, 1)), static_cast<float>(Number(A, 2)),
                       static_cast<float>(Number(A, 3)), static_cast<float>(Number(A, 4))});
    }
    for (const auto& V : ArrayOf(Part, TEXT("prekazky")))
    {
        Out.Solid.Add(Box(ArrayOf(V->AsObject(), TEXT("box_cm"))));
    }
    for (const auto& V : ArrayOf(Part, TEXT("tyce_cm")))
    {
        Out.Poles.Add(FVector2D(Number(V->AsArray(), 0), Number(V->AsArray(), 1)));
    }
    for (const auto& V : ArrayOf(Part, TEXT("dvere")))
    {
        const FObj O = V->AsObject();
        Out.Doors.Add({Str(O, TEXT("strana")) != TEXT("L"), Vec(O, TEXT("venku_cm")), Vec(O, TEXT("uvnitr_cm")),
                       Box(ArrayOf(O, TEXT("zavreno_box_cm")))});
    }
    const FArr Seats = ArrayOf(Part, TEXT("sedadla_cm")), Access = ArrayOf(Part, TEXT("sedadla_pristup_cm"));
    for (int32 I = 0; I < Seats.Num() && I < Access.Num(); ++I)
    {
        const FArr& S = Seats[I]->AsArray();
        const FArr& A = Access[I]->AsArray();
        Out.Seats.Add({FVector(Number(S, 0), Number(S, 1), Number(S, 2)), static_cast<float>(Number(S, 3)),
                       FVector(Number(A, 0), Number(A, 1), Number(A, 2))});
    }
    const FObj* Cab = nullptr;
    if (Part->TryGetObjectField(TEXT("kabina"), Cab) && Str(*Cab, TEXT("konec")) == TEXT("A"))
    {
        Out.bFrontCab = true;
        Out.Stand = Vec(*Cab, TEXT("stani_cm"));
        const FArr Z = ArrayOf(*Cab, TEXT("zona_cm"));
        Out.Zone = FBox2D(FVector2D(Number(Z, 0), Number(Z, 2)), FVector2D(Number(Z, 1), Number(Z, 3)));
    }
}

void TVAVehicle::Walk(const TArray<const FTVAInterior*>& Parts, const TArray<FTransform>& Frames, bool bDoorsOpen, const FVector2D& Delta, FTVAWalker& W)
{
    constexpr double Radius = 17.0;
    if (!Parts.IsValidIndex(W.Part) || Delta.IsNearlyZero())
    {
        return;
    }
    auto FloorAt = [&](int32 I, const FVector& P, float& Z)
    {
        bool bFound = false;
        for (const FTVAInterior::FFloor& F : Parts[I]->Floor) // platí poslední obdélník s tímto bodem
        {
            if (P.X >= F.X0 && P.X <= F.X1 && P.Y >= F.Y0 && P.Y <= F.Y1)
            {
                Z = F.Z;
                bFound = true;
            }
        }
        return bFound;
    };
    auto Free = [&](int32 I, const FVector& P, float Z)
    {
        const FTVAInterior& In = *Parts[I];
        auto Hits = [&](const FBox& B)
        {
            return B.Max.Z > Z + 40 && B.Min.Z < Z + 165 && P.X > B.Min.X - Radius && P.X < B.Max.X + Radius
                   && P.Y > B.Min.Y - Radius && P.Y < B.Max.Y + Radius;
        };
        // z místa, kde už hráč v překážce stojí (vstal ze sedadla), se ven dostat smí
        auto Blocks = [&](const FBox& B)
        {
            return Hits(B) && !(I == W.Part && FVector2D::Distance(FVector2D(P), FVector2D(B.GetCenter())) > FVector2D::Distance(FVector2D(W.At), FVector2D(B.GetCenter()))
                                && W.At.X > B.Min.X - Radius && W.At.X < B.Max.X + Radius && W.At.Y > B.Min.Y - Radius && W.At.Y < B.Max.Y + Radius);
        };
        for (const FBox& B : In.Solid)
        {
            if (Blocks(B)) { return false; }
        }
        for (const FTVAInterior::FDoor& D : In.Doors)
        {
            if ((!bDoorsOpen || !D.bRight) && Blocks(D.Closed)) { return false; }
        }
        for (const FVector2D& Pole : In.Poles)
        {
            const double Now = FVector2D::Distance(FVector2D(W.At), Pole), Next = FVector2D::Distance(FVector2D(P), Pole);
            if (I == W.Part && Next < Radius * 0.8 && Next < Now) { return false; }
        }
        return true;
    };
    auto Try = [&](const FVector2D& Step)
    {
        const FVector World = Frames[W.Part].TransformPosition(W.At);
        // dál po směru kroku kvůli spáře v podlaze mezi články
        for (const double Extra : {0.0, 20.0, 40.0})
        {
            const FVector Aim = World + FVector(Step + Step.GetSafeNormal() * Extra, 0);
            for (const int32 I : {W.Part, W.Part - 1, W.Part + 1})
            {
                if (!Parts.IsValidIndex(I))
                {
                    continue;
                }
                FVector P = Frames[I].InverseTransformPosition(Aim);
                float Z = 0;
                if (FloorAt(I, P, Z) && Free(I, P, Z))
                {
                    P.Z = Z;
                    W.Part = I;
                    W.At = P;
                    return true;
                }
            }
        }
        return false;
    };
    if (!Try(Delta))
    {
        // klouzání podél překážky: zvlášť po obou osách vozu
        const FVector Local = Frames[W.Part].InverseTransformVector(FVector(Delta, 0));
        const FVector Along = Frames[W.Part].TransformVector(FVector(Local.X, 0, 0));
        const FVector Across = Frames[W.Part].TransformVector(FVector(0, Local.Y, 0));
        if (FMath::Abs(Local.X) < 0.5 || !Try(FVector2D(Along)))
        {
            Try(FVector2D(Across));
        }
    }
}

void TVAVehicle::Destroy(FTVANear& Near)
{
    for (USceneComponent* Root : Near.Roots)
    {
        TArray<USceneComponent*> Kids;
        Root->GetChildrenComponents(true, Kids);
        for (USceneComponent* C : Kids)
        {
            C->DestroyComponent();
        }
        Root->DestroyComponent();
    }
    Near = FTVANear();
}

void TVAVehicle::Roll(FTVANear& Near, const TArray<FTVAPose>& Poses, const TArray<double>& Mids, double Moved, TFunctionRef<double(double)> PathYaw)
{
    Near.Travel = FMath::Fmod(Near.Travel + Moved, 100000.0);
    auto Turn = [&](int32 Part, double X)
    {
        return Poses.IsValidIndex(Part)
            ? static_cast<float>(FMath::Clamp(FMath::FindDeltaAngleDegrees(FMath::RadiansToDegrees(Poses[Part].Yaw),
                                                                           FMath::RadiansToDegrees(PathYaw(Mids[Part] + X))), -35.0, 35.0))
            : 0.f;
    };
    for (FTVANear::FBogie& B : Near.Bogies)
    {
        B.Yaw = Turn(B.Part, B.Pos.X);
        B.C->SetRelativeRotation(FRotator(0, B.Yaw, 0));
    }
    for (FTVANear::FWheel& W : Near.Wheels)
    {
        FVector Pos = W.Data.Pos;
        float Yaw = 0.f;
        if (W.Data.Bogie >= 0)
        {
            const FTVANear::FBogie* B = Near.Bogies.FindByPredicate(
                [&](const FTVANear::FBogie& X) { return X.Part == W.Part && X.Index == W.Data.Bogie; });
            if (B)
            {
                Yaw = B->Yaw;
                Pos = B->Pos + FRotator(0, Yaw, 0).RotateVector(W.Data.Pos - B->Pos);
            }
        }
        else if (W.Data.bSteer)
        {
            Yaw = Turn(W.Part, W.Data.Pos.X + 150.0);
        }
        const float Pitch = static_cast<float>(FMath::Fmod(-Near.Travel / FMath::Max(1.f, W.Data.Radius) * 57.29578, 360.0));
        W.C->SetRelativeLocationAndRotation(Pos, FQuat(FRotator(0, Yaw, 0)) * FQuat(FRotator(Pitch, 0, 0)));
    }
    for (FTVANear::FMech& M : Near.Joints)
    {
        const FQuat Front = Near.Roots[M.Front]->GetComponentQuat();
        const FQuat Relative = Front.Inverse() * Near.Roots[M.Rear]->GetComponentQuat();
        M.C->SetBoneRotationByName(TEXT("zadni"), (Relative * M.Rest).Rotator(), EBoneSpaces::ComponentSpace);
    }
}

void TVAVehicle::Doors(FTVANear& Near, bool bOpen, float DT)
{
    const float Target = bOpen ? 1.f : 0.f;
    if (FMath::IsNearlyEqual(Near.Door, Target))
    {
        return;
    }
    Near.Door = FMath::FInterpConstantTo(Near.Door, Target, DT, 1.f / 1.5f);
    for (FTVANear::FLeaf& L : Near.Leaves)
    {
        if (!L.Data.bRight || !L.Data.Keys.Num())
        {
            continue;
        }
        int32 I = 0;
        while (I + 2 < L.Data.Keys.Num() && L.Data.Keys[I + 1].T < Near.Door)
        {
            ++I;
        }
        const FTVAKey& A = L.Data.Keys[I];
        const FTVAKey& B = L.Data.Keys[FMath::Min(I + 1, L.Data.Keys.Num() - 1)];
        const float U = FMath::Clamp((Near.Door - A.T) / FMath::Max(0.001f, B.T - A.T), 0.f, 1.f);
        L.C->SetRelativeLocationAndRotation(L.Data.Pos + FMath::Lerp(A.Move, B.Move, U), FRotator(0, FMath::Lerp(A.Yaw, B.Yaw, U), 0));
    }
}
