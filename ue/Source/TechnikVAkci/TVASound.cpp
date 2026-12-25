// Zvuky hry: soubory z ue/zvuky se čtou za běhu z Content/Data/zvuky.
#include "TVASound.h"
#include "TVAGame.h"
#include "TVAPawns.h"
#include "TVATransit.h"
#include "Components/AudioComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Dom/JsonObject.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Sound/SoundAttenuation.h"

namespace
{
    FString Root()
    {
        return TVAData::Dir() / TEXT("zvuky");
    }

    TSharedPtr<FJsonObject> Json(const FString& File)
    {
        FString Text;
        TSharedPtr<FJsonObject> Out;
        if (FFileHelper::LoadFileToString(Text, *File))
        {
            FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Out);
        }
        return Out;
    }
}

int32 UTVAWave::OnGeneratePCMAudio(TArray<uint8>& OutAudio, int32 NumSamples)
{
    if (!Pcm.IsValid() || Pcm->Data.Num() < 2)
    {
        return 0;
    }
    const int32 Total = Pcm->Data.Num() & ~1;
    if (!Pcm->bLoop && Cursor >= Total)
    {
        return 0;
    }
    OutAudio.SetNumUninitialized(NumSamples * 2);
    int32 Done = 0;
    while (Done < NumSamples * 2)
    {
        if (Cursor >= Total)
        {
            if (!Pcm->bLoop)
            {
                break;
            }
            Cursor = 0;
        }
        const int32 Take = FMath::Min(NumSamples * 2 - Done, Total - Cursor);
        FMemory::Memcpy(&OutAudio[Done], &Pcm->Data[Cursor], Take);
        Done += Take;
        Cursor += Take;
    }
    // konec nesmyčkové nahrávky: zbytek je ticho
    if (Done < NumSamples * 2)
    {
        FMemory::Memzero(&OutAudio[Done], NumSamples * 2 - Done);
    }
    return NumSamples;
}
void ATVASound::Init()
{
    if (const TSharedPtr<FJsonObject> K = Json(Root() / TEXT("katalog.json")))
    {
        for (const auto& Pair : K->Values)
        {
            const TSharedPtr<FJsonObject>* O = nullptr;
            FString File;
            if (Pair.Value->TryGetObject(O) && (*O)->TryGetStringField(TEXT("soubor"), File))
            {
                Files.Add(Pair.Key, File);
                bool bLoop = false;
                (*O)->TryGetBoolField(TEXT("smycka"), bLoop);
                Loops.Add(Pair.Key, bLoop);
                double V = 1.0;
                (*O)->TryGetNumberField(TEXT("hlasitost"), V);
                Volumes.Add(Pair.Key, (float)V);
            }
        }
    }
    if (const TSharedPtr<FJsonObject> H = Json(Root() / TEXT("hlaseni.json")))
    {
        for (const auto& Group : H->Values)
        {
            const TSharedPtr<FJsonObject>* O = nullptr;
            if (Group.Key != TEXT("texty") && Group.Value->TryGetObject(O))
            {
                TMap<FString, FString>& M = Speech.Add(Group.Key);
                for (const auto& E : (*O)->Values)
                {
                    FString File;
                    if (E.Value->TryGetString(File))
                    {
                        M.Add(E.Key, File);
                    }
                }
            }
        }
    }
    Near = NewObject<USoundAttenuation>(this);
    Near->Attenuation.bAttenuate = true;
    Near->Attenuation.bSpatialize = true;
    Near->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
    Near->Attenuation.AttenuationShapeExtents = FVector(700.f);
    Near->Attenuation.FalloffDistance = 4500.f;
    Near->Attenuation.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
}

/** Klíč z katalogu, nebo přímo cesta k souboru hlášení. */
TSharedPtr<FTVAPcm> ATVASound::Get(const FString& Key)
{
    if (const TSharedPtr<FTVAPcm>* Found = Cache.Find(Key))
    {
        return *Found;
    }
    const FString* Listed = Files.Find(Key);
    TArray<uint8> File;
    TSharedPtr<FTVAPcm> P;
    if (FFileHelper::LoadFileToArray(File, *(Root() / (Listed ? *Listed : Key)), FILEREAD_Silent) && File.Num() > 44 &&
        FMemory::Memcmp(File.GetData(), "RIFF", 4) == 0)
    {
        int32 Pos = 12, Bits = 0;
        uint16 Channels = 0, B16 = 0;
        int32 Rate = 0;
        while (Pos + 8 <= File.Num())
        {
            int32 Size = 0;
            FMemory::Memcpy(&Size, &File[Pos + 4], 4);
            if (Size < 0)
            {
                break;
            }
            if (FMemory::Memcmp(&File[Pos], "fmt ", 4) == 0 && Pos + 24 <= File.Num())
            {
                FMemory::Memcpy(&Channels, &File[Pos + 10], 2);
                FMemory::Memcpy(&Rate, &File[Pos + 12], 4);
                FMemory::Memcpy(&B16, &File[Pos + 22], 2);
                Bits = B16;
            }
            else if (FMemory::Memcmp(&File[Pos], "data", 4) == 0 && Bits == 16 && Rate > 0 && Channels > 0)
            {
                P = MakeShared<FTVAPcm>();
                P->Rate = Rate;
                P->Channels = Channels;
                P->Data.Append(&File[Pos + 8], FMath::Min(Size, File.Num() - Pos - 8));
                P->bLoop = Loops.FindRef(Key);
                P->Volume = Volumes.Contains(Key) ? Volumes[Key] : 0.9f;
                break;
            }
            Pos += 8 + Size + (Size & 1);
        }
    }
    Cache.Add(Key, P);
    return P;
}

UAudioComponent* ATVASound::Make(const FString& Key, const FVector* At)
{
    const TSharedPtr<FTVAPcm> P = Get(Key);
    if (!P.IsValid() || !GEngine->UseSound())
    {
        return nullptr;
    }
    UTVAWave* Wave = NewObject<UTVAWave>(this);
    Wave->Pcm = P;
    Wave->SetSampleRate(P->Rate);
    Wave->NumChannels = P->Channels;
    Wave->Duration = P->bLoop ? INDEFINITELY_LOOPING_DURATION : P->Seconds();
    Wave->bLooping = P->bLoop;
    Wave->VirtualizationMode = EVirtualizationMode::PlayWhenSilent;
    return At ? UGameplayStatics::SpawnSoundAtLocation(this, Wave, *At, FRotator::ZeroRotator, 0.001f, 1.f, 0.f, Near, nullptr, false)
              : UGameplayStatics::CreateSound2D(this, Wave, 0.001f, 1.f, 0.f, nullptr, false, false);
}

void ATVASound::Shot(const FString& Key, const FVector* At, float Volume)
{
    if (UAudioComponent* C = Make(Key, At))
    {
        C->SetVolumeMultiplier(FMath::Max(0.001f, Volume * Get(Key)->Volume * Master));
        C->bAutoDestroy = true;
        C->Play();
        C->StopDelayed(Get(Key)->Seconds() + 0.15f);
    }
}

/** Smyčka: vytvoří se při první potřebě, pak se jen ladí hlasitost a výška. */
void ATVASound::Set(UAudioComponent*& C, const FString& Key, float Volume, float Pitch, const FVector* At)
{
    if (!C)
    {
        if (Volume <= 0.01f)
        {
            return;
        }
        C = Make(Key, At);
        if (!C)
        {
            return;
        }
        Kept.Add(C);
        C->Play();
    }
    const TSharedPtr<FTVAPcm> P = Get(Key);
    C->SetVolumeMultiplier(FMath::Max(0.001f, Volume * (P.IsValid() ? P->Volume : 1.f) * Master));
    C->SetPitchMultiplier(FMath::Clamp(Pitch, 0.3f, 2.f));
    if (At)
    {
        C->SetWorldLocation(*At);
    }
}

void ATVASound::Stop(UAudioComponent*& C)
{
    if (C)
    {
        C->Stop();
        C->DestroyComponent();
        Kept.Remove(C);
        C = nullptr;
    }
}

void ATVASound::Silence(bool bForget)
{
    for (int32 I = 0; I < 4; ++I)
    {
        Stop(Engine[I]);
    }
    Stop(Tyres);
    Stop(Horn);
    Stop(Reverse);
    Stop(Street);
    Stop(Far);
    Stop(Birds);
    Stop(Speaking);
    for (auto& Pair : Vehicles)
    {
        Stop(Pair.Value.Drive);
        Stop(Pair.Value.Roll);
        Stop(Pair.Value.Stand);
    }
    Vehicles.Reset();
    Queue.Reset();
    if (bForget)
    {
        RideTrip = -1;
        RideDwell = -2;
        bWasDriving = false;
    }
}

void ATVASound::Tick3D(float DeltaSeconds, ATVAPlayerController* PC, float Level)
{
    Master = PC->Game()->Save->Volume * Level;
    TickCar(DeltaSeconds, PC);
    TickTransit(DeltaSeconds, PC);
    TickAnnounce(DeltaSeconds, PC);
    TickCity(DeltaSeconds, PC);
}

void ATVASound::TickCar(float DT, ATVAPlayerController* PC)
{
    ATVACar* Car = PC->IsDriving() ? Cast<ATVACar>(PC->GetPawn()) : nullptr;
    if (!Car)
    {
        if (bWasDriving)
        {
            bWasDriving = false;
            for (int32 I = 0; I < 4; ++I)
            {
                Stop(Engine[I]);
            }
            Stop(Tyres);
            Stop(Horn);
            Stop(Reverse);
            Shot(TEXT("vozidla/auto/vypnuti"));
            Shot(TEXT("vozidla/auto/dvere_zavrit"), nullptr, 0.8f);
        }
        return;
    }
    if (!bWasDriving)
    {
        bWasDriving = true;
        CarSpeed = 0.f;
        Shot(TEXT("vozidla/auto/dvere_zavrit"));
        Shot(TEXT("vozidla/auto/start"));
    }
    const float Signed = Car->Velocity(); // cm/s
    const float Kmh = FMath::Abs(Signed) * 0.036f;
    // prudké brzdění a náraz podle změny rychlosti
    const float Change = (FMath::Abs(CarSpeed) - FMath::Abs(Signed)) / FMath::Max(0.001f, DT);
    Squeal -= DT;
    Bang -= DT;
    const float Before = FMath::Abs(CarSpeed) * 0.036f;
    if (Bang <= 0.f && FMath::Abs(CarSpeed) - FMath::Abs(Signed) > 250.f && Change > 2500.f)
    {
        Bang = 0.8f;
        Shot(Before < 15.f ? TEXT("vozidla/auto/naraz_lehky") : Before < 40.f ? TEXT("vozidla/auto/naraz_stredni") : TEXT("vozidla/auto/naraz_tezky"));
    }
    else if (Squeal <= 0.f && Kmh > 30.f && Change > 900.f && Change < 2500.f)
    {
        Squeal = 2.f;
        Shot(TEXT("vozidla/auto/brzdy_pisk"), nullptr, 0.7f);
    }
    CarSpeed = Signed;

    // stupně 0–20–40–60–90 km/h, v každém otáčky 900 až 3100
    static const float Gears[] = {0.f, 20.f, 40.f, 60.f, 95.f};
    float Rpm = 820.f;
    for (int32 G = 0; G < 4; ++G)
    {
        if (Kmh >= Gears[G])
        {
            Rpm = FMath::Min(3300.f, 900.f + (Kmh - Gears[G]) / (Gears[G + 1] - Gears[G]) * 2200.f);
        }
    }
    if (Kmh < 1.f)
    {
        Rpm = 820.f;
    }
    static const float Samples[] = {820.f, 1500.f, 2300.f, 3200.f};
    static const TCHAR* Names[] = {TEXT("vozidla/auto/motor_0820"), TEXT("vozidla/auto/motor_1500"), TEXT("vozidla/auto/motor_2300"),
                                   TEXT("vozidla/auto/motor_3200")};
    for (int32 I = 0; I < 4; ++I)
    {
        float W = 0.f;
        if (I > 0 && Rpm <= Samples[I] && Rpm > Samples[I - 1])
        {
            W = (Rpm - Samples[I - 1]) / (Samples[I] - Samples[I - 1]);
        }
        else if (I < 3 && Rpm >= Samples[I] && Rpm < Samples[I + 1])
        {
            W = 1.f - (Rpm - Samples[I]) / (Samples[I + 1] - Samples[I]);
        }
        else if ((I == 0 && Rpm <= Samples[0]) || (I == 3 && Rpm >= Samples[3]))
        {
            W = 1.f;
        }
        Set(Engine[I], Names[I], FMath::Max(0.002f, W), Rpm / Samples[I], nullptr);
        if (!Engine[I])
        {
            Set(Engine[I], Names[I], 0.02f, 1.f, nullptr);
        }
    }
    Set(Tyres, TEXT("vozidla/auto/valeni"), FMath::Min(1.f, Kmh / 60.f), 0.7f + FMath::Min(0.6f, Kmh / 130.f), nullptr);
    if (Signed < -30.f)
    {
        Set(Reverse, TEXT("vozidla/auto/couvani"), 0.8f, 1.f, nullptr);
    }
    else
    {
        Stop(Reverse);
    }
    if (PC->IsInputKeyDown(EKeys::B) || PC->IsInputKeyDown(EKeys::Gamepad_LeftThumbstick))
    {
        Set(Horn, TEXT("vozidla/auto/klakson_smycka"), 1.f, 1.f, nullptr);
    }
    else
    {
        Stop(Horn);
    }
}

void ATVASound::TickTransit(float DT, ATVAPlayerController* PC)
{
    ATVATransit* Tr = PC->GetTransit();
    if (!Tr)
    {
        return;
    }
    TArray<FTVAHeard> Heard;
    Tr->Nearby(PC->PlayerPos(), 5000.0, PC->Clock(), PC->Riding(), 4, Heard);
    for (auto& Pair : Vehicles)
    {
        Pair.Value.bSeen = false;
    }
    for (const FTVAHeard& H : Heard)
    {
        const bool bNew = !Vehicles.Contains(H.Trip);
        FVehicle& V = Vehicles.FindOrAdd(H.Trip);
        V.bSeen = true;
        const float Raw = bNew || DT <= 0.f ? 0.f : FMath::Min(2000.0, FVector::Dist2D(H.Pos, V.Last) / DT);
        V.Speed = FMath::FInterpTo(V.Speed, Raw, DT, 4.f);
        V.Last = H.Pos;
        const float Kmh = V.Speed * 0.036f;
        const bool bTram = H.Type == TEXT("tram"), bTrolley = H.Type == TEXT("trolejbus");
        const FString Kind = bTram ? TEXT("vozidla/tramvaj/") : bTrolley ? TEXT("vozidla/trolejbus/") : TEXT("vozidla/autobus/");
        const FVector At = H.Pos + FVector(0, 0, 150);
        if (bTram || bTrolley)
        {
            Set(V.Drive, Kind + TEXT("pohon"), FMath::Min(1.f, Kmh / 12.f), 0.3f + 0.7f * Kmh / 30.f, &At);
            Set(V.Stand, Kind + TEXT("stani"), Kmh < 2.f ? 0.8f : 0.02f, 1.f, &At);
        }
        else
        {
            Set(V.Drive, Kind + TEXT("motor_1200"), Kmh < 2.f ? 0.02f : 0.9f, 0.8f + FMath::Min(0.6f, Kmh / 70.f), &At);
            Set(V.Stand, Kind + TEXT("motor_0650"), Kmh < 2.f ? 0.8f : 0.02f, 1.f, &At);
        }
        Set(V.Roll, Kind + TEXT("valeni"), FMath::Min(1.f, Kmh / 45.f), 0.7f + FMath::Min(0.6f, Kmh / 100.f), &At);
        if (!bNew && H.bDwell != V.bDwell)
        {
            if (H.bDwell)
            {
                Shot(Kind + TEXT("brzdeni"), &At);
                Shot(TEXT("vozidla/mhd/dvere_otevrit"), &At);
            }
            else
            {
                Shot(TEXT("vozidla/mhd/dvere_zavrit"), &At);
                Shot(Kind + TEXT("rozjezd"), &At);
            }
        }
        V.bDwell = H.bDwell;
    }
    for (auto It = Vehicles.CreateIterator(); It; ++It)
    {
        if (!It.Value().bSeen)
        {
            Stop(It.Value().Drive);
            Stop(It.Value().Roll);
            Stop(It.Value().Stand);
            It.RemoveCurrent();
        }
    }
}

FString ATVASound::Part(const TCHAR* Group, const FString& Name) const
{
    const TMap<FString, FString>* G = Speech.Find(Group);
    const FString* F = G ? G->Find(Name) : nullptr;
    return F ? *F : FString();
}

/** Hlášení se řadí za sebe; když se jich nahromadí moc, staré se zahodí. */
void ATVASound::Say(const TArray<FString>& Parts)
{
    if (Queue.Num() > 5)
    {
        Queue.Reset();
    }
    for (const FString& P : Parts)
    {
        if (!P.IsEmpty())
        {
            Queue.Add(P);
        }
    }
}

/** Hlášení: ve voze hráče po rozjezdu příští zastávka, při příjezdu její jméno. */
void ATVASound::TickAnnounce(float DT, ATVAPlayerController* PC)
{
    Pause -= DT;
    if (Pause <= 0.f && Queue.Num())
    {
        const FString Next = Queue[0];
        Queue.RemoveAt(0);
        Stop(Speaking);
        Speaking = Make(Next, nullptr);
        const TSharedPtr<FTVAPcm> P = Get(Next);
        if (Speaking && P.IsValid())
        {
            Speaking->SetVolumeMultiplier(FMath::Max(0.001f, Master));
            Speaking->Play();
            Pause = P->Seconds() + 0.15f;
        }
    }
    else if (Pause <= 0.f && Speaking)
    {
        Stop(Speaking);
    }

    ATVATransit* Tr = PC->GetTransit();
    const int32 Trip = PC->Riding();
    FVector Pos;
    float Yaw;
    int32 Dwell = -1, Next = -1;
    if (!Tr || Trip < 0 || !Tr->State(Trip, PC->Clock(), Pos, Yaw, Dwell, Next))
    {
        RideTrip = -1;
        RideDwell = -2;
        return;
    }
    const FString Gong = TEXT("hlaseni/gong");
    FString Line, Dest;
    Tr->TripInfo(Trip, Line, Dest);
    if (Trip != RideTrip)
    {
        RideTrip = Trip;
        RideDwell = Dwell;
        Queue.Reset();
        Stop(Speaking);
        Pause = 0.f;
        Say({Gong, Part(TEXT("linky"), Line), Part(TEXT("smery"), Dest)});
        return;
    }
    if (Dwell == RideDwell)
    {
        return;
    }
    if (Dwell < 0)
    {
        const FString Name = Tr->StopName(Trip, Next);
        if (!Name.IsEmpty())
        {
            Say({Gong, Part(TEXT("spolecne"), TEXT("pristi_zastavka")), Part(TEXT("zastavky"), Name)});
        }
    }
    else
    {
        TArray<FString> Parts = {Gong, Part(TEXT("zastavky"), Tr->StopName(Trip, Dwell))};
        if (Tr->StopName(Trip, Dwell + 1).IsEmpty())
        {
            Parts.Add(Part(TEXT("spolecne"), TEXT("konecna")));
        }
        Say(Parts);
    }
    RideDwell = Dwell;
}

void ATVASound::TickCity(float DT, ATVAPlayerController* PC)
{
    // ruch ulice podle toho, jak rušná je městská část
    const bool bBusy = PC->CrowdLimit() >= 48;
    const float Inside = PC->Riding() >= 0 || PC->IsDriving() ? 0.4f : 1.f;
    Set(Street, TEXT("mesto/ulice"), (bBusy ? 0.8f : 0.3f) * Inside, 1.f, nullptr);
    Set(Far, TEXT("mesto/mesto_vzdalene"), (bBusy ? 0.3f : 0.8f) * Inside, 1.f, nullptr);
    const int32 Hour = (int32)PC->Clock() % 86400 / 3600;
    Set(Birds, TEXT("mesto/ptaci"), (bBusy || Hour < 5 || Hour >= 20 ? 0.02f : 0.7f) * Inside, 1.f, nullptr);

    const ATVACharacter* Hero = Cast<ATVACharacter>(PC->GetPawn());
    const float Speed = Hero && !Hero->IsHidden() ? Hero->GetVelocity().Size2D() : 0.f;
    Step -= DT;
    if (Speed > 40.f && Hero->GetCharacterMovement()->IsMovingOnGround() && Step <= 0.f)
    {
        Step = Speed > 560.f ? 0.27f : Speed > 330.f ? 0.33f : 0.5f;
        Shot(FString::Printf(TEXT("mesto/krok_dlazba_%d"), FMath::RandRange(1, 6)), nullptr, Speed > 330.f ? 0.8f : 0.55f);
    }
}
