#pragma once

#include "CoreMinimal.h"

class AActor;
class FJsonObject;
class UPoseableMeshComponent;
class USceneComponent;
class UStaticMeshComponent;

/*
 * Vůz zblízka (ue/vozy/README.md): díly článků, pevný řetěz článků po trati a ohebný měch.
 * Souřadnice jsou v soustavě článku: cm, X dopředu, Y doprava.
 */

struct FTVAWheel { FString Mesh; FVector Pos = FVector::ZeroVector; float Radius = 30.f; int32 Bogie = -1; bool bSteer = false; };
struct FTVABogie { FString Mesh; FVector Pos = FVector::ZeroVector; };
struct FTVAKey { float T = 0.f; FVector Move = FVector::ZeroVector; float Yaw = 0.f; };
struct FTVALeaf { FString Mesh; FVector Pos = FVector::ZeroVector; TArray<FTVAKey> Keys; bool bRight = true; };

struct FTVADetail
{
    FString Body, Glass, Interior;
    TArray<FTVAWheel> Wheels;
    TArray<FTVABogie> Bogies;
    TArray<FTVALeaf> Leaves;
    bool IsValid() const { return !Body.IsEmpty(); }
};

/** Jeden krok skládání článků po trati (katalog.json „razeni“). */
struct FTVAChain
{
    enum class EMode : uint8 { OnTrack, BehindJoint, OverPart, BetweenJoints };
    int32 Part = 0;
    EMode Mode = EMode::OnTrack;
    int32 Neighbour = -1; // článek, od kterého se počítá
    int32 Other = -1;     // druhý soused (mezi klouby) nebo přemosťovaný visící článek
    double A = 0.0, B = 0.0;
};

struct FTVAJoint { int32 Front = 0, Rear = 1; double FrontX = 0.0, RearX = 0.0; FString Mesh; };

/** Vnitřek článku pro chůzi (pohyb.json). */
struct FTVAInterior
{
    struct FFloor { float X0, X1, Y0, Y1, Z; };
    struct FDoor { bool bRight; FVector Outside, Inside; FBox Closed; };
    struct FSeat { FVector Pos; float Yaw; FVector Access; };
    TArray<FFloor> Floor;
    TArray<FBox> Solid;
    TArray<FVector2D> Poles;
    TArray<FDoor> Doors;
    TArray<FSeat> Seats;
    bool bFrontCab = false;
    FVector Stand = FVector::ZeroVector;
    FBox2D Zone = FBox2D(ForceInit);
    bool IsValid() const { return Floor.Num() > 0; }
};

/** Kde ve voze hráč je: článek, bod podlahy v jeho soustavě, případně sedadlo. */
struct FTVAWalker { int32 Part = 0; FVector At = FVector::ZeroVector; int32 Seat = -1; };

struct FTVAPose { FVector2D Pos = FVector2D::ZeroVector; double Yaw = 0.0; /* radiány */ };

/** Komponenty vozu, který je u hráče. */
struct FTVANear
{
    struct FWheel { UStaticMeshComponent* C; FTVAWheel Data; int32 Part; };
    struct FBogie { UStaticMeshComponent* C; FVector Pos; int32 Part; int32 Index; float Yaw; };
    struct FLeaf { UStaticMeshComponent* C; FTVALeaf Data; };
    struct FMech { UPoseableMeshComponent* C; int32 Front, Rear; FQuat Rest; };
    TArray<USceneComponent*> Roots; // po článcích
    TArray<FWheel> Wheels;
    TArray<FBogie> Bogies;
    TArray<FLeaf> Leaves;
    TArray<FMech> Joints;
    float Door = 0.f; // 0 zavřeno, 1 otevřeno
    double Travel = 0.0;
};

namespace TVAVehicle
{
    /** "detail/45t_a_kar.fbx" -> "/Game/Vozy/detail/SM_45t_a_kar.SM_45t_a_kar" */
    FString AssetPath(const FString& Fbx, const TCHAR* Prefix = TEXT("SM_"));
    void ParseDetail(const TSharedPtr<FJsonObject>& Part, FTVADetail& Out);
    void ParseChain(const TSharedPtr<FJsonObject>& Vehicle, TArray<FTVAChain>& Chain, TArray<FTVAJoint>& Joints);
    /** Položí články na trať; Mids = dráha středu každého článku na rovné trati, At = bod trati v dané dráze. */
    void Solve(const TArray<FTVAChain>& Chain, const TArray<FTVAJoint>& Joints, const TArray<double>& Mids,
               TFunctionRef<FVector2D(double)> At, TArray<FTVAPose>& Out);
    void Build(AActor* Owner, const TArray<USceneComponent*>& Holders, const TArray<const FTVADetail*>& Parts,
               const TArray<FTVAJoint>& Joints, FTVANear& Out);
    void Destroy(FTVANear& Near);
    void ParseInterior(const TSharedPtr<FJsonObject>& Part, FTVAInterior& Out);
    /** Krok po podlaze vozu o Delta (světové cm); Frames = polohy článků. */
    void Walk(const TArray<const FTVAInterior*>& Parts, const TArray<FTransform>& Frames, bool bDoorsOpen, const FVector2D& Delta, FTVAWalker& W);
    /** Otáčí koly a podvozky a ohýbá měchy; PathYaw = směr trati (radiány) v dané dráze. */
    void Roll(FTVANear& Near, const TArray<FTVAPose>& Poses, const TArray<double>& Mids, double Moved, TFunctionRef<double(double)> PathYaw);
    /** Plynule otevírá nebo zavírá pravé dveře. */
    void Doors(FTVANear& Near, bool bOpen, float DT);
}
