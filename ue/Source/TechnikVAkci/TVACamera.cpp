// Kamera při řízení podle voleb z menu Nastavení (projevují se hned, i s otevřeným menu).
#include "TVAGame.h"
#include "TVAPawns.h"
#include "TVATransit.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/SpringArmComponent.h"

FString ATVAPlayerController::CameraKind() const
{
    if (IsDriving())
    {
        return TEXT("auto");
    }
    if (Hero && IsRiding() && Transit->IsDriven())
    {
        const FString Label = Transit->TripLabel(RideTrip);
        int32 Space = INDEX_NONE;
        return Label.FindChar(TEXT(' '), Space) ? Label.Left(Space) : Label;
    }
    return FString();
}

FTVACam ATVAPlayerController::CameraSet() const
{
    const FString Kind = CameraKind();
    const FTVACam* Found = Kind.IsEmpty() ? nullptr : GI->Save->Cams.Find(Kind);
    return Found ? *Found : FTVACam();
}

void ATVAPlayerController::TickCamera()
{
    const FString Kind = CameraKind();
    if (Kind.IsEmpty())
    {
        if (bCamApplied)
        {
            // vrátit kameru postavy tak, jak byla před řízením
            bCamApplied = false;
            if (Hero)
            {
                Hero->Arm->SocketOffset = bInside ? FVector::ZeroVector : FVector(0, 45.f, 70.f);
                if (UCameraComponent* View = Hero->FindComponentByClass<UCameraComponent>())
                {
                    View->SetFieldOfView(78.f);
                    View->SetRelativeRotation(FRotator::ZeroRotator);
                }
            }
        }
        return;
    }
    const bool bSeat = IsDriving() && Car->InCab();
    const FTVACam C = CameraSet();

    if (IsDriving())
    {
        USpringArmComponent* Arm = Car->FindComponentByClass<USpringArmComponent>();
        TArray<UCameraComponent*> Cameras;
        Car->GetComponents(Cameras);
        Arm->TargetArmLength = 720.f * C.Dist;
        Arm->SocketOffset = FVector(0, 0, 180.f + C.Height);
        for (UCameraComponent* Camera : Cameras)
        {
            if (Camera->GetFName() == TEXT("Cab"))
            {
                Camera->SetFieldOfView(82.f + C.Fov);
                Camera->SetRelativeLocation(FVector(43.6f, -37.f, 146.f) + C.Seat);
            }
            else
            {
                Camera->SetFieldOfView(80.f + C.Fov);
                Camera->SetRelativeRotation(FRotator(C.Tilt, 0, 0));
            }
        }
        // v kabině se díváme přímo podle ovladače, náklon se proto přičítá k němu
        const float Want = bSeat ? C.Tilt : 0.f;
        if (Want != CamTilt)
        {
            FRotator Look = GetControlRotation();
            Look.Pitch += Want - CamTilt;
            SetControlRotation(Look);
            CamTilt = Want;
        }
    }
    else
    {
        bCamApplied = true;
        Hero->Arm->TargetArmLength = 2000.f * C.Dist;
        Hero->Arm->SocketOffset = FVector(0, 45.f, 70.f + C.Height);
        if (UCameraComponent* View = Hero->FindComponentByClass<UCameraComponent>())
        {
            View->SetFieldOfView(78.f + C.Fov);
            View->SetRelativeRotation(FRotator(C.Tilt, 0, 0));
        }
    }
}
