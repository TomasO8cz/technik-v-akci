// Nastavení kamery při řízení: K otevře panel, šipky vybírají a mění, Backspace vrátí výchozí.
#include "TVAGame.h"
#include "TVAPawns.h"
#include "TVATransit.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/SpringArmComponent.h"

namespace
{
    const TCHAR* CamNames[] = {TEXT("Vzdálenost"), TEXT("Výška"), TEXT("Náklon"), TEXT("Zorné pole"), TEXT("Citlivost myši"),
                               TEXT("Otáčení za vozem"), TEXT("Sedačka vpřed/vzad"), TEXT("Sedačka do stran"), TEXT("Sedačka výš/níž")};
}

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

void ATVAPlayerController::KeyCamera()
{
    if (Screen != ETVAScreen::Play)
    {
        return;
    }
    if (CameraKind().IsEmpty())
    {
        Toast(TEXT("Kameru nastavíš, až budeš řídit (V = auto, F = převzít vůz MHD)."));
        return;
    }
    bCamPanel = !bCamPanel;
    CamRow = 0;
    if (!bCamPanel)
    {
        GI->Write();
    }
}

FString ATVAPlayerController::CameraPanel() const
{
    const FString Kind = CameraKind();
    if (!bCamPanel || Kind.IsEmpty())
    {
        return FString();
    }
    const FTVACam C = CameraSet();
    const bool bSeat = IsDriving() && Car->InCab();
    const FString Values[] = {
        FString::Printf(TEXT("%d %%"), FMath::RoundToInt(C.Dist * 100.f)), FString::Printf(TEXT("%+.0f cm"), C.Height),
        FString::Printf(TEXT("%+.0f°"), C.Tilt), FString::Printf(TEXT("%+.0f°"), C.Fov),
        FString::Printf(TEXT("%d %%"), FMath::RoundToInt(C.Sens * 100.f)), C.bAuto ? TEXT("zapnuté") : TEXT("vypnuté"),
        FString::Printf(TEXT("%+.0f cm"), C.Seat.X), FString::Printf(TEXT("%+.0f cm"), C.Seat.Y), FString::Printf(TEXT("%+.0f cm"), C.Seat.Z)};
    FString Out = FString::Printf(TEXT("Kamera – %s%s\n"), *Kind, bSeat ? TEXT(" (z kabiny)") : TEXT(""));
    for (int32 I = 0; I < (bSeat ? 9 : 6); ++I)
    {
        // v kabině nemá vzdálenost a výška za vozem smysl
        if (bSeat && I < 2) { continue; }
        Out += FString::Printf(TEXT("\n%s %s:  %s"), I == CamRow ? TEXT("►") : TEXT("   "), CamNames[I], *Values[I]);
    }
    return Out + TEXT("\n\n↑ ↓ vybrat · ← → měnit\nBackspace výchozí · K zavřít");
}

void ATVAPlayerController::TickCamera()
{
    const FString Kind = CameraKind();
    if (Kind.IsEmpty())
    {
        bCamPanel = false;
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
    FTVACam C = CameraSet();
    if (bCamPanel)
    {
        const int32 First = bSeat ? 2 : 0, Last = bSeat ? 8 : 5;
        if (WasInputKeyJustPressed(EKeys::Up)) { --CamRow; }
        if (WasInputKeyJustPressed(EKeys::Down)) { ++CamRow; }
        CamRow = CamRow < First ? Last : (CamRow > Last ? First : CamRow);
        const float D = (WasInputKeyJustPressed(EKeys::Right) ? 1.f : 0.f) - (WasInputKeyJustPressed(EKeys::Left) ? 1.f : 0.f);
        const bool bReset = WasInputKeyJustPressed(EKeys::BackSpace);
        if (D != 0.f)
        {
            switch (CamRow)
            {
            case 0: C.Dist = FMath::Clamp(C.Dist + D * 0.1f, 0.4f, 2.5f); break;
            case 1: C.Height = FMath::Clamp(C.Height + D * 20.f, -100.f, 400.f); break;
            case 2: C.Tilt = FMath::Clamp(C.Tilt + D * 2.f, -24.f, 24.f); break;
            case 3: C.Fov = FMath::Clamp(C.Fov + D * 3.f, -30.f, 30.f); break;
            case 4: C.Sens = FMath::Clamp(C.Sens + D * 0.1f, 0.2f, 2.5f); break;
            case 5: C.bAuto = !C.bAuto; break;
            case 6: C.Seat.X = FMath::Clamp(C.Seat.X + D * 4.f, -40.f, 40.f); break;
            case 7: C.Seat.Y = FMath::Clamp(C.Seat.Y + D * 4.f, -32.f, 32.f); break;
            default: C.Seat.Z = FMath::Clamp(C.Seat.Z + D * 3.f, -18.f, 30.f); break;
            }
        }
        if (bReset) { C = FTVACam(); }
        if (D != 0.f || bReset) { GI->Save->Cams.Add(Kind, C); }
    }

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
