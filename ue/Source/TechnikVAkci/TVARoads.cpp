#include "TVARoads.h"
#include "Misc/FileHelper.h"

namespace
{
    constexpr double Cell = 20000.0; // 200 m

    FIntPoint CellOf(const FVector2D& P)
    {
        return FIntPoint(FMath::FloorToInt(P.X / Cell), FMath::FloorToInt(P.Y / Cell));
    }
}

bool FTVARoads::Load(const FString& File)
{
    TArray<uint8> D;
    if (!FFileHelper::LoadFileToArray(D, *File, FILEREAD_Silent) || D.Num() < 16 || FMemory::Memcmp(D.GetData(), "TVAR", 4) != 0)
    {
        return false;
    }
    int32 At = 4;
    auto Int = [&]() { int32 V = 0; if (At + 4 <= D.Num()) { FMemory::Memcpy(&V, &D[At], 4); } At += 4; return V; };
    if (Int() != 1)
    {
        return false;
    }
    const int32 NodeCount = Int();
    if (NodeCount <= 0 || At + (int64)NodeCount * 8 > D.Num())
    {
        return false;
    }
    Nodes.SetNumUninitialized(NodeCount);
    for (int32 I = 0; I < NodeCount; ++I, At += 8)
    {
        float X, Y;
        FMemory::Memcpy(&X, &D[At], 4);
        FMemory::Memcpy(&Y, &D[At + 4], 4);
        Nodes[I] = FVector2D(X * 100.0, Y * 100.0);
    }
    const int32 WayCount = Int();
    TArray<int32> Degree;
    Degree.SetNumZeroed(NodeCount + 1);
    for (int32 W = 0; W < WayCount && At + 6 <= D.Num(); ++W)
    {
        FWay Way;
        Way.Class = D[At];
        Way.Flags = D[At + 1];
        At += 2;
        const int32 N = Int();
        if (N < 2 || At + (int64)N * 4 > D.Num())
        {
            break;
        }
        Way.Nodes.SetNumUninitialized(N);
        FMemory::Memcpy(Way.Nodes.GetData(), &D[At], N * 4);
        At += N * 4;
        for (int32 I = 0; I < N; ++I)
        {
            if (!Nodes.IsValidIndex(Way.Nodes[I]))
            {
                return false;
            }
            Way.Bounds += Nodes[Way.Nodes[I]];
            if (I > 0)
            {
                ++Degree[Way.Nodes[I]];
                ++Degree[Way.Nodes[I - 1]];
            }
        }
        const FIntPoint A = CellOf(Way.Bounds.Min), B = CellOf(Way.Bounds.Max);
        const int32 Index = Ways.Add(MoveTemp(Way));
        for (int32 Y = A.Y; Y <= B.Y; ++Y)
        {
            for (int32 X = A.X; X <= B.X; ++X)
            {
                Cells.FindOrAdd(FIntPoint(X, Y)).Add(Index);
            }
        }
    }

    const int32 Lots = At + 4 <= D.Num() ? Int() : 0;
    for (int32 I = 0; I < Lots && At + 8 <= D.Num(); ++I, At += 8)
    {
        float X, Y;
        FMemory::Memcpy(&X, &D[At], 4);
        FMemory::Memcpy(&Y, &D[At + 4], 4);
        Parking.Add(FVector2D(X * 100.0, Y * 100.0));
    }

    First.SetNumZeroed(NodeCount + 1);
    for (int32 I = 0, Sum = 0; I <= NodeCount; ++I)
    {
        First[I] = Sum;
        Sum += I < NodeCount ? Degree[I] : 0;
    }
    Edges.SetNumUninitialized(First[NodeCount]);
    TArray<int32> Fill = First;
    for (const FWay& Way : Ways)
    {
        for (int32 I = 1; I < Way.Nodes.Num(); ++I)
        {
            const int32 A = Way.Nodes[I - 1], B = Way.Nodes[I];
            const float Len = FVector2D::Distance(Nodes[A], Nodes[B]);
            Edges[Fill[A]++] = {B, Len, Way.Flags};
            Edges[Fill[B]++] = {A, Len, Way.Flags};
        }
    }

    // hlavní souvislá síť pro auta a pro chodce, ať se cíl nepřichytí na odříznutý kousek
    Main.SetNumZeroed(NodeCount);
    for (int32 Mode = 1; Mode <= 2; ++Mode)
    {
        TArray<int32> Part, Stack;
        Part.Init(-1, NodeCount);
        int32 Parts = 0, Best = -1, BestSize = 0;
        for (int32 Start = 0; Start < NodeCount; ++Start)
        {
            if (Part[Start] >= 0)
            {
                continue;
            }
            int32 Size = 0;
            Stack.Reset();
            Stack.Add(Start);
            Part[Start] = Parts;
            while (Stack.Num())
            {
                const int32 N = Stack.Pop(false);
                ++Size;
                for (int32 E = First[N]; E < First[N + 1]; ++E)
                {
                    if ((Edges[E].Flags & Mode) && Part[Edges[E].To] < 0)
                    {
                        Part[Edges[E].To] = Parts;
                        Stack.Add(Edges[E].To);
                    }
                }
            }
            if (Size > BestSize)
            {
                BestSize = Size;
                Best = Parts;
            }
            ++Parts;
        }
        for (int32 I = 0; I < NodeCount; ++I)
        {
            if (Part[I] == Best)
            {
                Main[I] |= Mode;
            }
        }
    }
    return Loaded();
}

void FTVARoads::Query(const FBox2D& Area, int32 MinClass, TArray<int32>& Out) const
{
    Out.Reset();
    TSet<int32> Seen;
    const FIntPoint A = CellOf(Area.Min), B = CellOf(Area.Max);
    for (int32 Y = A.Y; Y <= B.Y; ++Y)
    {
        for (int32 X = A.X; X <= B.X; ++X)
        {
            if (const TArray<int32>* C = Cells.Find(FIntPoint(X, Y)))
            {
                for (int32 I : *C)
                {
                    if (Ways[I].Class >= MinClass && !Seen.Contains(I) && Ways[I].Bounds.Intersect(Area))
                    {
                        Seen.Add(I);
                        Out.Add(I);
                    }
                }
            }
        }
    }
}

double FTVARoads::Clearance(const FVector2D& P) const
{
    TArray<int32> Near;
    Query(FBox2D(P - FVector2D(2000, 2000), P + FVector2D(2000, 2000)), 0, Near);
    double Best = 2000.0;
    for (int32 W : Near)
    {
        const FWay& Way = Ways[W];
        const bool bRail = (Way.Flags & 4) != 0;
        if (!bRail && !(Way.Flags & 1))
        {
            continue;
        }
        const double Half = bRail ? 180.0 : Way.Class >= 3 ? 550.0 : Way.Class == 2 ? 350.0 : 220.0;
        for (int32 I = 1; I < Way.Nodes.Num(); ++I)
        {
            const FVector2D Q = FMath::ClosestPointOnSegment2D(P, Nodes[Way.Nodes[I - 1]], Nodes[Way.Nodes[I]]);
            Best = FMath::Min(Best, FVector2D::Distance(P, Q) - Half);
        }
    }
    return Best;
}

bool FTVARoads::Snap(const FVector2D& P, int32 Mode, FSnap& Out) const
{
    TArray<int32> Near;
    for (double R = 15000.0; R <= 250000.0; R *= 4.0)
    {
        Query(FBox2D(P - FVector2D(R, R), P + FVector2D(R, R)), 0, Near);
        double Best = R * R * 2.0;
        for (int32 W : Near)
        {
            const FWay& Way = Ways[W];
            if (!(Way.Flags & Mode))
            {
                continue;
            }
            for (int32 I = 1; I < Way.Nodes.Num(); ++I)
            {
                const int32 A = Way.Nodes[I - 1], B = Way.Nodes[I];
                if (!(Main[A] & Mode))
                {
                    continue;
                }
                const FVector2D D = Nodes[B] - Nodes[A];
                const double T = FMath::Clamp(FVector2D::DotProduct(P - Nodes[A], D) / FMath::Max(1.0, D.SizeSquared()), 0.0, 1.0);
                const FVector2D Q = Nodes[A] + D * T;
                const double Dist = FVector2D::DistSquared(P, Q);
                if (Dist < Best)
                {
                    Best = Dist;
                    Out.A = A;
                    Out.B = B;
                    Out.Point = Q;
                }
            }
        }
        if (Out.A >= 0)
        {
            return true;
        }
    }
    return false;
}

bool FTVARoads::Route(const FVector2D& From, const FVector2D& To, bool bCar, TArray<FVector2D>& Out) const
{
    Out.Reset();
    const int32 Mode = bCar ? 1 : 2;
    FSnap S, G;
    if (!Loaded() || !Snap(From, Mode, S) || !Snap(To, Mode, G))
    {
        return false;
    }
    Cost.Init(MAX_flt, Nodes.Num());
    Prev.Init(-1, Nodes.Num());
    struct FOpen
    {
        float Est;
        float So;
        int32 Node;
        bool operator<(const FOpen& O) const { return Est < O.Est; }
    };
    TArray<FOpen> Open;
    auto Push = [&](int32 N, float So, int32 From_)
    {
        if (So < Cost[N])
        {
            Cost[N] = So;
            Prev[N] = From_;
            Open.HeapPush({So + (float)FVector2D::Distance(Nodes[N], G.Point), So, N});
        }
    };
    Push(S.A, (float)FVector2D::Distance(S.Point, Nodes[S.A]), -1);
    Push(S.B, (float)FVector2D::Distance(S.Point, Nodes[S.B]), -1);
    int32 End = -1;
    float EndCost = MAX_flt;
    while (Open.Num())
    {
        FOpen O;
        Open.HeapPop(O, false);
        if (O.Est >= EndCost)
        {
            break;
        }
        if (O.So > Cost[O.Node])
        {
            continue;
        }
        if (O.Node == G.A || O.Node == G.B)
        {
            const float Total = O.So + (float)FVector2D::Distance(Nodes[O.Node], G.Point);
            if (Total < EndCost)
            {
                EndCost = Total;
                End = O.Node;
            }
        }
        for (int32 E = First[O.Node]; E < First[O.Node + 1]; ++E)
        {
            if (Edges[E].Flags & Mode)
            {
                Push(Edges[E].To, O.So + Edges[E].Cost, O.Node);
            }
        }
    }
    if (End < 0)
    {
        return false;
    }
    TArray<FVector2D> Back;
    Back.Add(To);
    Back.Add(G.Point);
    for (int32 N = End; N >= 0; N = Prev[N])
    {
        Back.Add(Nodes[N]);
    }
    Back.Add(S.Point);
    Back.Add(From);
    Out.Reserve(Back.Num());
    for (int32 I = Back.Num() - 1; I >= 0; --I)
    {
        Out.Add(Back[I]);
    }
    return true;
}
