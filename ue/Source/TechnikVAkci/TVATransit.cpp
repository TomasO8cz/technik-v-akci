#include "TVATransit.h"
#include "TVACity.h"
#include "TVARoads.h"
#include "TVAData.h"
#include "TechnikVAkci.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Algo/BinarySearch.h"
#include "Engine/StaticMesh.h"

typedef TSharedPtr<FJsonObject> FObj;
typedef TArray<TSharedPtr<FJsonValue>> FArr;

namespace
{
    /** Český státní nebo ostatní svátek: MHD v ten den jezdí jako v neděli. */
    bool IsHoliday(const FDateTime& T)
    {
        const int32 Y = T.GetYear(), M = T.GetMonth(), D = T.GetDay();
        const int32 Fixed[][2] = {{1, 1}, {5, 1}, {5, 8}, {7, 5}, {7, 6}, {9, 28}, {10, 28}, {11, 17}, {12, 24}, {12, 25}, {12, 26}};
        for (const auto& F : Fixed)
        {
            if (M == F[0] && D == F[1])
            {
                return true;
            }
        }
        // Velikonoce (gregoriánský výpočet): Velký pátek a Velikonoční pondělí
        const int32 A = Y % 19, B = Y / 100, C = Y % 100;
        const int32 H = (19 * A + B - B / 4 - (B - (B + 8) / 25 + 1) / 3 + 15) % 30;
        const int32 L = (32 + 2 * (B % 4) + 2 * (C / 4) - H - C % 4) % 7;
        const int32 N = H + L - 7 * ((A + 11 * H + 22 * L) / 451) + 114;
        const FDateTime Easter(Y, N / 31, N % 31 + 1);
        const int32 Diff = (FDateTime(Y, M, D) - Easter).GetDays();
        return Diff == -2 || Diff == 1;
    }
    FArr ArrayOf(const FObj& O, const TCHAR* Key)
    {
        const FArr* A = nullptr;
        return O.IsValid() && O->TryGetArrayField(Key, A) ? *A : FArr();
    }

    TSharedPtr<FJsonValue> Parse(const FString& Path)
    {
        FString Text;
        TSharedPtr<FJsonValue> Root;
        if (TVAData::ReadText(Path, Text))
        {
            TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Text);
            if (!FJsonSerializer::Deserialize(Reader, Root))
            {
                UE_LOG(LogTVA, Error, TEXT("Vadný JSON %s"), *Path);
            }
        }
        return Root;
    }
}

FVector2D FTVARoute::At(double S, FVector2D& Dir) const
{
    if (Pts.Num() < 2)
    {
        Dir = FVector2D(1, 0);
        return Pts.Num() ? Pts[0] : FVector2D::ZeroVector;
    }
    const int32 I = FMath::Clamp(Algo::UpperBound(Len, S) - 1, 0, Pts.Num() - 2);
    const double L = FMath::Max(1.0, Len[I + 1] - Len[I]);
    Dir = (Pts[I + 1] - Pts[I]).GetSafeNormal();
    return Pts[I] + (Pts[I + 1] - Pts[I]) * ((S - Len[I]) / L);
}

ATVATransit::ATVATransit()
{
    RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void ATVATransit::LoadModels()
{
    TSharedPtr<FJsonValue> Root = Parse(TVAData::Dir() / TEXT("vozy/katalog.json"));
    if (Root.IsValid() && Root->Type == EJson::Array)
    {
        for (const auto& V : Root->AsArray())
        {
            const FObj O = V->AsObject();
            FTVAModel M;
            const FString Id = O->GetStringField(TEXT("id"));
            M.Id = Id;
            M.Type = O->GetStringField(TEXT("typ"));
            O->TryGetNumberField(TEXT("pocet_2025"), M.Count);
            M.Count = FMath::Max(1, M.Count);
            for (const auto& PV : ArrayOf(O, TEXT("clanky")))
            {
                const FObj P = PV->AsObject();
                FTVAPart Part;
                const FString Name = FPaths::GetBaseFilename(P->GetStringField(TEXT("fbx")));
                Part.Mesh = FString::Printf(TEXT("/Game/Vozy/%s/SM_%s.SM_%s"), *Id, *Name, *Name);
                P->TryGetNumberField(TEXT("delka_cm"), Part.Length);
                P->TryGetNumberField(TEXT("mezera_cm"), Part.Gap);
                FArr Axles = ArrayOf(P, TEXT("podvozky_x_cm"));
                if (!Axles.Num())
                {
                    Axles = ArrayOf(P, TEXT("napravy_x_cm"));
                }
                Part.Base = Axles.Num() >= 2 ? FMath::Abs(Axles.Last()->AsNumber() - Axles[0]->AsNumber()) : Part.Length * 0.55f;
                M.Parts.Add(Part);
            }
            const FObj* D = nullptr;
            if (O->TryGetObjectField(TEXT("displej_celo"), D))
            {
                M.Display = FVector((*D)->GetNumberField(TEXT("x")), (*D)->GetNumberField(TEXT("y")), (*D)->GetNumberField(TEXT("z")));
            }
            if (M.Parts.Num() && LoadObject<UStaticMesh>(nullptr, *M.Parts[0].Mesh, nullptr, LOAD_NoWarn | LOAD_Quiet))
            {
                Models.Add(MoveTemp(M));
            }
        }
    }
    // náhradní kvádry pro typy bez modelu
    for (const TCHAR* Type : {TEXT("tram"), TEXT("trolejbus"), TEXT("bus")})
    {
        if (!Models.ContainsByPredicate([&](const FTVAModel& M) { return M.Type == Type; }))
        {
            FTVAModel M;
            M.Id = FString(TEXT("nahradni_")) + Type;
            M.Type = Type;
            const bool bTram = FCString::Strcmp(Type, TEXT("tram")) == 0;
            for (int32 I = 0; I < (bTram ? 3 : 1); ++I)
            {
                FTVAPart P;
                P.Length = bTram ? 950.f : 1200.f;
                P.Gap = 60.f;
                P.Base = bTram ? 500.f : 600.f;
                M.Parts.Add(P);
            }
            M.Display = FVector(M.Parts[0].Length * 0.5f, 0, 270.f);
            Models.Add(MoveTemp(M));
        }
    }
}

bool ATVATransit::Load(ATVACity* InCity)
{
    City = InCity;
    const TSharedPtr<FJsonValue> Value = Parse(TVAData::Dir() / TEXT("dpmb/dpmb.json"));
    if (!Value.IsValid() || Value->Type != EJson::Object)
    {
        UE_LOG(LogTVA, Warning, TEXT("Jízdní řády nejsou k dispozici (Content/Data/dpmb/dpmb.json)."));
        return false;
    }
    const FObj Root = Value->AsObject();
    FString Source, Date;
    Root->TryGetStringField(TEXT("zdroj"), Source);
    Root->TryGetStringField(TEXT("stazeno"), Date);
    Info = Date.IsEmpty() ? FString() : TEXT("Data stažena ") + Date + TEXT(". Ve svátky se jezdí podle nedělního řádu.");

    for (const auto& V : ArrayOf(Root, TEXT("zastavky")))
    {
        const FObj O = V->AsObject();
        FTVAStop S;
        S.Name = O->GetStringField(TEXT("nazev"));
        S.Pos = FVector2D(O->GetNumberField(TEXT("x")), O->GetNumberField(TEXT("y")));
        Stops.Add(MoveTemp(S));
    }
    TMap<FString, int32> ByNumber;
    for (const auto& V : ArrayOf(Root, TEXT("linky")))
    {
        const FObj O = V->AsObject();
        FTVABusLine L;
        if (!O->TryGetStringField(TEXT("cislo"), L.Number))
        {
            L.Number = FString::FromInt((int32)O->GetNumberField(TEXT("cislo")));
        }
        O->TryGetStringField(TEXT("typ"), L.Type);
        ByNumber.Add(L.Number, Lines.Num());
        Lines.Add(L);
    }
    for (const auto& V : ArrayOf(Root, TEXT("trasy")))
    {
        const FArr Flat = ArrayOf(V->AsObject(), TEXT("body"));
        FTVARoute R;
        double Sum = 0;
        for (int32 I = 0; I + 1 < Flat.Num(); I += 2)
        {
            const FVector2D P(Flat[I]->AsNumber(), Flat[I + 1]->AsNumber());
            if (R.Pts.Num())
            {
                Sum += FVector2D::Distance(R.Pts.Last(), P);
            }
            R.Pts.Add(P);
            R.Len.Add(Sum);
        }
        for (const auto& H : ArrayOf(V->AsObject(), TEXT("skryte")))
        {
            const FArr& Range = H->AsArray();
            if (Range.Num() == 2)
            {
                R.Hidden.Add(FVector2D(Range[0]->AsNumber(), Range[1]->AsNumber()));
            }
        }
        Routes.Add(MoveTemp(R));
    }
    for (const auto& V : ArrayOf(Root, TEXT("vzory")))
    {
        const FObj O = V->AsObject();
        FTVAPattern P;
        const TSharedPtr<FJsonValue> Line = O->TryGetField(TEXT("linka"));
        if (Line.IsValid())
        {
            P.Line = Line->Type == EJson::String ? ByNumber.FindRef(Line->AsString()) : (int32)Line->AsNumber();
        }
        P.Route = (int32)O->GetNumberField(TEXT("trasa"));
        O->TryGetStringField(TEXT("cil"), P.Dest);
        for (const auto& X : ArrayOf(O, TEXT("zastavky"))) { P.Stops.Add((int32)X->AsNumber()); }
        for (const auto& X : ArrayOf(O, TEXT("cas"))) { P.Times.Add((int32)X->AsNumber()); }
        for (const auto& X : ArrayOf(O, TEXT("vzdalenost"))) { P.Dist.Add(X->AsNumber()); }
        const bool bOk = P.Stops.Num() >= 2 && P.Times.Num() == P.Stops.Num() && P.Dist.Num() == P.Stops.Num() &&
                         Lines.IsValidIndex(P.Line) && Routes.IsValidIndex(P.Route);
        if (!bOk)
        {
            P.Stops.Empty();
        }
        Patterns.Add(MoveTemp(P));
    }

    FObj Days;
    const FObj* J = nullptr;
    if (Root->TryGetObjectField(TEXT("jizdy"), J))
    {
        Days = *J;
    }
    const FDateTime Today = FDateTime::Now();
    const EDayOfWeek Day = Today.GetDayOfWeek();
    const TCHAR* Key = Day == EDayOfWeek::Sunday || IsHoliday(Today) ? TEXT("nedele") : Day == EDayOfWeek::Saturday ? TEXT("sobota") : TEXT("vsedni");
    for (const auto& V : ArrayOf(Days, Key))
    {
        const FArr& T = V->AsArray();
        const int32 P = (int32)T[0]->AsNumber(), Start = (int32)T[1]->AsNumber();
        if (Patterns.IsValidIndex(P) && Patterns[P].Stops.Num())
        {
            Trips.Add({P, Start});
            Patterns[P].Starts.Add(Start);
        }
    }
    for (int32 P = 0; P < Patterns.Num(); ++P)
    {
        Patterns[P].Starts.Sort();
        for (int32 I = 0; I < Patterns[P].Stops.Num(); ++I)
        {
            if (Stops.IsValidIndex(Patterns[P].Stops[I]))
            {
                Stops[Patterns[P].Stops[I]].Patterns.Add(TPair<int32, int32>(P, I));
            }
        }
    }
    LoadModels();
    UE_LOG(LogTVA, Display, TEXT("Doprava: %d zastávek, %d linek, %d spojů dnes, %d modelů"),
           Stops.Num(), Lines.Num(), Trips.Num(), Models.Num());
    return Trips.Num() > 0;
}

/** Poloha spoje v čase: stojí v zastávce před odjezdem, mezi zastávkami se rozjíždí a brzdí. */
bool ATVATransit::Locate(const FTVATrip& T, float Time, double& S, int32& Dwell, int32& Next) const
{
    const FTVAPattern& P = Patterns[T.Pattern];
    const float Tau = Time - T.Start;
    const int32 N = P.Stops.Num();
    Dwell = -1;
    if (Tau < P.Times[0] - 45.f || Tau > P.Times[N - 1] + 20.f)
    {
        return false;
    }
    if (Tau <= P.Times[0])
    {
        S = P.Dist[0];
        Dwell = 0;
        Next = 1;
        return true;
    }
    for (int32 I = 0; I + 1 < N; ++I)
    {
        if (Tau <= P.Times[I + 1])
        {
            const float Span = FMath::Max(1, P.Times[I + 1] - P.Times[I]);
            const float Stand = I + 2 < N ? FMath::Min(18.f, Span * 0.35f) : 0.f;
            const float Move = FMath::Max(1.f, Span - Stand);
            const float A = FMath::Clamp((Tau - P.Times[I]) / Move, 0.f, 1.f);
            // rozjezd a brzdění vždy čtvrtinu času, mezi nimi stálá rychlost
            const float Acc = 0.25f, Cruise = 1.f / (1.f - Acc);
            const float Ease = A < Acc       ? Cruise * A * A / (2.f * Acc)
                               : A <= 1 - Acc ? Cruise * (Acc * 0.5f + A - Acc)
                                              : 1.f - Cruise * (1.f - A) * (1.f - A) / (2.f * Acc);
            S = FMath::Lerp(P.Dist[I], P.Dist[I + 1], (double)Ease);
            Next = I + 1;
            if (A >= 1.f)
            {
                Dwell = I + 1;
                Next = FMath::Min(I + 2, N - 1);
            }
            return true;
        }
    }
    S = P.Dist[N - 1];
    Dwell = N - 1;
    Next = N - 1;
    return true;
}

void ATVATransit::Spawn(int32 Trip)
{
    const FTVAPattern& P = Patterns[Trips[Trip].Pattern];
    const FString& Type = Lines[P.Line].Type;
    TArray<int32> Fit;
    int32 Total = 0;
    for (int32 I = 0; I < Models.Num(); ++I)
    {
        if (Models[I].Type == Type || (Type != TEXT("tram") && Type != TEXT("trolejbus") && Models[I].Type == TEXT("bus")))
        {
            Fit.Add(I);
            Total += Models[I].Count;
        }
    }
    // vážený výběr podle počtu vozů v parku, pro tentýž spoj vždy stejný
    int32 Pick = Total > 0 ? static_cast<int32>((static_cast<uint32>(Trip) * 2654435761u >> 8) % static_cast<uint32>(Total)) : 0;
    int32 Model = 0;
    for (int32 I : Fit)
    {
        Model = I;
        Pick -= Models[I].Count;
        if (Pick < 0)
        {
            break;
        }
    }
    Live.Add(Trip, Build(Model, Lines[P.Line].Number));
}

FTVAVehicleActor ATVATransit::Build(int32 Model, const FString& Number)
{
    FTVAVehicleActor V;
    V.Model = Model;
    const FTVAModel& M = Models[V.Model];
    UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
    UMaterialInterface* Tint = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Generated/M_Tint.M_Tint"));
    for (int32 I = 0; I < M.Parts.Num(); ++I)
    {
        const FTVAPart& Part = M.Parts[I];
        USceneComponent* Holder = NewObject<USceneComponent>(this);
        Holder->SetMobility(EComponentMobility::Movable);
        Holder->SetupAttachment(RootComponent);
        Holder->RegisterComponent();
        V.Parts.Add(Holder);

        auto AddMesh = [&](UStaticMesh* Mesh, const FTransform& Rel, const FLinearColor* Color)
        {
            UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
            C->SetMobility(EComponentMobility::Movable);
            C->SetStaticMesh(Mesh);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetupAttachment(Holder);
            C->SetRelativeTransform(Rel);
            C->RegisterComponent();
            if (Color && Tint)
            {
                UMaterialInstanceDynamic* D = UMaterialInstanceDynamic::Create(Tint, C);
                D->SetVectorParameterValue(TEXT("Color"), *Color);
                D->SetScalarParameterValue(TEXT("Rough"), 0.35f);
                C->SetMaterial(0, D);
            }
        };
        UStaticMesh* Asset = Part.Mesh.IsEmpty() ? nullptr : LoadObject<UStaticMesh>(nullptr, *Part.Mesh);
        if (Asset)
        {
            AddMesh(Asset, FTransform::Identity, nullptr);
        }
        else if (Cube)
        {
            const FLinearColor Red(0.55f, 0.02f, 0.02f), White(0.85f, 0.85f, 0.82f), Glass(0.02f, 0.05f, 0.08f);
            const float L = Part.Length / 100.f;
            AddMesh(Cube, FTransform(FRotator::ZeroRotator, FVector(0, 0, 90), FVector(L, 2.45f, 1.1f)), &Red);
            AddMesh(Cube, FTransform(FRotator::ZeroRotator, FVector(0, 0, 190), FVector(L * 0.98f, 2.4f, 0.9f)), &Glass);
            AddMesh(Cube, FTransform(FRotator::ZeroRotator, FVector(0, 0, 260), FVector(L, 2.45f, 0.5f)), &White);
        }

        UBoxComponent* Box = NewObject<UBoxComponent>(this);
        Box->SetMobility(EComponentMobility::Movable);
        Box->InitBoxExtent(FVector(Part.Length * 0.5f, 125.f, 160.f));
        Box->SetupAttachment(Holder);
        Box->SetRelativeLocation(FVector(0, 0, 175.f));
        Box->SetCollisionProfileName(TEXT("BlockAll"));
        Box->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore); // kamera jinak skáče hráči do zad
        Box->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Box->RegisterComponent();
        V.Boxes.Add(Box);

        if (I == 0)
        {
            UTextRenderComponent* T = NewObject<UTextRenderComponent>(this);
            T->SetMobility(EComponentMobility::Movable);
            T->SetupAttachment(Holder);
            T->SetRelativeLocation(M.Display + FVector(4, 0, 0));
            T->SetHorizontalAlignment(EHTA_Center);
            T->SetVerticalAlignment(EVRTA_TextCenter);
            T->SetWorldSize(34.f);
            T->SetTextRenderColor(FColor(255, 170, 30));
            T->SetText(FText::FromString(Number));
            T->RegisterComponent();
        }
    }
    return V;
}

void ATVATransit::Destroy(FTVAVehicleActor& V)
{
    for (USceneComponent* Holder : V.Parts)
    {
        TArray<USceneComponent*> Kids;
        Holder->GetChildrenComponents(true, Kids);
        for (USceneComponent* C : Kids)
        {
            C->DestroyComponent();
        }
        Holder->DestroyComponent();
    }
    V.Parts.Reset();
    V.Boxes.Reset();
}

void ATVATransit::Remove(int32 Trip)
{
    if (FTVAVehicleActor* V = Live.Find(Trip))
    {
        Destroy(*V);
        Live.Remove(Trip);
    }
}

void ATVATransit::Preview(int32 Model, const FTVARoute& Route, double S)
{
    Destroy(Shown);
    if (Models.IsValidIndex(Model))
    {
        Shown = Build(Model, TEXT("31"));
        Arrange(Shown, Route, S);
    }
}

FString ATVATransit::PreviewReport(int32 Model) const
{
    FString Out;
    const FTVAModel& M = Models[Model];
    for (int32 I = 0; I < M.Parts.Num(); ++I)
    {
        const UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *M.Parts[I].Mesh);
        const FBox B = Mesh ? Mesh->GetBoundingBox() : FBox(ForceInit);
        Out += FString::Printf(TEXT("%s %s clanek %d: delka katalog %.0f, mesh X %.0f..%.0f  Y %.0f..%.0f  Z %.0f..%.0f\r\n"),
                               *M.Id, *M.Type, I, M.Parts[I].Length, B.Min.X, B.Max.X, B.Min.Y, B.Max.Y, B.Min.Z, B.Max.Z);
    }
    return Out;
}

void ATVATransit::Place(int32 Trip, double S)
{
    Arrange(Live[Trip], Routes[Patterns[Trips[Trip].Pattern].Route], S);
}

void ATVATransit::Arrange(FTVAVehicleActor& V, const FTVARoute& R, double S, float Lateral, float Rear)
{
    const FTVAModel& M = Models[V.Model];
    double Front = S + M.Parts[0].Length * 0.5; // zastávka je zhruba u prvního článku
    for (int32 I = 0; I < M.Parts.Num() && I < V.Parts.Num(); ++I)
    {
        const FTVAPart& Part = M.Parts[I];
        const double Mid = Front - Part.Length * 0.5;
        FVector2D D1, D2;
        FVector2D A = R.At(Mid + Part.Base * 0.5, D1);
        FVector2D B = R.At(Mid - Part.Base * 0.5, D2);
        A += FVector2D(-D1.Y, D1.X) * (I == 0 ? Lateral : Rear);
        B += FVector2D(-D2.Y, D2.X) * Rear;
        const FVector2D C = (A + B) * 0.5;
        const FVector2D Dir = (A - B).IsNearlyZero(1.0) ? D1 : (A - B).GetSafeNormal();
        float ZA = 0, ZB = 0;
        if (City)
        {
            City->HeightAt(A, ZA);
            City->HeightAt(B, ZB);
        }
        // trasa je osa ulice nebo trati: vůz patří doprava po směru jízdy
        const FVector2D Side(-Dir.Y, Dir.X);
        const FVector2D Pos = C + Side * (M.Type == TEXT("tram") ? (R.bOnRail ? 0.0 : 160.0) : 175.0);
        const float Yaw = FMath::RadiansToDegrees(FMath::Atan2(Dir.Y, Dir.X));
        const float Pitch = FMath::RadiansToDegrees(FMath::Atan2(ZA - ZB, FMath::Max(100.f, Part.Base)));
        V.Parts[I]->SetWorldLocationAndRotation(FVector(Pos.X, Pos.Y, (ZA + ZB) * 0.5f + 8.f), FRotator(Pitch, Yaw, 0));
        const bool bShow = !R.IsHidden(Mid);
        if (V.Parts[I]->IsVisible() != bShow)
        {
            V.Parts[I]->SetVisibility(bShow, true);
        }
        Front -= Part.Length + Part.Gap;
    }
}

void ATVATransit::Update(float Time, const FVector& Focus)
{
    if (!IsLoaded())
    {
        return;
    }
    const float DT = GetWorld()->GetDeltaSeconds();
    Now = Time;
    ScanTimer -= DT;
    const FVector2D F(Focus);
    if (ScanTimer <= 0.f)
    {
        ScanTimer = 1.f;
        Candidates.Reset();
        if (Driver.Trip >= 0)
        {
            Candidates.Add(Driver.Trip);
        }
        for (int32 I = 0; I < Trips.Num(); ++I)
        {
            if (I == Driver.Trip)
            {
                continue;
            }
            double S;
            int32 Dwell, Next;
            if (Locate(Trips[I], Time, S, Dwell, Next))
            {
                FVector2D Dir;
                if (FVector2D::DistSquared(Routes[Patterns[Trips[I].Pattern].Route].At(S, Dir), F) < FMath::Square(70000.0))
                {
                    Candidates.Add(I);
                }
            }
        }
        TArray<int32> Old;
        Live.GetKeys(Old);
        for (int32 I : Old)
        {
            if (!Candidates.Contains(I))
            {
                Remove(I);
            }
        }
    }
    int32 Created = 0;
    for (int32 I : Candidates)
    {
        double S;
        int32 Dwell, Next;
        if (I == Driver.Trip)
        {
            FTVAVehicleActor& V = Live[I];
            Arrange(V, Routes[Patterns[Trips[I].Pattern].Route], Driver.S, Driver.Lateral, Driver.Rear);
            for (UBoxComponent* B : V.Boxes)
            {
                B->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            }
            continue;
        }
        if (!Locate(Trips[I], Time, S, Dwell, Next))
        {
            Remove(I);
            continue;
        }
        if (!Live.Contains(I))
        {
            if (Live.Num() >= 40 || Created >= 2)
            {
                continue;
            }
            Spawn(I);
            ++Created;
        }
        Place(I, S);
        // kolize jen u stojícího vozu, jedoucí by hráče odhazoval
        for (UBoxComponent* B : Live[I].Boxes)
        {
            const ECollisionEnabled::Type Want = Dwell >= 0 && !Routes[Patterns[Trips[I].Pattern].Route].IsHidden(S) ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision;
            if (B->GetCollisionEnabled() != Want)
            {
                B->SetCollisionEnabled(Want);
            }
        }
    }
}

int32 ATVATransit::Boardable(const FVector& Pos) const
{
    int32 Best = -1;
    double BestD = 650.0;
    for (const auto& Pair : Live)
    {
        double S;
        int32 Dwell, Next;
        if (Pair.Key == Driver.Trip || !Locate(Trips[Pair.Key], Now, S, Dwell, Next) || Dwell < 0)
        {
            continue;
        }
        // kdo čeká u sloupku zastávky, ve které vůz stojí, nastoupí i z většího odstupu
        const TArray<int32>& Served = Patterns[Trips[Pair.Key].Pattern].Stops;
        const bool bAtStop = Served.IsValidIndex(Dwell) && Stops.IsValidIndex(Served[Dwell]) &&
                             FVector2D::Distance(Stops[Served[Dwell]].Pos, FVector2D(Pos)) < 1200.0;
        for (const USceneComponent* Part : Pair.Value.Parts)
        {
            const double D = FVector::Dist2D(Part->GetComponentLocation(), Pos) - (bAtStop ? 1000.0 : 0.0);
            if (D < BestD && Part->IsVisible())
            {
                BestD = D;
                Best = Pair.Key;
            }
        }
    }
    return Best;
}

bool ATVATransit::State(int32 Trip, float Time, FVector& Pos, float& Yaw, int32& DwellStop, int32& NextStop) const
{
    double S;
    if (Trips.IsValidIndex(Trip) && Trip == Driver.Trip)
    {
        const int32 Last = Patterns[Trips[Trip].Pattern].Stops.Num() - 1;
        S = Driver.S;
        DwellStop = Driver.bDoors ? FMath::Min(Driver.Next, Last) : -1;
        NextStop = FMath::Min(Driver.Next, Last);
    }
    else if (!Trips.IsValidIndex(Trip) || !Locate(Trips[Trip], Time, S, DwellStop, NextStop))
    {
        return false;
    }
    FVector2D Dir;
    FVector2D P = Routes[Patterns[Trips[Trip].Pattern].Route].At(S, Dir);
    P += FVector2D(-Dir.Y, Dir.X) * ((Lines[Patterns[Trips[Trip].Pattern].Line].Type == TEXT("tram") ? (Routes[Patterns[Trips[Trip].Pattern].Route].bOnRail ? 0.0 : 160.0) : 175.0) +
                                     (Trip == Driver.Trip ? Driver.Lateral : 0.f));
    float Z = 0;
    if (City)
    {
        City->HeightAt(P, Z);
    }
    Pos = FVector(P.X, P.Y, Z);
    Yaw = FMath::RadiansToDegrees(FMath::Atan2(Dir.Y, Dir.X));
    return true;
}

FString ATVATransit::TripLabel(int32 Trip) const
{
    if (!Trips.IsValidIndex(Trip))
    {
        return FString();
    }
    const FTVAPattern& P = Patterns[Trips[Trip].Pattern];
    const FString& Type = Lines[P.Line].Type;
    const TCHAR* Kind = Type == TEXT("tram") ? TEXT("šalina") : Type == TEXT("trolejbus") ? TEXT("trolejbus") : TEXT("autobus");
    return FString::Printf(TEXT("%s %s směr %s"), Kind, *Lines[P.Line].Number, *P.Dest);
}

FString ATVATransit::StopName(int32 Trip, int32 Index) const
{
    if (!Trips.IsValidIndex(Trip))
    {
        return FString();
    }
    const FTVAPattern& P = Patterns[Trips[Trip].Pattern];
    return P.Stops.IsValidIndex(Index) && Stops.IsValidIndex(P.Stops[Index]) ? Stops[P.Stops[Index]].Name : FString();
}

int32 ATVATransit::NearestStop(const FVector2D& Pos, double MaxDist) const
{
    int32 Best = -1;
    double BestD = MaxDist * MaxDist;
    for (int32 I = 0; I < Stops.Num(); ++I)
    {
        const double D = FVector2D::DistSquared(Stops[I].Pos, Pos);
        if (D < BestD && Stops[I].Patterns.Num())
        {
            BestD = D;
            Best = I;
        }
    }
    return Best;
}

bool ATVATransit::DoorAt(const FVector& Pos, FVector2D& Door) const
{
    const int32 Trip = Driver.Trip >= 0 && Driver.bDoors ? Driver.Trip : Boardable(Pos);
    FVector At;
    float Yaw;
    int32 Dwell, Next;
    if (Trip < 0 || !State(Trip, Now, At, Yaw, Dwell, Next) || FVector::Dist2D(At, Pos) > 2000.0)
    {
        return false;
    }
    const FVector2D Dir(FMath::Cos(FMath::DegreesToRadians(Yaw)), FMath::Sin(FMath::DegreesToRadians(Yaw)));
    Door = FVector2D(At) + FVector2D(-Dir.Y, Dir.X) * 150.0;
    return true;
}

double ATVATransit::TotalLength(int32 Model) const
{
    double Out = 0.0;
    for (const FTVAPart& P : Models[Model].Parts)
    {
        Out += P.Length + P.Gap;
    }
    return Out;
}

bool ATVATransit::TakeOver(int32 Trip, float Time)
{
    double S, Later;
    int32 Dwell, Next, D2, N2;
    if (!Live.Contains(Trip) || !Locate(Trips[Trip], Time, S, Dwell, Next))
    {
        return false;
    }
    Release(Time);
    Driver = FTVADriveState();
    Driver.Trip = Trip;
    Driver.S = S;
    Driver.Next = Dwell >= 0 ? Dwell : Next;
    Driver.bDoors = Driver.bServed = Dwell >= 0; // vůz, který stojí v zastávce, má otevřeno
    if (Dwell < 0 && Locate(Trips[Trip], Time + 0.5f, Later, D2, N2))
    {
        Driver.Speed = FMath::Clamp(static_cast<float>((Later - S) * 2.0), 0.f, 1200.f);
    }
    return true;
}

void ATVATransit::Release(float Time)
{
    if (Driver.Trip < 0)
    {
        return;
    }
    // posunout začátek spoje tak, aby podle řádu byl právě tam, kde ho hráč nechal
    const FTVAPattern& P = Patterns[Trips[Driver.Trip].Pattern];
    const int32 N = P.Stops.Num();
    float Tau = P.Times[0];
    if (Driver.bServed && P.Times.IsValidIndex(Driver.Next))
    {
        Tau = Driver.Next > 0 ? P.Times[Driver.Next] - 3.f : P.Times[0];
    }
    else
    {
        for (int32 I = 0; I + 1 < N; ++I)
        {
            if (Driver.S >= P.Dist[I] && Driver.S <= P.Dist[I + 1])
            {
                const float Span = FMath::Max(1, P.Times[I + 1] - P.Times[I]);
                const float Stand = I + 2 < N ? FMath::Min(18.f, Span * 0.35f) : 0.f;
                const float Frac = (Driver.S - P.Dist[I]) / FMath::Max(1.0, P.Dist[I + 1] - P.Dist[I]);
                Tau = P.Times[I] + Frac * (Span - Stand);
                break;
            }
            Tau = P.Times[I + 1];
        }
    }
    Trips[Driver.Trip].Start = FMath::RoundToInt(Time - Tau);
    Driver.Trip = -1;
    ScanTimer = 0.f;
}

double ATVATransit::StopDistance() const
{
    if (Driver.Trip < 0)
    {
        return 0.0;
    }
    const FTVAPattern& P = Patterns[Trips[Driver.Trip].Pattern];
    return P.Dist.IsValidIndex(Driver.Next) ? P.Dist[Driver.Next] - Driver.S : 0.0;
}

float ATVATransit::Delay(float Time) const
{
    if (Driver.Trip < 0)
    {
        return 0.f;
    }
    const FTVAPattern& P = Patterns[Trips[Driver.Trip].Pattern];
    return P.Times.IsValidIndex(Driver.Next) ? Time - (Trips[Driver.Trip].Start + P.Times[Driver.Next]) : 0.f;
}

bool ATVATransit::Finished() const
{
    return Driver.Trip >= 0 && Driver.Next >= Patterns[Trips[Driver.Trip].Pattern].Stops.Num();
}

void ATVATransit::Drive(float Throttle, float Steer, bool bBrake, float Time, float DT)
{
    if (Driver.Trip < 0 || !Live.Contains(Driver.Trip))
    {
        return;
    }
    const FTVAPattern& P = Patterns[Trips[Driver.Trip].Pattern];
    const FString& Type = Lines[P.Line].Type;
    const bool bTram = Type == TEXT("tram");
    const float Max = bTram ? 1667.f : 1389.f; // 60 a 50 km/h
    if (Driver.bDoors)
    {
        if (Throttle > 0.1f)
        {
            Driver.Notice = TEXT("Nejdřív zavři dveře (E).");
        }
        Throttle = 0.f;
        bBrake = true;
    }
    float& V = Driver.Speed;
    if (bBrake)
    {
        V = FMath::FInterpConstantTo(V, 0.f, DT, 350.f);
    }
    else if (Throttle > 0.f)
    {
        V += 130.f * Throttle * (1.f - FMath::Square(V / (Max * 1.15f))) * DT;
    }
    else if (Throttle < 0.f)
    {
        V = FMath::FInterpConstantTo(V, 0.f, DT, -220.f * Throttle);
    }
    else
    {
        V = FMath::FInterpConstantTo(V, 0.f, DT, 20.f);
    }
    V = FMath::Clamp(V, 0.f, Max);

    // šalina drží kolej, trolejbus má na troleji pár metrů vůli, autobus o něco víc
    const float Limit = bTram ? 0.f : Type == TEXT("trolejbus") ? 250.f : 400.f;
    Driver.Lateral = FMath::Clamp(Driver.Lateral + Steer * 260.f * FMath::Clamp(V / 500.f, 0.f, 1.f) * DT, -Limit, Limit);
    Driver.Rear = FMath::FInterpTo(Driver.Rear, Driver.Lateral, DT, V / 500.f);

    // vůz před námi na stejné trase
    const double Front = Driver.S + Models[Live[Driver.Trip].Model].Parts[0].Length * 0.5;
    Driver.bBlocked = false;
    for (const auto& Pair : Live)
    {
        if (Pair.Key == Driver.Trip || Patterns[Trips[Pair.Key].Pattern].Route != P.Route)
        {
            continue;
        }
        double S;
        int32 Dwell, Next;
        if (!Locate(Trips[Pair.Key], Time, S, Dwell, Next))
        {
            continue;
        }
        const double Back = S + Models[Pair.Value.Model].Parts[0].Length * 0.5 - TotalLength(Pair.Value.Model);
        const double Gap = Back - Front;
        if (Gap > -300.0 && Gap < 150.0 + V * V / 500.0)
        {
            Driver.bBlocked = true;
        }
    }
    if (Driver.bBlocked)
    {
        V = 0.f;
    }
    Driver.S = FMath::Min(Driver.S + V * DT, P.Dist.Last() + 600.0);

    if (!Driver.bServed && P.Dist.IsValidIndex(Driver.Next) && Driver.S > P.Dist[Driver.Next] + 2000.0)
    {
        Driver.Notice = FString::Printf(TEXT("Projel jsi zastávku %s."), *StopName(Driver.Trip, Driver.Next));
        ++Driver.Missed;
        ++Driver.Next;
    }
}

FString ATVATransit::ToggleDoors(float Time, int32& Reward)
{
    Reward = 0;
    if (Driver.Trip < 0)
    {
        return FString();
    }
    if (Driver.Speed > 10.f)
    {
        return TEXT("Dveře otevřeš až po zastavení.");
    }
    const int32 N = Patterns[Trips[Driver.Trip].Pattern].Stops.Num();
    if (Driver.bDoors)
    {
        Driver.bDoors = false;
        if (Driver.bServed)
        {
            ++Driver.Next;
            Driver.bServed = false;
        }
        return Driver.Next < N ? FString::Printf(TEXT("Dveře zavřené. Další zastávka: %s"), *StopName(Driver.Trip, Driver.Next))
                               : FString(TEXT("Konec trasy."));
    }
    Driver.bDoors = true;
    const double Off = StopDistance();
    if (!Driver.bServed && Driver.Next < N && FMath::Abs(Off) < 1200.0)
    {
        Driver.bServed = true;
        ++Driver.Served;
        Reward = 50;
        const bool bOnTime = FMath::Abs(Delay(Time)) < 60.f;
        if (bOnTime)
        {
            Reward += 30;
            ++Driver.OnTime;
        }
        return FString::Printf(TEXT("%s: cestující nastupují%s. +%d Kč"), *StopName(Driver.Trip, Driver.Next),
                               bOnTime ? TEXT(", jedeš na čas") : TEXT(""), Reward);
    }
    return Off > 0 ? FString::Printf(TEXT("Tady není zastávka, do další zbývá %.0f m."), Off / 100.0)
                   : FString(TEXT("Tady není zastávka."));
}

FString ATVATransit::DriveStatus(float Time) const
{
    if (Driver.Trip < 0)
    {
        return FString();
    }
    const int32 Late = FMath::RoundToInt(Delay(Time));
    const FString Timing = FMath::Abs(Late) < 60 ? FString(TEXT("na čas"))
                           : FString::Printf(TEXT("%s %d:%02d"), Late > 0 ? TEXT("zpoždění") : TEXT("náskok"), FMath::Abs(Late) / 60, FMath::Abs(Late) % 60);
    const double Off = StopDistance();
    const FString Stop = StopName(Driver.Trip, Driver.Next);
    const FString Where = Driver.bDoors ? FString::Printf(TEXT("stojíš: %s (dveře otevřené)"), *Stop)
                          : FMath::Abs(Off) < 1200.0 && !Driver.bServed ? FString::Printf(TEXT("zastávka %s – zastav a otevři dveře"), *Stop)
                          : FString::Printf(TEXT("%s za %.0f m"), *Stop, FMath::Max(0.0, Off) / 100.0);
    return FString::Printf(TEXT("%s · %.0f km/h · %s%s\n%s · E dveře · F předat řízení"), *TripLabel(Driver.Trip),
                           Driver.Speed * 0.036f, *Timing, Driver.bBlocked ? TEXT(" · před tebou stojí vůz") : TEXT(""), *Where);
}

float ATVATransit::SecondsToDeparture(int32 Stop, float Time) const
{
    float Best = 1e9f;
    if (!Stops.IsValidIndex(Stop))
    {
        return Best;
    }
    for (const auto& Pat : Stops[Stop].Patterns)
    {
        const FTVAPattern& P = Patterns[Pat.Key];
        if (Pat.Value == 0 || Pat.Value == P.Stops.Num() - 1)
        {
            continue;
        }
        const int32 Offset = P.Times[Pat.Value];
        const int32 K = Algo::LowerBound(P.Starts, (int32)Time - Offset);
        if (P.Starts.IsValidIndex(K))
        {
            Best = FMath::Min(Best, P.Starts[K] + Offset - Time);
        }
    }
    return Best;
}

bool ATVATransit::Push(const FVector& Pos, float Radius, FVector& Out) const
{
    for (const auto& Pair : Live)
    {
        const TArray<FTVAPart>& Parts = Models[Pair.Value.Model].Parts;
        for (int32 I = 0; I < Pair.Value.Parts.Num() && I < Parts.Num(); ++I)
        {
            const USceneComponent* C = Pair.Value.Parts[I];
            if (!C->IsVisible())
            {
                continue;
            }
            const FVector L = C->GetComponentTransform().InverseTransformPositionNoScale(Pos);
            const float Half = Parts[I].Length * 0.5f + Radius, Wide = 125.f + Radius;
            if (FMath::Abs(L.X) < Half && FMath::Abs(L.Y) < Wide && L.Z > -100.f && L.Z < 330.f)
            {
                // ven bokem, na tu stranu, která je blíž
                Out = C->GetRightVector() * ((L.Y >= 0 ? Wide : -Wide) - L.Y);
                Out.Z = 0;
                return true;
            }
        }
    }
    return false;
}

FString ATVATransit::Departures(int32 Stop, float Time, int32 Count) const
{
    if (!Stops.IsValidIndex(Stop))
    {
        return FString();
    }
    struct FDep
    {
        int32 When;
        FString Line, Dest;
    };
    TArray<FDep> Found;
    const FString& Name = Stops[Stop].Name;
    const int32 Now32 = (int32)Time;
    // všechna nástupiště stejného jména v okolí
    for (const FTVAStop& S : Stops)
    {
        if (S.Name != Name || FVector2D::Distance(S.Pos, Stops[Stop].Pos) > 6000.0)
        {
            continue;
        }
        for (const auto& Pat : S.Patterns)
        {
            const FTVAPattern& P = Patterns[Pat.Key];
            if (Pat.Value == P.Stops.Num() - 1)
            {
                continue; // konečná: odsud už nikam
            }
            const int32 Offset = P.Times[Pat.Value];
            const int32 First = Algo::LowerBound(P.Starts, Now32 - Offset);
            for (int32 K = First; K < FMath::Min(First + Count, P.Starts.Num()); ++K)
            {
                Found.Add({P.Starts[K] + Offset, Lines[P.Line].Number, P.Dest});
            }
        }
    }
    Found.Sort([](const FDep& A, const FDep& B) { return A.When < B.When; });
    FString Out;
    for (int32 I = 0; I < FMath::Min(Count, Found.Num()); ++I)
    {
        const int32 Min = FMath::Max(0, (Found[I].When - Now32) / 60);
        Out += FString::Printf(TEXT("%s%3s  %s  —  %s"), Out.IsEmpty() ? TEXT("") : TEXT("\n"), *Found[I].Line, *Found[I].Dest,
                               Min < 1 ? TEXT("právě jede")
                               : Min < 60 ? *FString::Printf(TEXT("za %d min"), Min)
                                          : *FString::Printf(TEXT("v %d:%02d"), (Found[I].When / 3600) % 24, (Found[I].When / 60) % 60));
    }
    return Out;
}

bool ATVATransit::DrivenPath(TArray<FVector2D>& Out) const
{
    Out.Reset();
    if (!IsDriven())
    {
        return false;
    }
    const FTVARoute& R = Routes[Patterns[Trips[Driver.Trip].Pattern].Route];
    FVector2D Dir;
    Out.Add(R.At(Driver.S, Dir));
    for (int32 I = 0; I < R.Pts.Num(); ++I)
    {
        if (R.Len[I] > Driver.S)
        {
            Out.Add(R.Pts[I]);
        }
    }
    return Out.Num() > 1;
}

void ATVATransit::Nearby(const FVector& At, double Radius, float Time, int32 Own, int32 Max, TArray<FTVAHeard>& Out) const
{
    Out.Reset();
    for (const auto& Pair : Live)
    {
        FTVAHeard H;
        float Yaw;
        int32 Dwell = -1, Next = -1;
        if (!State(Pair.Key, Time, H.Pos, Yaw, Dwell, Next))
        {
            continue;
        }
        H.Trip = Pair.Key;
        H.Dist = Pair.Key == Own ? 0.0 : FVector::Dist2D(H.Pos, At);
        if (H.Dist > Radius)
        {
            continue;
        }
        H.Type = Lines[Patterns[Trips[Pair.Key].Pattern].Line].Type;
        H.bDwell = Dwell >= 0;
        Out.Add(H);
    }
    Out.Sort([](const FTVAHeard& A, const FTVAHeard& B) { return A.Dist < B.Dist; });
    if (Out.Num() > Max)
    {
        Out.SetNum(Max);
    }
}

void ATVATransit::TripInfo(int32 Trip, FString& Line, FString& Dest) const
{
    if (Trips.IsValidIndex(Trip))
    {
        const FTVAPattern& P = Patterns[Trips[Trip].Pattern];
        Line = Lines[P.Line].Number;
        Dest = P.Dest;
    }
}

void ATVATransit::SnapTrams(const FTVARoads& Roads)
{
    struct FSeg { FVector2D A, B; };
    constexpr double Cell = 2000.0, Reach = 500.0, Step = 300.0;
    TMap<FIntPoint, TArray<FSeg>> Grid;
    for (const FTVARoads::FWay& W : Roads.GetWays())
    {
        if (!(W.Flags & 8))
        {
            continue;
        }
        for (int32 I = 0; I + 1 < W.Nodes.Num(); ++I)
        {
            const FSeg G{Roads.Node(W.Nodes[I]), Roads.Node(W.Nodes[I + 1])};
            for (int32 X = FMath::FloorToInt((FMath::Min(G.A.X, G.B.X) - Reach) / Cell); X <= FMath::FloorToInt((FMath::Max(G.A.X, G.B.X) + Reach) / Cell); ++X)
            {
                for (int32 Y = FMath::FloorToInt((FMath::Min(G.A.Y, G.B.Y) - Reach) / Cell); Y <= FMath::FloorToInt((FMath::Max(G.A.Y, G.B.Y) + Reach) / Cell); ++Y)
                {
                    Grid.FindOrAdd(FIntPoint(X, Y)).Add(G);
                }
            }
        }
    }
    if (!Grid.Num())
    {
        return;
    }
    for (const FTVAPattern& Pattern : Patterns)
    {
        FTVARoute& R = Routes[Pattern.Route];
        if (R.bOnRail || R.Pts.Num() < 2 || Lines[Pattern.Line].Type != TEXT("tram"))
        {
            continue;
        }
        TArray<FVector2D> Pts;
        TArray<double> Len;
        const double Total = R.Len.Last();
        for (double S = 0.0;; S += Step)
        {
            const double At = FMath::Min(S, Total);
            FVector2D Dir;
            const FVector2D P = R.At(At, Dir);
            // kde by vůz jel dosud: vpravo od osy trasy; odtud nejbližší kolej ve stejném směru
            const FVector2D Target = P + FVector2D(-Dir.Y, Dir.X) * 160.0;
            FVector2D Best = Target;
            double BestD = Reach * Reach;
            if (const TArray<FSeg>* Near = Grid.Find(FIntPoint(FMath::FloorToInt(Target.X / Cell), FMath::FloorToInt(Target.Y / Cell))))
            {
                for (const FSeg& G : *Near)
                {
                    if (FMath::Abs(FVector2D::DotProduct((G.B - G.A).GetSafeNormal(), Dir)) < 0.85)
                    {
                        continue;
                    }
                    const FVector2D C = FMath::ClosestPointOnSegment2D(Target, G.A, G.B);
                    const double D = FVector2D::DistSquared(C, Target);
                    if (D < BestD)
                    {
                        BestD = D;
                        Best = C;
                    }
                }
            }
            Pts.Add(Best);
            Len.Add(At);
            if (At >= Total)
            {
                break;
            }
        }
        // přechod mezi kolejemi (výhybka) rozložit na pár metrů
        for (int32 Pass = 0; Pass < 2; ++Pass)
        {
            FVector2D Prev = Pts[0];
            for (int32 I = 1; I + 1 < Pts.Num(); ++I)
            {
                const FVector2D Here = Pts[I];
                Pts[I] = (Prev + Here * 2.0 + Pts[I + 1]) * 0.25;
                Prev = Here;
            }
        }
        R.Pts = MoveTemp(Pts);
        R.Len = MoveTemp(Len);
        R.bOnRail = true;
    }
}
