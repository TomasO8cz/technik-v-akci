#include "TVADrive.h"
#include "Algo/BinarySearch.h"
#include "Misc/FileHelper.h"

namespace
{
    constexpr double Cell = 20000.0; // 200 m

    FIntPoint CellOf(const FVector2D& P)
    {
        return FIntPoint(FMath::FloorToInt(P.X / Cell), FMath::FloorToInt(P.Y / Cell));
    }

    enum : uint8 { Tunnel = 1, DestOnly = 2, Narrow = 4, MainFwd = 8, MainBack = 16, OnBridge = 32 };
}

bool FTVADrive::Load(const FString& File)
{
    TArray<uint8> D;
    if (!FFileHelper::LoadFileToArray(D, *File, FILEREAD_Silent) || D.Num() < 12 || FMemory::Memcmp(D.GetData(), "TVAS", 4) != 0)
    {
        return false;
    }
    int64 At_ = 4;
    bool bBad = false;
    auto Read = [&](void* To, int32 Size)
    {
        if (At_ + Size > D.Num())
        {
            bBad = true;
            FMemory::Memzero(To, Size);
            return;
        }
        FMemory::Memcpy(To, D.GetData() + At_, Size);
        At_ += Size;
    };
    auto Byte = [&]() { uint8 V = 0; Read(&V, 1); return V; };
    int32 Version = 0, Count = 0;
    Read(&Version, 4);
    Read(&Count, 4);
    if (Version != 1 || Count <= 0 || Count > 1000000)
    {
        return false;
    }
    Segs.SetNum(Count);
    for (int32 I = 0; I < Count && !bBad; ++I)
    {
        FSeg& G = Segs[I];
        Read(&G.Width, 4);
        G.Fwd = Byte();
        G.Back = Byte();
        G.LimitFwd = Byte();
        G.LimitBack = Byte();
        G.Flags = Byte();
        G.Speed = Byte();
        uint16 N = 0;
        Read(&N, 2);
        FBox2D Bounds(ForceInit);
        double Sum = 0.0;
        for (int32 K = 0; K < N && !bBad; ++K)
        {
            float X, Y;
            Read(&X, 4);
            Read(&Y, 4);
            const FVector2D P(X, Y);
            if (G.Pts.Num())
            {
                Sum += FVector2D::Distance(G.Pts.Last(), P);
            }
            G.Pts.Add(P);
            G.Len.Add(static_cast<float>(Sum));
            Bounds += P;
        }
        for (TArray<FTurn>* List : {&G.NextB, &G.NextA})
        {
            const int32 M = Byte();
            for (int32 K = 0; K < M && !bBad; ++K)
            {
                FTurn T;
                Read(&T.Seg, 4);
                T.bRev = Byte();
                T.Kind = Byte();
                if (T.Seg >= 0 && T.Seg < Count)
                {
                    List->Add(T);
                }
            }
        }
        if (G.Pts.Num() < 2)
        {
            continue;
        }
        G.Bounds = Bounds;
        const FIntPoint A = CellOf(Bounds.Min), B = CellOf(Bounds.Max);
        for (int32 Y = A.Y; Y <= B.Y; ++Y)
        {
            for (int32 X = A.X; X <= B.X; ++X)
            {
                Cells.FindOrAdd(FIntPoint(X, Y)).Add(I);
            }
        }
    }
    if (bBad)
    {
        Segs.Reset();
        Cells.Reset();
    }
    return Loaded();
}

double FTVADrive::Project(const FSeg& G, const FVector2D& P, double& S, FVector2D& On, FVector2D& Dir) const
{
    double Best = MAX_dbl;
    for (int32 I = 1; I < G.Pts.Num(); ++I)
    {
        const FVector2D A = G.Pts[I - 1], D = G.Pts[I] - A;
        const double T = FMath::Clamp(FVector2D::DotProduct(P - A, D) / FMath::Max(1.0, D.SizeSquared()), 0.0, 1.0);
        const FVector2D Q = A + D * T;
        const double Dist = FVector2D::Distance(P, Q);
        if (Dist < Best)
        {
            Best = Dist;
            On = Q;
            Dir = D.GetSafeNormal();
            S = G.Len[I - 1] + (G.Len[I] - G.Len[I - 1]) * T;
        }
    }
    return Best;
}

FVector2D FTVADrive::At(const FSeg& G, double S, FVector2D& Dir) const
{
    const int32 I = FMath::Clamp(Algo::UpperBound(G.Len, static_cast<float>(S)) - 1, 0, G.Pts.Num() - 2);
    const double L = FMath::Max(1.0, static_cast<double>(G.Len[I + 1] - G.Len[I]));
    Dir = (G.Pts[I + 1] - G.Pts[I]).GetSafeNormal();
    return G.Pts[I] + (G.Pts[I + 1] - G.Pts[I]) * FMath::Clamp((S - G.Len[I]) / L, 0.0, 1.0);
}

bool FTVADrive::Nearest(const FVector2D& P, const FVector2D& Heading, double MaxDist, bool bNoTunnel, FTVASpot& Out) const
{
    Out = FTVASpot();
    double Best = MAX_dbl;
    const FIntPoint A = CellOf(P - FVector2D(MaxDist, MaxDist)), B = CellOf(P + FVector2D(MaxDist, MaxDist));
    for (int32 Y = A.Y; Y <= B.Y; ++Y)
    {
        for (int32 X = A.X; X <= B.X; ++X)
        {
            const TArray<int32>* C = Cells.Find(FIntPoint(X, Y));
            if (!C)
            {
                continue;
            }
            for (int32 I : *C)
            {
                const FSeg& G = Segs[I];
                if (bNoTunnel && (G.Flags & Tunnel))
                {
                    continue;
                }
                double S = 0.0;
                FVector2D On, Dir;
                const double Dist = Project(G, P, S, On, Dir);
                if (Dist > MaxDist || Dist >= Best)
                {
                    continue;
                }
                for (const bool bRev : {false, true})
                {
                    if (!Allowed(G, bRev))
                    {
                        continue;
                    }
                    // proti směru je to horší o 30 m, napříč o 15 m
                    const double Along = FVector2D::DotProduct(Heading, bRev ? -Dir : Dir);
                    const double Score = Dist + (Heading.IsNearlyZero() ? 0.0 : (1.0 - Along) * 1500.0);
                    if (Score < Best)
                    {
                        Best = Score;
                        Out.Seg = I;
                        Out.bRev = bRev;
                        Out.S = bRev ? G.Length() - S : S;
                        Out.Point = On;
                    }
                }
            }
        }
    }
    return Out.IsValid();
}

void FTVADrive::LanePose(const FTVASpot& Spot, double Shift, FVector2D& Pos, FVector2D& Dir) const
{
    const FSeg& G = Segs[Spot.Seg];
    // ne až na konec úseku, tam bývá křižovatka
    const double Edge = FMath::Min(300.0, G.Length() * 0.5);
    const double Along = FMath::Clamp(Spot.S + Shift, Edge, G.Length() - Edge);
    Pos = At(G, Spot.bRev ? G.Length() - Along : Along, Dir);
    if (Spot.bRev)
    {
        Dir = -Dir;
    }
    const int32 Lanes = FMath::Max(1, G.Fwd + G.Back);
    const double Offset = (G.Flags & Narrow) ? 0.0 : G.Width * 0.5 - 0.5 * G.Width / Lanes;
    Pos += FVector2D(-Dir.Y, Dir.X) * Offset;
}

double FTVADrive::Clearance(const FVector2D& P) const
{
    double Best = 2000.0;
    const FIntPoint A = CellOf(P - FVector2D(Best, Best)), B = CellOf(P + FVector2D(Best, Best));
    for (int32 Y = A.Y; Y <= B.Y; ++Y)
    {
        for (int32 X = A.X; X <= B.X; ++X)
        {
            const TArray<int32>* C = Cells.Find(FIntPoint(X, Y));
            if (!C)
            {
                continue;
            }
            for (int32 I : *C)
            {
                const FSeg& G = Segs[I];
                const double Reach = Best + G.Width * 0.5;
                if ((G.Flags & Tunnel) || P.X < G.Bounds.Min.X - Reach || P.X > G.Bounds.Max.X + Reach ||
                    P.Y < G.Bounds.Min.Y - Reach || P.Y > G.Bounds.Max.Y + Reach)
                {
                    continue;
                }
                double S = 0.0;
                FVector2D On, Dir;
                Best = FMath::Min(Best, Project(G, P, S, On, Dir) - G.Width * 0.5);
            }
        }
    }
    return Best;
}

bool FTVADrive::Bridge(const FTVASpot& Spot) const
{
    return Spot.IsValid() && (Segs[Spot.Seg].Flags & OnBridge);
}

int32 FTVADrive::Limit(const FTVASpot& Spot) const
{
    return Spot.IsValid() ? (Spot.bRev ? Segs[Spot.Seg].LimitBack : Segs[Spot.Seg].LimitFwd) : 0;
}

void FTVADrive::Append(const FSeg& G, bool bRev, double From, double To, TArray<FVector2D>& Out) const
{
    const double L = G.Length();
    FVector2D Dir;
    Out.Add(At(G, bRev ? L - From : From, Dir));
    for (int32 I = 0; I < G.Pts.Num(); ++I)
    {
        const int32 K = bRev ? G.Pts.Num() - 1 - I : I;
        const double S = bRev ? L - G.Len[K] : G.Len[K];
        if (S > From && S < To)
        {
            Out.Add(G.Pts[K]);
        }
    }
    Out.Add(At(G, bRev ? L - To : To, Dir));
}

double FTVADrive::Seconds(const FSeg& G, double Length) const
{
    // tunely ve hře nemají tubus a „jen k cíli“ se neprojíždí
    const double Penalty = (G.Flags & Tunnel) ? 8.0 : (G.Flags & DestOnly) ? 4.0 : 1.0;
    return Length / (FMath::Max<int32>(10, G.Speed) / 3.6 * 100.0) * Penalty;
}

bool FTVADrive::Route(const FVector2D& From, const FVector2D& Heading, const FVector2D& To, TArray<FVector2D>& Out) const
{
    Out.Reset();
    FTVASpot Start, Goal;
    if (!Nearest(From, Heading, 30000.0, false, Start) || !Nearest(To, FVector2D::ZeroVector, 100000.0, false, Goal))
    {
        return false;
    }
    const FSeg& First = Segs[Start.Seg];
    const FSeg& Last = Segs[Goal.Seg];
    const double GoalS = Goal.bRev ? Last.Length() - Goal.S : Goal.S; // od bodu a

    // stav = úsek a směr (seg * 2 + rev); cena = sekundy potřebné k vjezdu na jeho začátek
    TArray<float> Cost;
    TArray<int32> Prev;
    Cost.Init(MAX_flt, Segs.Num() * 2);
    Prev.Init(-1, Segs.Num() * 2);
    struct FOpen
    {
        float Est;
        float So;
        int32 State;
        bool operator<(const FOpen& O) const { return Est < O.Est; }
    };
    TArray<FOpen> Open;
    const double Fastest = 130.0 / 3.6 * 100.0;
    auto Expand = [&](int32 Seg, bool bRev, float So, int32 FromState)
    {
        const FSeg& G = Segs[Seg];
        for (const FTurn& T : bRev ? G.NextA : G.NextB)
        {
            const float Turn = T.Kind == 1 ? 8.f : T.Kind == 2 ? 3.f : T.Kind == 3 ? 40.f : 0.5f;
            const int32 N = T.Seg * 2 + (T.bRev ? 1 : 0);
            if (So + Turn < Cost[N] && Segs[T.Seg].Pts.Num() > 1)
            {
                Cost[N] = So + Turn;
                Prev[N] = FromState;
                const FVector2D Entry = T.bRev ? Segs[T.Seg].Pts.Last() : Segs[T.Seg].Pts[0];
                Open.HeapPush({So + Turn + static_cast<float>(FVector2D::Distance(Entry, Goal.Point) / Fastest), So + Turn, N});
            }
        }
    };

    float Best = MAX_flt;
    int32 End = -1;        // stav, ve kterém leží cíl
    int32 StartState = -1; // směr, kterým se vyráží, když je cíl rovnou na tomtéž úseku
    // vyrazit se dá oběma povolenými směry, otočit se proti autu ale něco stojí
    for (const bool bRev : {false, true})
    {
        if (!Allowed(First, bRev))
        {
            continue;
        }
        const double S = bRev == Start.bRev ? Start.S : First.Length() - Start.S;
        const float Back = !Heading.IsNearlyZero() && bRev != Start.bRev ? 25.f : 0.f;
        if (Goal.Seg == Start.Seg)
        {
            const double G = bRev ? First.Length() - GoalS : GoalS;
            const float Direct = Back + static_cast<float>(Seconds(First, G - S));
            if (G >= S && Direct < Best)
            {
                Best = Direct;
                StartState = bRev ? 1 : 0;
            }
        }
        Expand(Start.Seg, bRev, Back + static_cast<float>(Seconds(First, First.Length() - S)), -2 - (bRev ? 1 : 0));
    }
    while (Open.Num())
    {
        FOpen O;
        Open.HeapPop(O, false);
        if (O.Est >= Best)
        {
            break;
        }
        if (O.So > Cost[O.State])
        {
            continue;
        }
        const int32 Seg = O.State / 2;
        const bool bRev = (O.State & 1) != 0;
        if (Seg == Goal.Seg)
        {
            const float Total = O.So + static_cast<float>(Seconds(Last, bRev ? Last.Length() - GoalS : GoalS));
            if (Total < Best)
            {
                Best = Total;
                End = O.State;
            }
        }
        Expand(Seg, bRev, O.So + static_cast<float>(Seconds(Segs[Seg], Segs[Seg].Length())), O.State);
    }
    if (Best == MAX_flt)
    {
        return false;
    }

    Out.Add(From);
    if (End < 0)
    {
        const bool bRev = StartState == 1;
        const double S = bRev == Start.bRev ? Start.S : First.Length() - Start.S;
        Append(First, bRev, S, bRev ? First.Length() - GoalS : GoalS, Out);
    }
    else
    {
        TArray<int32> Path;
        int32 N = End;
        for (; N >= 0; N = Prev[N])
        {
            Path.Add(N);
        }
        const bool bRev = N == -3;
        Append(First, bRev, bRev == Start.bRev ? Start.S : First.Length() - Start.S, First.Length(), Out);
        for (int32 I = Path.Num() - 1; I >= 0; --I)
        {
            const FSeg& G = Segs[Path[I] / 2];
            const bool bBack = (Path[I] & 1) != 0;
            Append(G, bBack, 0.0, I == 0 ? (bBack ? G.Length() - GoalS : GoalS) : G.Length(), Out);
        }
    }
    Out.Add(To);
    return true;
}
