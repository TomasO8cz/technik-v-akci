#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Sound/SoundWaveProcedural.h"
#include "TVASound.generated.h"

class ATVAPlayerController;
class UAudioComponent;
class USoundAttenuation;

/** Nahrávka v paměti (16 bit PCM), sdílená všemi přehrávači. */
struct FTVAPcm
{
    TArray<uint8> Data;
    int32 Rate = 32000;
    int32 Channels = 1;
    bool bLoop = false;
    float Volume = 1.f; // doporučená hlasitost z katalogu
    float Seconds() const { return (float)Data.Num() / FMath::Max(1, Rate * Channels * 2); }
};

/** Přehrává PCM z paměti, smyčky navazují bez mezery. */
UCLASS()
class UTVAWave : public USoundWaveProcedural
{
    GENERATED_BODY()
public:
    TSharedPtr<FTVAPcm> Pcm;
    int32 Cursor = 0;
    virtual int32 OnGeneratePCMAudio(TArray<uint8>& OutAudio, int32 NumSamples) override;
};

/** Zvuky hry: dodávka, MHD, hlášení zastávek, ruch města a kroky. */
UCLASS()
class ATVASound : public AActor
{
    GENERATED_BODY()
public:
    void Init();
    void Tick3D(float DeltaSeconds, ATVAPlayerController* PC, float Level);
    /** bForget: po návratu znovu nastoupit a ohlásit linku. */
    void Silence(bool bForget);
    /** Kolik souborů se podařilo najít (pro zkoušku). */
    int32 Known() const { return Files.Num(); }

private:
    struct FVehicle
    {
        UAudioComponent* Drive = nullptr;
        UAudioComponent* Roll = nullptr;
        UAudioComponent* Stand = nullptr;
        FVector Last = FVector::ZeroVector;
        float Speed = 0.f;
        bool bDwell = false;
        bool bSeen = false;
    };

    TSharedPtr<FTVAPcm> Get(const FString& Key);
    UAudioComponent* Make(const FString& Key, const FVector* At);
    void Shot(const FString& Key, const FVector* At = nullptr, float Volume = 1.f);
    void Set(UAudioComponent*& C, const FString& Key, float Volume, float Pitch, const FVector* At);
    void Stop(UAudioComponent*& C);
    void TickCar(float DT, ATVAPlayerController* PC);
    void TickTransit(float DT, ATVAPlayerController* PC);
    void TickCity(float DT, ATVAPlayerController* PC);
    void TickAnnounce(float DT, ATVAPlayerController* PC);
    void Say(const TArray<FString>& Parts);
    FString Part(const TCHAR* Group, const FString& Name) const;

    TMap<FString, FString> Files;            // klíč -> soubor
    TMap<FString, bool> Loops;
    TMap<FString, float> Volumes;
    TMap<FString, TMap<FString, FString>> Speech; // hlaseni.json: skupina -> název -> soubor
    TMap<FString, TSharedPtr<FTVAPcm>> Cache;
    TMap<int32, FVehicle> Vehicles;
    UPROPERTY() TArray<UAudioComponent*> Kept; // smyčky držené naživu
    UPROPERTY() USoundAttenuation* Near = nullptr;
    UPROPERTY() UAudioComponent* Engine[4] = {};
    UPROPERTY() UAudioComponent* Tyres = nullptr;
    UPROPERTY() UAudioComponent* Horn = nullptr;
    UPROPERTY() UAudioComponent* Reverse = nullptr;
    UPROPERTY() UAudioComponent* Street = nullptr;
    UPROPERTY() UAudioComponent* Far = nullptr;
    UPROPERTY() UAudioComponent* Birds = nullptr;
    UPROPERTY() UAudioComponent* Speaking = nullptr;

    float Master = 1.f;
    float CarSpeed = 0.f;
    float Squeal = 0.f;
    float Bang = 0.f;
    bool bWasDriving = false;
    float Step = 0.f;
    float Scan = 0.f;
    TArray<FString> Queue;
    float Pause = 0.f;
    int32 RideTrip = -1;
    int32 RideDwell = -2;
};
