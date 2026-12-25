#include "TVATracks.h"
#include "TVAData.h"
#include "TechnikVAkci.h"
#include "Algo/BinarySearch.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
    typedef TArray<TSharedPtr<FJsonValue>> FList;

    const FList& Items(const TSharedPtr<FJsonObject>& O, const TCHAR* Key)
    {
        static const FList Empty;
        const FList* A = nullptr;
        return O.IsValid() && O->TryGetArrayField(Key, A) ? *A : Empty;
    }

    int32 Int(const TSharedPtr<FJsonObject>& O, const TCHAR* Key)
    {
        double V = 0;
        O->TryGetNumberField(Key, V);
        return (int32)V;
    }

    FTVAWay Pair(const TSharedPtr<FJsonValue>& V)
    {
        const FList& A = V->AsArray();
        return A.Num() == 2 ? FTVAWay{(int32)A[0]->AsNumber(), A[1]->AsNumber() != 0.0} : FTVAWay();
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

bool FTVARoute::Height(double S, float& Out) const
{
    if (Z.Num() != Pts.Num() || Pts.Num() < 2)
    {
        return false;
    }
    const int32 I = FMath::Clamp(Algo::UpperBound(Len, S) - 1, 0, Pts.Num() - 2);
    const double L = FMath::Max(1.0, Len[I + 1] - Len[I]);
    Out = FMath::Lerp(Z[I], Z[I + 1], static_cast<float>(FMath::Clamp((S - Len[I]) / L, 0.0, 1.0)));
    return true;
}

void FTVATracks::LoadHeights(const FString& Path)
{
    FString Text;
    TSharedPtr<FJsonObject> Root;
    if (!TVAData::ReadText(Path, Text) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root.IsValid())
    {
        UE_LOG(LogTVA, Warning, TEXT("Výšky kolejí nejsou k dispozici (%s), šaliny pojedou po terénu."), *Path);
        return;
    }
    const FList& All = Items(Root, TEXT("koleje"));
    if (All.Num() != Tracks.Num())
    {
        UE_LOG(LogTVA, Warning, TEXT("Výšky kolejí patří k jiné síti, sestavte znovu mapu."));
        return;
    }
    for (int32 I = 0; I < Tracks.Num(); ++I)
    {
        const FList& Flat = All[I]->AsArray();
        FTrack& T = Tracks[I];
        T.Pts.Reset();
        T.Z.Reset();
        T.Len = 0.0;
        for (int32 J = 0; J + 2 < Flat.Num(); J += 3)
        {
            const FVector2D P(Flat[J]->AsNumber(), Flat[J + 1]->AsNumber());
            if (T.Pts.Num())
            {
                T.Len += FVector2D::Distance(T.Pts.Last(), P);
            }
            T.Pts.Add(P);
            T.Z.Add(static_cast<float>(Flat[J + 2]->AsNumber()));
        }
    }
}

bool FTVATracks::Load(const FString& Path)
{
    FString Text;
    TSharedPtr<FJsonObject> Root;
    if (!TVAData::ReadText(Path, Text))
    {
        return false;
    }
    TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Text);
    if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
    {
        UE_LOG(LogTVA, Error, TEXT("Vadný JSON %s"), *Path);
        return false;
    }
    for (const auto& V : Items(Root, TEXT("koleje")))
    {
        const TSharedPtr<FJsonObject> O = V->AsObject();
        FTrack T;
        const FList& Flat = Items(O, TEXT("body"));
        for (int32 I = 0; I + 1 < Flat.Num(); I += 2)
        {
            const FVector2D P(Flat[I]->AsNumber(), Flat[I + 1]->AsNumber());
            if (T.Pts.Num())
            {
                T.Len += FVector2D::Distance(T.Pts.Last(), P);
            }
            T.Pts.Add(P);
        }
        for (const auto& N : Items(O, TEXT("dal_b"))) { T.NextB.Add(Pair(N)); }
        for (const auto& N : Items(O, TEXT("dal_a"))) { T.NextA.Add(Pair(N)); }
        T.bTunnel = Int(O, TEXT("tunel")) != 0;
        if (!T.bTunnel)
        {
            O->TryGetBoolField(TEXT("tunel"), T.bTunnel);
        }
        Tracks.Add(MoveTemp(T));
    }
    for (int32 I = 0; I < Tracks.Num(); ++I)
    {
        for (const FTVAWay& N : Tracks[I].NextB) { Previous.FindOrAdd(N.Key(), FTVAWay{I, false}); }
        for (const FTVAWay& N : Tracks[I].NextA) { Previous.FindOrAdd(N.Key(), FTVAWay{I, true}); }
    }
    for (const auto& V : Items(Root, TEXT("vyhybky")))
    {
        const TSharedPtr<FJsonObject> O = V->AsObject();
        const TSharedPtr<FJsonObject>* From = nullptr;
        if (!O->TryGetObjectField(TEXT("z"), From))
        {
            continue;
        }
        FTVASwitch S;
        for (const auto& B : Items(O, TEXT("moznosti")))
        {
            const TSharedPtr<FJsonObject> Q = B->AsObject();
            FTVABranch Branch;
            Branch.Way = {Int(Q, TEXT("kolej")), Int(Q, TEXT("obracene")) != 0};
            FString Side;
            Q->TryGetStringField(TEXT("smer"), Side);
            Branch.Side = Side == TEXT("vlevo") ? -1 : Side == TEXT("vpravo") ? 1 : 0;
            S.Branches.Add(Branch);
        }
        S.Default = FMath::Clamp(Int(O, TEXT("vychozi")), 0, FMath::Max(0, S.Branches.Num() - 1));
        if (S.Branches.Num() > 1)
        {
            Switches.Add(FTVAWay{Int(*From, TEXT("kolej")), Int(*From, TEXT("obracene")) != 0}.Key(), MoveTemp(S));
        }
    }
    for (const auto& V : Items(Root, TEXT("trasy")))
    {
        const TSharedPtr<FJsonObject> O = V->AsObject();
        FTVALineTrack L;
        for (const auto& W : Items(O, TEXT("koleje")))
        {
            const FTVAWay Way = Pair(W);
            if (Tracks.IsValidIndex(Way.Track)) { L.Ways.Add(Way); }
        }
        O->TryGetNumberField(TEXT("zacatek"), L.Start);
        for (const auto& S : Items(O, TEXT("s"))) { L.Stops.Add(S->AsNumber()); }
        Lines.Add(MoveTemp(L));
    }
    for (const auto& V : Items(Root, TEXT("vzory")))
    {
        const TSharedPtr<FJsonObject> O = V->AsObject();
        PatternLine.Add(Int(O, TEXT("vzor")), Int(O, TEXT("trasa")));
    }
    UE_LOG(LogTVA, Display, TEXT("Koleje: %d úseků, %d výhybek, %d tras"), Tracks.Num(), Switches.Num(), Lines.Num());
    return Tracks.Num() > 0;
}

bool FTVATracks::Follow(const FTVAWay& From, FTVAWay& Out) const
{
    if (const FTVASwitch* S = Switch(From))
    {
        Out = S->Branches[S->Default].Way;
        return true;
    }
    if (!Tracks.IsValidIndex(From.Track))
    {
        return false;
    }
    const TArray<FTVAWay>& Next = From.bRev ? Tracks[From.Track].NextA : Tracks[From.Track].NextB;
    if (!Next.Num())
    {
        return false;
    }
    Out = Next[0];
    return true;
}

bool FTVATracks::Before(const FTVAWay& Way, FTVAWay& Out) const
{
    if (const FTVAWay* P = Previous.Find(Way.Key()))
    {
        Out = *P;
        return true;
    }
    return false;
}

void FTVATracks::Append(FTVARoute& Route, const FTVAWay& Way) const
{
    if (!Tracks.IsValidIndex(Way.Track))
    {
        return;
    }
    const FTrack& T = Tracks[Way.Track];
    const double From = Route.Len.Num() ? Route.Len.Last() : 0.0;
    double Sum = From;
    for (int32 I = 0; I < T.Pts.Num(); ++I)
    {
        const FVector2D P = T.Pts[Way.bRev ? T.Pts.Num() - 1 - I : I];
        if (Route.Pts.Num())
        {
            const double D = FVector2D::Distance(Route.Pts.Last(), P);
            if (D < 0.5)
            {
                continue;
            }
            Sum += D;
        }
        Route.Pts.Add(P);
        Route.Len.Add(Sum);
        if (T.Z.Num() == T.Pts.Num())
        {
            Route.Z.Add(T.Z[Way.bRev ? T.Pts.Num() - 1 - I : I]);
        }
    }
    if (T.bTunnel)
    {
        Route.Hidden.Add(FVector2D(From, Sum));
    }
}
