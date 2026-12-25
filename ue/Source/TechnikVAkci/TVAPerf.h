#pragma once

#include "CoreMinimal.h"
#include "HAL/PlatformTime.h"

/** Čas strávený v jednotlivých částech hry na herním vlákně (měření plynulosti, -TVACheck=vykon). */
struct FTVAPerf
{
    enum EPart { Tiles, Traffic, Transit, Crowd, Sound, Count };
    double Sum[Count] = {}, Max[Count] = {};

    FString Take()
    {
        static const TCHAR* Names[] = {TEXT("dlaždice"), TEXT("auta"), TEXT("MHD"), TEXT("chodci"), TEXT("zvuk")};
        FString Out;
        for (int32 I = 0; I < Count; ++I)
        {
            Out += FString::Printf(TEXT("%s celkem %.0f ms (max %.0f) "), Names[I], Sum[I], Max[I]);
            Sum[I] = Max[I] = 0;
        }
        return Out;
    }
};

extern FTVAPerf GTVAPerf;

struct FTVAPerfScope
{
    FTVAPerf::EPart Part;
    double Start;
    FTVAPerfScope(FTVAPerf::EPart InPart) : Part(InPart), Start(FPlatformTime::Seconds()) {}
    ~FTVAPerfScope()
    {
        const double Ms = (FPlatformTime::Seconds() - Start) * 1000.0;
        GTVAPerf.Sum[Part] += Ms;
        GTVAPerf.Max[Part] = FMath::Max(GTVAPerf.Max[Part], Ms);
    }
};
