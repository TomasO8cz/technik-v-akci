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
#include "Engine/SkeletalMesh.h"
#include "Camera/PlayerCameraManager.h"
#include "Kismet/GameplayStatics.h"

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
                TVAVehicle::ParseDetail(P, Part.Detail);
                M.Parts.Add(Part);
            }
            TVAVehicle::ParseChain(O, M.Chain, M.Joints);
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
    const TSharedPtr<FJsonValue> Walking = Parse(TVAData::Dir() / TEXT("vozy/pohyb.json"));
    if (Walking.IsValid() && Walking->Type == EJson::Object)
    {
        for (FTVAModel& M : Models)
        {
            const FArr* List = nullptr;
            if (Walking->AsObject()->TryGetArrayField(M.Id, List))
            {
                for (int32 I = 0; I < List->Num() && I < M.Parts.Num(); ++I)
                {
                    TVAVehicle::ParseInterior((*List)[I]->AsObject(), M.Parts[I].Inside);
                }
            }
        }
    }
    LoadFleet();
    // díly zblízka načíst předem (při načítací obrazovce), ne až u prvního vozu
    TSet<FString> Seen;
    for (const FTVAModel& M : Models)
    {
        TArray<FString> Paths;
        for (const FTVAPart& P : M.Parts)
        {
            Paths.Append({P.Detail.Body, P.Detail.Glass, P.Detail.Interior});
            for (const FTVAWheel& W : P.Detail.Wheels) { Paths.Add(W.Mesh); }
            for (const FTVABogie& B : P.Detail.Bogies) { Paths.Add(B.Mesh); }
            for (const FTVALeaf& L : P.Detail.Leaves) { Paths.Add(L.Mesh); }
        }
        for (const FTVAJoint& J : M.Joints) { Paths.Add(J.Mesh); }
        for (const FString& Path : Paths)
        {
            if (!Path.IsEmpty() && !Seen.Contains(Path))
            {
                Seen.Add(Path);
                if (UObject* Asset = LoadObject<UObject>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet))
                {
                    Preloaded.Add(Asset);
                }
            }
        }
    }
    UE_LOG(LogTemp, Display, TEXT("Vozy: %d typů, %d z %d dílů zblízka"), Models.Num(), Preloaded.Num(), Seen.Num());
}

void ATVATransit::LoadFleet()
{
    const TSharedPtr<FJsonValue> Root = Parse(TVAData::Dir() / TEXT("vozy/linky.json"));
    const FObj* Lists = nullptr;
    if (!Root.IsValid() || Root->Type != EJson::Object || !Root->AsObject()->TryGetObjectField(TEXT("linky"), Lists))
    {
        return;
    }
    double Coupling = 60.0;
    Root->AsObject()->TryGetNumberField(TEXT("mezera_dvojice_cm"), Coupling);
    const FDateTime Today = FDateTime::Now();
    const bool bSunday = Today.GetDayOfWeek() == EDayOfWeek::Sunday || IsHoliday(Today);
    for (const auto& Line : (*Lists)->Values)
    {
        const FObj O = Line.Value->AsObject();
        FArr Sets = ArrayOf(O, bSunday ? TEXT("svatek") : TEXT("soupravy"));
        if (!Sets.Num())
        {
            Sets = ArrayOf(O, TEXT("soupravy"));
        }
        TArray<TPair<int32, int32>> Choice;
        for (const auto& V : Sets)
        {
            const FObj Set = V->AsObject();
            int32 Weight = 1;
            Set->TryGetNumberField(TEXT("vaha"), Weight);
            TArray<int32> Cars;
            FString Id;
            for (const auto& Name : ArrayOf(Set, TEXT("vozy")))
            {
                const FString Wanted = Name->AsString();
                const int32 At = Models.IndexOfByPredicate([&](const FTVAModel& M) { return M.Id == Wanted; });
                if (At == INDEX_NONE)
                {
                    Cars.Reset();
                    break;
                }
                Cars.Add(At);
                Id += (Id.IsEmpty() ? TEXT("") : TEXT("+")) + Wanted;
            }
            if (!Cars.Num() || Weight <= 0)
            {
                continue;
            }
            int32 Model = Cars.Num() == 1 ? Cars[0] : Models.IndexOfByPredicate([&](const FTVAModel& M) { return M.Id == Id; });
            if (Model == INDEX_NONE)
            {
                // spřažená souprava: články druhého vozu za první
                FTVAModel Pair = Models[Cars[0]];
                Pair.Id = Id;
                Pair.Count = 0; // jen pro linky, ne do náhodného výběru
                for (int32 K = 1; K < Cars.Num(); ++K)
                {
                    Pair.Parts.Last().Gap = static_cast<float>(Coupling);
                    const int32 Base = Pair.Parts.Num();
                    Pair.Parts.Append(Models[Cars[K]].Parts);
                    for (FTVAChain Link : Models[Cars[K]].Chain)
                    {
                        Link.Part += Base;
                        if (Link.Neighbour >= 0) { Link.Neighbour += Base; }
                        if (Link.Other >= 0) { Link.Other += Base; }
                        Pair.Chain.Add(Link);
                    }
                    for (FTVAJoint Joint : Models[Cars[K]].Joints)
                    {
                        Joint.Front += Base;
                        Joint.Rear += Base;
                        Pair.Joints.Add(Joint);
                    }
                }
                Model = Models.Add(MoveTemp(Pair));
            }
            Choice.Emplace(Model, Weight);
        }
        if (Choice.Num())
        {
            Fleet.Add(Line.Key, MoveTemp(Choice));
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
    BuildTrackRoutes();
    UE_LOG(LogTVA, Display, TEXT("Doprava: %d zastávek, %d linek, %d spojů dnes, %d modelů"),
           Stops.Num(), Lines.Num(), Trips.Num(), Models.Num());
    return Trips.Num() > 0;
}

/** Šaliny jedou po konkrétních kolejích: trasy a vzdálenosti zastávek nahradí ty z jízdního řádu. */
void ATVATransit::BuildTrackRoutes()
{
    if (!Tracks.Load(TVAData::Dir() / TEXT("doprava/koleje.json")))
    {
        return;
    }
    Tracks.LoadHeights(TVAData::Dir() / TEXT("map/koleje_vysky.json"));
    TMap<int32, TPair<int32, double>> Built; // trasa v kolejích -> (index trasy, délka před první zastávkou)
    for (int32 P = 0; P < Patterns.Num(); ++P)
    {
        const int32* T = Tracks.PatternLine.Find(P);
        if (!T || !Tracks.Lines.IsValidIndex(*T) || !Tracks.Lines[*T].Ways.Num() || Tracks.Lines[*T].Stops.Num() != Patterns[P].Stops.Num() ||
            !Patterns[P].Stops.Num() || Lines[Patterns[P].Line].Type != TEXT("tram"))
        {
            continue;
        }
        const FTVALineTrack& L = Tracks.Lines[*T];
        if (!Built.Contains(*T))
        {
            // před první zastávkou kus koleje, ať zadní články nestojí na sobě
            TArray<FTVAWay> All;
            double Lead = 0.0;
            FTVAWay At = L.Ways[0];
            while (Lead < 6000.0 && All.Num() < 20 && Tracks.Before(At, At))
            {
                All.Insert(At, 0);
                Lead += Tracks.Length(At);
            }
            const int32 Head = All.Num();
            All.Append(L.Ways);
            FTVARoute R;
            R.bOnRail = true;
            FTVARouteWays W;
            double Offset = 0.0;
            for (int32 I = 0; I < All.Num(); ++I)
            {
                W.Ways.Add(All[I]);
                W.Starts.Add(R.Len.Num() ? R.Len.Last() : 0.0);
                if (I == Head)
                {
                    Offset = W.Starts.Last();
                }
                Tracks.Append(R, All[I]);
            }
            const int32 Index = Routes.Add(MoveTemp(R));
            RouteWays.Add(Index, MoveTemp(W));
            Built.Add(*T, TPair<int32, double>(Index, Offset + L.Start));
        }
        const TPair<int32, double>& B = Built[*T];
        Patterns[P].Route = B.Key;
        for (int32 I = 0; I < Patterns[P].Dist.Num(); ++I)
        {
            Patterns[P].Dist[I] = B.Value + L.Stops[I];
        }
    }
}

const FTVARoute& ATVATransit::RouteOf(int32 Trip) const
{
    return Trip == Driver.Trip && Driver.bTracks ? Driver.Path : Routes[Patterns[Trips[Trip].Pattern].Route];
}

double ATVATransit::Bogie() const
{
    const FTVAVehicleActor* V = Live.Find(Driver.Trip);
    return Driver.S + (V ? Models[V->Model].Parts[0].Base * 0.5 : 400.0);
}

/** Nastaví výhybku před vozem a podle ní sestaví cestu dál. */
void ATVATransit::SetBranch(int32 Branch)
{
    if (!Driver.bTracks || !Driver.Ways.Ways.IsValidIndex(Driver.Switch))
    {
        return;
    }
    const FTVASwitch* Sw = Tracks.Switch(Driver.Ways.Ways[Driver.Switch]);
    if (!Sw)
    {
        return;
    }
    Driver.Branch = FMath::Clamp(Branch, 0, Sw->Branches.Num() - 1);
    const FTVARouteWays& Line = RouteWays[Patterns[Trips[Driver.Trip].Pattern].Route];
    TArray<FTVAWay> Ways(Driver.Ways.Ways.GetData(), Driver.Switch + 1);
    const FTVAWay Chosen = Sw->Branches[Driver.Branch].Way;
    Ways.Add(Chosen);
    if (!Driver.bOffRoute && Line.Ways.IsValidIndex(Driver.Switch + 1) && Line.Ways[Driver.Switch + 1] == Chosen)
    {
        for (int32 I = Driver.Switch + 2; I < Line.Ways.Num(); ++I)
        {
            Ways.Add(Line.Ways[I]);
        }
    }
    else
    {
        double Ahead = Tracks.Length(Chosen);
        FTVAWay At = Chosen;
        while (Ahead < 60000.0 && Ways.Num() < 4000 && Tracks.Follow(At, At))
        {
            Ways.Add(At);
            Ahead += Tracks.Length(At);
        }
    }
    FTVARoute R;
    R.bOnRail = true;
    FTVARouteWays W;
    for (const FTVAWay& Way : Ways)
    {
        W.Ways.Add(Way);
        W.Starts.Add(R.Len.Num() ? R.Len.Last() : 0.0);
        Tracks.Append(R, Way);
    }
    Driver.Path = MoveTemp(R);
    Driver.Ways = MoveTemp(W);
}

/** Po přejetí výhybky najde další; ta se postaví do obvyklé polohy, dokud ji řidič nepřehodí. */
void ATVATransit::UpdateSwitch()
{
    if (!Driver.bTracks)
    {
        return;
    }
    const double B = Bogie();
    if (Driver.Ways.Ways.IsValidIndex(Driver.Switch))
    {
        if (B < NodeAt(Driver.Switch))
        {
            return;
        }
        const FTVARouteWays& Line = RouteWays[Patterns[Trips[Driver.Trip].Pattern].Route];
        if (!Driver.bOffRoute && Line.Ways.IsValidIndex(Driver.Switch + 1) && Driver.Ways.Ways.IsValidIndex(Driver.Switch + 1) &&
            Line.Ways[Driver.Switch + 1] != Driver.Ways.Ways[Driver.Switch + 1])
        {
            Driver.bOffRoute = true;
            Driver.Back = NodeAt(Driver.Switch) - (B - Driver.S) - 800.0;
            Driver.Notice = TEXT("Špatná výhybka, jsi mimo trasu linky. Zastav a stiskni R.");
        }
    }
    Driver.Switch = -1;
    for (int32 I = 0; I < Driver.Ways.Ways.Num(); ++I)
    {
        if (NodeAt(I) > B && Tracks.Switch(Driver.Ways.Ways[I]))
        {
            Driver.Switch = I;
            SetBranch(Tracks.Switch(Driver.Ways.Ways[I])->Default);
            break;
        }
    }
}

bool ATVATransit::ReturnToLine()
{
    if (!Driver.bTracks || !Driver.bOffRoute || Driver.Speed > 10.f)
    {
        return false;
    }
    const int32 Route = Patterns[Trips[Driver.Trip].Pattern].Route;
    Driver.Path = Routes[Route];
    Driver.Ways = RouteWays[Route];
    Driver.S = Driver.Back;
    Driver.Speed = 0.f;
    Driver.bOffRoute = false;
    Driver.Switch = -1;
    UpdateSwitch();
    Driver.Notice = TEXT("Dispečink tě vrátil před výhybku. Přehoď ji klávesou A nebo D.");
    return true;
}

bool ATVATransit::SwitchAhead(double& Dist, int32& Side, int32& Wanted) const
{
    if (!Driver.bTracks || Driver.bOffRoute || !Driver.Ways.Ways.IsValidIndex(Driver.Switch))
    {
        return false;
    }
    const FTVASwitch* Sw = Tracks.Switch(Driver.Ways.Ways[Driver.Switch]);
    const FTVARouteWays& Line = RouteWays[Patterns[Trips[Driver.Trip].Pattern].Route];
    if (!Sw || !Line.Ways.IsValidIndex(Driver.Switch + 1))
    {
        return false;
    }
    Dist = NodeAt(Driver.Switch) - Bogie();
    Side = Sw->Branches[Driver.Branch].Side;
    Wanted = Side;
    for (const FTVABranch& B : Sw->Branches)
    {
        if (B.Way == Line.Ways[Driver.Switch + 1])
        {
            Wanted = B.Side;
        }
    }
    return true;
}

bool ATVATransit::JumpToSwitch(double Before)
{
    if (!Driver.bTracks)
    {
        return false;
    }
    const FTVARouteWays& Line = RouteWays[Patterns[Trips[Driver.Trip].Pattern].Route];
    // nejdřív výhybka, kde linka nejede výchozím směrem; když na trase žádná není, kterákoli
    for (int32 I = 0; I < 2 * Line.Ways.Num(); ++I)
    {
        const int32 W = I % Line.Ways.Num();
        const FTVASwitch* Sw = W + 1 < Line.Ways.Num() ? Tracks.Switch(Line.Ways[W]) : nullptr;
        const double Node = Sw ? Line.Starts[W] + Tracks.Length(Line.Ways[W]) : 0.0;
        if (Sw && Node > Bogie() + Before && (I >= Line.Ways.Num() || Line.Ways[W + 1] != Sw->Branches[Sw->Default].Way))
        {
            Driver.S = Node - Before;
            Driver.Speed = 0.f;
            Driver.bDoors = Driver.bServed = false;
            const TArray<double>& Dist = Patterns[Trips[Driver.Trip].Pattern].Dist;
            while (Dist.IsValidIndex(Driver.Next) && Dist[Driver.Next] < Driver.S)
            {
                ++Driver.Next;
            }
            Driver.Switch = -1;
            UpdateSwitch();
            return true;
        }
    }
    return false;
}

FString ATVATransit::Smoothness(const FString& Number)
{
    int32 Model = Models.IndexOfByPredicate([](const FTVAModel& M) { return M.Type == TEXT("tram") && M.Parts.Num() > 2; });
    TSet<int32> Done;
    FString Out;
    for (const FTVAPattern& P : Patterns)
    {
        if (Model < 0 || Lines[P.Line].Number != Number || Done.Contains(P.Route) || Done.Num() >= 4)
        {
            continue;
        }
        Done.Add(P.Route);
        const FTVARoute& R = Routes[P.Route];
        FTVAVehicleActor V = Build(Model, Number);
        TArray<FVector> Last;
        TArray<double> Gap;
        double Move = 0, Stretch = 0, Lift = 0;
        int32 BadMove = 0, BadLift = 0, Steps = 0;
        const double End = R.Len.Num() ? R.Len.Last() : 0.0;
        for (double S = 3000.0; S < End; S += 15.0, ++Steps)
        {
            Arrange(V, R, S);
            TArray<FVector> Now2;
            for (const USceneComponent* C : V.Parts) { Now2.Add(C->GetComponentLocation()); }
            for (int32 I = 0; I < Now2.Num() && I < Last.Num(); ++I)
            {
                const double D = FMath::Abs(FVector::Dist2D(Now2[I], Last[I]) - 15.0);
                const double Z = FMath::Abs(Now2[I].Z - Last[I].Z);
                Move = FMath::Max(Move, D);
                Lift = FMath::Max(Lift, Z);
                BadMove += D > 5.0;
                BadLift += Z > 3.0;
            }
            for (int32 I = 0; I + 1 < Now2.Num(); ++I)
            {
                const double G = FVector::Dist2D(Now2[I], Now2[I + 1]);
                if (Gap.IsValidIndex(I))
                {
                    Stretch = FMath::Max(Stretch, FMath::Abs(G - Gap[I]));
                    Gap[I] = G;
                }
                else
                {
                    Gap.Add(G);
                }
            }
            Last = MoveTemp(Now2);
        }
        Out += FString::Printf(TEXT("linka %s -> %s: %.1f km, kroku %d, nejvetsi odchylka posunu %.1f cm (nad 5 cm: %d), natazeni mezi clanky %.1f cm, skok vysky %.1f cm (nad 3 cm: %d)\r\n"),
                               *Number, *P.Dest, End / 100000.0, Steps, Move, BadMove, Stretch, Lift, BadLift);
        Destroy(V);
    }
    return Out;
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
    // soupravy, které na lince opravdu jezdí; bez záznamu cokoli daného druhu podle počtu vozů v parku
    TArray<TPair<int32, int32>> Choice;
    if (const TArray<TPair<int32, int32>>* Known = Fleet.Find(Lines[P.Line].Number))
    {
        Choice = *Known;
    }
    else
    {
        for (int32 I = 0; I < Models.Num(); ++I)
        {
            if (Models[I].Count > 0 &&
                (Models[I].Type == Type || (Type != TEXT("tram") && Type != TEXT("trolejbus") && Models[I].Type == TEXT("bus"))))
            {
                Choice.Emplace(I, Models[I].Count);
            }
        }
    }
    int32 Total = 0;
    for (const TPair<int32, int32>& Entry : Choice) { Total += Entry.Value; }
    // vážený výběr, pro tentýž spoj vždy stejný
    int32 Pick = Total > 0 ? static_cast<int32>((static_cast<uint32>(Trip) * 2654435761u >> 8) % static_cast<uint32>(Total)) : 0;
    int32 Model = 0;
    for (const TPair<int32, int32>& Entry : Choice)
    {
        Model = Entry.Key;
        Pick -= Entry.Value;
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
            TArray<USceneComponent*> Mass;
            Holder->GetChildrenComponents(false, Mass);
            V.Far.SetNum(I + 1);
            V.Far[I] = Mass;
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
    V.Far.Reset();
    V.Near.Reset();
}

void ATVATransit::SetNear(FTVAVehicleActor& V, bool bNear)
{
    if (bNear == V.Near.IsValid())
    {
        return;
    }
    if (bNear)
    {
        const FTVAModel& M = Models[V.Model];
        TArray<const FTVADetail*> Details;
        for (const FTVAPart& P : M.Parts)
        {
            if (!P.Detail.IsValid())
            {
                return;
            }
            Details.Add(&P.Detail);
        }
        V.Near = MakeShared<FTVANear>();
        TVAVehicle::Build(this, V.Parts, Details, M.Joints, *V.Near);
        for (int32 I = 0; I < V.Near->Roots.Num(); ++I)
        {
            V.Near->Roots[I]->SetVisibility(V.Parts[I]->IsVisible(), true);
        }
    }
    else
    {
        TVAVehicle::Destroy(*V.Near);
        V.Near.Reset();
    }
    for (int32 I = 0; I < V.Far.Num(); ++I)
    {
        for (USceneComponent* C : V.Far[I])
        {
            C->SetVisibility(!bNear && V.Parts[I]->IsVisible());
        }
    }
}

bool ATVATransit::Enter(int32 Trip, const FVector& From, FTVAWalker& W)
{
    FTVAVehicleActor* V = Live.Find(Trip);
    if (!V)
    {
        return false;
    }
    const TArray<FTVAPart>& Parts = Models[V->Model].Parts;
    double Best = TNumericLimits<double>::Max();
    for (int32 I = 0; I < Parts.Num() && I < V->Parts.Num(); ++I)
    {
        if (!Parts[I].Inside.IsValid())
        {
            return false;
        }
        for (const FTVAInterior::FDoor& D : Parts[I].Inside.Doors)
        {
            const double Dist = FVector::Dist2D(From, V->Parts[I]->GetComponentTransform().TransformPosition(D.Outside));
            if (D.bRight && Dist < Best)
            {
                Best = Dist;
                W.Part = I;
                W.At = D.Inside;
                W.Seat = -1;
            }
        }
    }
    if (Best == TNumericLimits<double>::Max())
    {
        return false;
    }
    SetNear(*V, true);
    return true;
}

void ATVATransit::Walk(int32 Trip, FTVAWalker& W, const FVector2D& Delta) const
{
    const FTVAVehicleActor* V = Live.Find(Trip);
    if (!V || W.Seat >= 0)
    {
        return;
    }
    TArray<const FTVAInterior*> Parts;
    TArray<FTransform> Frames;
    for (int32 I = 0; I < V->Parts.Num(); ++I)
    {
        Parts.Add(&Models[V->Model].Parts[I].Inside);
        Frames.Add(V->Parts[I]->GetComponentTransform());
    }
    TVAVehicle::Walk(Parts, Frames, V->bOpen, Delta, W);
}

bool ATVATransit::Eye(int32 Trip, const FTVAWalker& W, FVector& At, float& Yaw) const
{
    const FTVAVehicleActor* V = Live.Find(Trip);
    if (!V || !V->Parts.IsValidIndex(W.Part))
    {
        return false;
    }
    const TArray<FTVAInterior::FSeat>& Seats = Models[V->Model].Parts[W.Part].Inside.Seats;
    const FVector Local = Seats.IsValidIndex(W.Seat) ? Seats[W.Seat].Pos + FVector(0, 0, 68) : W.At + FVector(0, 0, 162);
    At = V->Parts[W.Part]->GetComponentTransform().TransformPosition(Local);
    Yaw = V->Parts[W.Part]->GetComponentRotation().Yaw;
    return true;
}

bool ATVATransit::ToggleSeat(int32 Trip, FTVAWalker& W) const
{
    const FTVAVehicleActor* V = Live.Find(Trip);
    if (!V || !V->Parts.IsValidIndex(W.Part))
    {
        return false;
    }
    const TArray<FTVAInterior::FSeat>& Seats = Models[V->Model].Parts[W.Part].Inside.Seats;
    if (Seats.IsValidIndex(W.Seat))
    {
        W.At = Seats[W.Seat].Access;
        W.Seat = -1;
        return true;
    }
    int32 Best = -1;
    double BestDist = 110.0;
    for (int32 I = 0; I < Seats.Num(); ++I)
    {
        const double D = FMath::Min(FVector::Dist2D(W.At, Seats[I].Access), FVector::Dist2D(W.At, Seats[I].Pos));
        if (D < BestDist)
        {
            BestDist = D;
            Best = I;
        }
    }
    if (Best < 0)
    {
        return false;
    }
    W.Seat = Best;
    return true;
}

bool ATVATransit::AtDoor(int32 Trip, const FTVAWalker& W, FVector& Outside) const
{
    const FTVAVehicleActor* V = Live.Find(Trip);
    if (!V || W.Seat >= 0 || !V->Parts.IsValidIndex(W.Part))
    {
        return false;
    }
    for (const FTVAInterior::FDoor& D : Models[V->Model].Parts[W.Part].Inside.Doors)
    {
        if (D.bRight && FVector::Dist2D(W.At, D.Inside) < 110.0)
        {
            Outside = V->Parts[W.Part]->GetComponentTransform().TransformPosition(D.Outside);
            return true;
        }
    }
    return false;
}

bool ATVATransit::AtCab(int32 Trip, const FTVAWalker& W) const
{
    const FTVAVehicleActor* V = Live.Find(Trip);
    if (!V)
    {
        return true;
    }
    const TArray<FTVAPart>& Parts = Models[V->Model].Parts;
    const int32 Front = Parts.IndexOfByPredicate([](const FTVAPart& P) { return P.Inside.bFrontCab; });
    if (Front == INDEX_NONE)
    {
        return true; // vůz bez vnitřku se řídí odkudkoli
    }
    return W.Part == Front && W.Seat < 0 && Parts[Front].Inside.Zone.ExpandBy(10.0).IsInside(FVector2D(W.At));
}

bool ATVATransit::ToCab(int32 Trip, FTVAWalker& W) const
{
    const FTVAVehicleActor* V = Live.Find(Trip);
    if (!V)
    {
        return false;
    }
    const TArray<FTVAPart>& Parts = Models[V->Model].Parts;
    const int32 Front = Parts.IndexOfByPredicate([](const FTVAPart& P) { return P.Inside.bFrontCab; });
    if (Front == INDEX_NONE)
    {
        return false;
    }
    W.Part = Front;
    W.At = Parts[Front].Inside.Stand;
    W.Seat = -1;
    return true;
}

FString ATVATransit::WalkTest(int32 Trip, FTVAWalker& W) const
{
    const FTVAVehicleActor* V = Live.Find(Trip);
    if (!V)
    {
        return TEXT("CHYBA  vuz zmizel\r\n");
    }
    const TArray<FTVAPart>& Parts = Models[V->Model].Parts;
    auto To = [&](int32 Part, const FVector& Goal)
    {
        int32 Stuck = 0;
        for (int32 Step = 0; Step < 4000 && Stuck < 60; ++Step)
        {
            if (W.Part == Part && FVector::Dist2D(W.At, Goal) < 30.0)
            {
                return true;
            }
            // nejdřív do uličky, po ní podél vozu a u cíle stranou
            const double AlongX = W.Part == Part ? Goal.X - W.At.X : (Part < W.Part ? 1.0 : -1.0) * 100.0;
            FVector Local(AlongX, -W.At.Y, 0);
            if (W.Part == Part && FMath::Abs(AlongX) < 12.0) { Local = FVector(AlongX, Goal.Y - W.At.Y, 0); }
            else if (FMath::Abs(W.At.Y) > 12.0) { Local = FVector(AlongX * 0.3, -W.At.Y, 0); }
            if (Stuck > 8) { Local.Y += (Stuck / 8 % 2 ? 1.0 : -1.0) * 120.0; }
            const FVector Before = V->Parts[W.Part]->GetComponentTransform().TransformPosition(W.At);
            const FVector Dir = V->Parts[W.Part]->GetComponentTransform().TransformVectorNoScale(Local).GetSafeNormal2D();
            Walk(Trip, W, FVector2D(Dir) * 5.0);
            const FVector After = V->Parts[W.Part]->GetComponentTransform().TransformPosition(W.At);
            Stuck = FVector::Dist2D(Before, After) < 1.0 ? Stuck + 1 : 0;
        }
        return false;
    };
    auto Line = [&](const TCHAR* What, bool bOk)
    {
        return FString::Printf(TEXT("%s  %s  (clanek %d, x %.0f, y %.0f, z %.0f)\r\n"), bOk ? TEXT("OK   ") : TEXT("CHYBA"), What, W.Part, W.At.X, W.At.Y, W.At.Z);
    };
    FString Out = FString::Printf(TEXT("vuz %s, clanku %d\r\n"), *Models[V->Model].Id, Parts.Num());
    const FTVAWalker Start = W;
    const int32 Front = Parts.IndexOfByPredicate([](const FTVAPart& P) { return P.Inside.bFrontCab; });
    if (Front != INDEX_NONE)
    {
        const bool bReached = To(Front, Parts[Front].Inside.Stand);
        Out += Line(TEXT("od dveri do kabiny vepredu"), bReached && AtCab(Trip, W));
    }
    const int32 Last = Parts.Num() - 1;
    Out += Line(TEXT("pres klouby do zadniho clanku"), To(Last, FVector(-150.0, 0, 0)));
    int32 Seats = 0, Sat = 0;
    for (int32 I = Last; I >= 0; --I)
    {
        for (const FTVAInterior::FSeat& Seat : Parts[I].Inside.Seats)
        {
            ++Seats;
            if (To(I, Seat.Access) && ToggleSeat(Trip, W) && W.Seat >= 0)
            {
                ++Sat;
                ToggleSeat(Trip, W);
            }
        }
    }
    Out += FString::Printf(TEXT("%s  sedadla: dosel a sedl si na %d z %d\r\n"), Sat * 10 >= Seats * 9 ? TEXT("OK   ") : TEXT("CHYBA"), Sat, Seats);
    W = Start;
    FVector Outside;
    Out += Line(TEXT("u dveri lze vystoupit"), AtDoor(Trip, W, Outside));
    return Out;
}

void ATVATransit::Animate(float DT, const FVector& Focus)
{
    const APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
    const FVector Eye = Camera ? Camera->GetCameraLocation() : Focus;
    bool bBuilt = false; // nejvýš jeden vůz za snímek, ať se hra nezasekne
    for (TPair<int32, FTVAVehicleActor>& Pair : Live)
    {
        FTVAVehicleActor& V = Pair.Value;
        if (!V.Parts.Num())
        {
            continue;
        }
        const double Dist = FMath::Min(FVector::Dist(Eye, V.Parts[0]->GetComponentLocation()),
                                       FVector::Dist(Eye, V.Parts.Last()->GetComponentLocation()));
        if (!V.Near && Dist < 6000.0 && !bBuilt)
        {
            SetNear(V, true);
            bBuilt = V.Near.IsValid();
        }
        else if (V.Near && Dist > 8000.0 && Pair.Key != Driver.Trip)
        {
            SetNear(V, false);
        }
        if (V.Near)
        {
            TVAVehicle::Doors(*V.Near, V.bOpen, DT);
        }
    }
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
        SetNear(Shown, true);
        if (Shown.Near)
        {
            TVAVehicle::Doors(*Shown.Near, true, 10.f);
        }
        Arrange(Shown, Route, S + 1.0);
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
    const double L0 = M.Parts[0].Length;
    const double Head = S + L0 * 0.5; // zastávka je zhruba u prvního článku
    const double Total = R.Len.Num() ? R.Len.Last() : 0.0;
    const double Offset = M.Type == TEXT("tram") ? (R.bOnRail ? 0.0 : 160.0) : 175.0;
    auto Axis = [&](double At)
    {
        FVector2D D;
        const FVector2D P = R.At(FMath::Clamp(At, 0.0, Total), D);
        return At < 0 ? P + D * At : At > Total ? P + D * (At - Total) : P;
    };
    // trasa je osa ulice nebo trati: vůz patří doprava po směru jízdy
    auto Path = [&](double At)
    {
        const FVector2D Dir = (Axis(At + 200.0) - Axis(At - 200.0)).GetSafeNormal();
        const float Side = static_cast<float>(Offset) + FMath::Lerp(Rear, Lateral, FMath::Clamp(static_cast<float>((At - (Head - L0)) / L0), 0.f, 1.f));
        return Axis(At) + FVector2D(-Dir.Y, Dir.X) * Side;
    };
    TArray<double> Mids;
    double Front = Head;
    for (const FTVAPart& Part : M.Parts)
    {
        Mids.Add(Front - Part.Length * 0.5);
        Front -= Part.Length + Part.Gap;
    }
    TArray<FTVAPose> Poses;
    if (M.Chain.Num() >= M.Parts.Num())
    {
        TVAVehicle::Solve(M.Chain, M.Joints, Mids, Path, Poses);
    }
    else
    {
        Poses.SetNum(Mids.Num());
        for (int32 I = 0; I < Mids.Num(); ++I)
        {
            const FVector2D A = Path(Mids[I] + M.Parts[I].Base * 0.5), B = Path(Mids[I] - M.Parts[I].Base * 0.5);
            Poses[I].Pos = (A + B) * 0.5;
            Poses[I].Yaw = FMath::Atan2(A.Y - B.Y, A.X - B.X);
        }
    }
    for (int32 I = 0; I < M.Parts.Num() && I < V.Parts.Num(); ++I)
    {
        const FTVAPart& Part = M.Parts[I];
        const double Mid = Mids[I];
        float ZA = 0, ZB = 0;
        const bool bRail = R.Height(Mid + Part.Base * 0.5, ZA) && R.Height(Mid - Part.Base * 0.5, ZB);
        if (City && !bRail)
        {
            City->HeightAt(Path(Mid + Part.Base * 0.5), ZA);
            City->HeightAt(Path(Mid - Part.Base * 0.5), ZB);
        }
        const float Pitch = FMath::RadiansToDegrees(FMath::Atan2(ZA - ZB, FMath::Max(100.f, Part.Base)));
        V.Parts[I]->SetWorldLocationAndRotation(FVector(Poses[I].Pos.X, Poses[I].Pos.Y, (ZA + ZB) * 0.5f + 8.f),
                                                FRotator(Pitch, FMath::RadiansToDegrees(Poses[I].Yaw), 0));
        const bool bShow = !R.IsHidden(Mid);
        if (V.Parts[I]->IsVisible() != bShow)
        {
            V.Parts[I]->SetVisibility(bShow, true);
            if (V.Near && V.Far.IsValidIndex(I))
            {
                for (USceneComponent* C : V.Far[I])
                {
                    C->SetVisibility(false);
                }
            }
        }
    }
    const double Moved = FMath::Abs(S - V.LastS) < 3000.0 ? S - V.LastS : 0.0;
    V.LastS = S;
    if (V.Near)
    {
        TVAVehicle::Roll(*V.Near, Poses, Mids, Moved, [&](double At)
        {
            const FVector2D D = Path(At + 60.0) - Path(At - 60.0);
            return FMath::Atan2(D.Y, D.X);
        });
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
            V.bOpen = Driver.bDoors;
            Arrange(V, RouteOf(I), Driver.S, Driver.Lateral, Driver.Rear);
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
        Live[I].bOpen = Dwell >= 0;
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
    Animate(DT, Focus);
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
    FVector2D P = RouteOf(Trip).At(S, Dir);
    P += FVector2D(-Dir.Y, Dir.X) * ((Lines[Patterns[Trips[Trip].Pattern].Line].Type == TEXT("tram") ? (RouteOf(Trip).bOnRail ? 0.0 : 160.0) : 175.0) +
                                     (Trip == Driver.Trip ? Driver.Lateral : 0.f));
    float Z = 0;
    if (!RouteOf(Trip).Height(S, Z) && City)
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
    const int32 Route = Patterns[Trips[Trip].Pattern].Route;
    if (const FTVARouteWays* W = RouteWays.Find(Route))
    {
        Driver.bTracks = true;
        Driver.Path = Routes[Route];
        Driver.Ways = *W;
        UpdateSwitch();
    }
    return true;
}

void ATVATransit::Release(float Time)
{
    if (Driver.Trip < 0)
    {
        return;
    }
    if (Driver.bOffRoute)
    {
        Driver.S = Driver.Back; // spoj pokračuje od výhybky po své trase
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
                // opak rozjezdu a brzdění z Locate, ať vůz po předání stojí tam, kde ho hráč nechal
                const float E = FMath::Clamp(static_cast<float>((Driver.S - P.Dist[I]) / FMath::Max(1.0, P.Dist[I + 1] - P.Dist[I])), 0.f, 1.f);
                const float A = E < 1.f / 6.f   ? FMath::Sqrt(E * 0.375f)
                                : E <= 5.f / 6.f ? E * 0.75f + 0.125f
                                                 : 1.f - FMath::Sqrt((1.f - E) * 0.375f);
                Tau = P.Times[I] + A * FMath::Max(1.f, Span - Stand);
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

    // šalina nezatáčí: A a D přehazují výhybku před vozem
    const int32 Side = Steer < -0.5f ? -1 : Steer > 0.5f ? 1 : 0;
    if (Driver.bTracks && Side != Driver.LastSide && Side != 0)
    {
        SetBranch(Driver.Branch + Side);
    }
    Driver.LastSide = Side;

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
    const double End = Driver.bTracks && Driver.Path.Len.Num() ? (Driver.bOffRoute ? Driver.Path.Len.Last() : FMath::Min(P.Dist.Last() + 600.0, Driver.Path.Len.Last()))
                                                                : P.Dist.Last() + 600.0;
    Driver.S = FMath::Min(Driver.S + V * DT, End);
    UpdateSwitch();

    if (!Driver.bOffRoute && !Driver.bServed && P.Dist.IsValidIndex(Driver.Next) && Driver.S > P.Dist[Driver.Next] + 2000.0)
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
    if (Driver.bOffRoute)
    {
        return TEXT("Tady tvoje linka nezastavuje. Zavři dveře a stiskni R.");
    }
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
    FString Extra;
    double Dist = 0.0;
    int32 Set = 0, Wanted = 0;
    const auto Name = [](int32 S) { return S < 0 ? TEXT("vlevo") : S > 0 ? TEXT("vpravo") : TEXT("rovně"); };
    if (Driver.bOffRoute)
    {
        Extra = TEXT("\nMimo trasu linky · zastav a stiskni R");
    }
    else if (SwitchAhead(Dist, Set, Wanted) && Dist < 15000.0)
    {
        Extra = Set == Wanted ? FString::Printf(TEXT("\nVýhybka za %.0f m: %s, správně"), Dist / 100.0, Name(Set))
                              : FString::Printf(TEXT("\nVýhybka za %.0f m: stojí %s, linka jede %s · stiskni %s"), Dist / 100.0, Name(Set), Name(Wanted),
                                                Wanted < Set ? TEXT("A") : TEXT("D"));
    }
    return FString::Printf(TEXT("%s · %.0f km/h · %s%s\n%s · E dveře · F předat řízení%s"), *TripLabel(Driver.Trip),
                           Driver.Speed * 0.036f, *Timing, Driver.bBlocked ? TEXT(" · před tebou stojí vůz") : TEXT(""), *Where, *Extra);
}

float ATVATransit::SecondsToDeparture(int32 Stop, float Time, const TCHAR* Type) const
{
    float Best = 1e9f;
    if (!Stops.IsValidIndex(Stop))
    {
        return Best;
    }
    for (const auto& Pat : Stops[Stop].Patterns)
    {
        const FTVAPattern& P = Patterns[Pat.Key];
        if (Pat.Value == 0 || Pat.Value == P.Stops.Num() - 1 || (Type && Lines[P.Line].Type != Type))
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
