#include "TVAData.h"
#include "TechnikVAkci.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

typedef TSharedPtr<FJsonObject> FObj;
typedef TArray<TSharedPtr<FJsonValue>> FArr;

bool FTVADistrict::Contains(const FVector2D& P) const
{
    bool bIn = false;
    for (const TArray<FVector2D>& R : Rings)
    {
        for (int32 I = 0, J = R.Num() - 1; I < R.Num(); J = I++)
        {
            if ((R[I].Y > P.Y) != (R[J].Y > P.Y) &&
                P.X < (R[J].X - R[I].X) * (P.Y - R[I].Y) / (R[J].Y - R[I].Y) + R[I].X)
            {
                bIn = !bIn;
            }
        }
    }
    return bIn;
}

const FTVADistrict* FTVACityMeta::DistrictAt(const FVector2D& Cm) const
{
    return Districts.FindByPredicate([&](const FTVADistrict& D) { return D.Contains(Cm); });
}

const FTVADistrict* FTVACityMeta::FindDistrict(const FString& Name) const
{
    return Districts.FindByPredicate([&](const FTVADistrict& D) { return D.Name == Name || D.Short == Name; });
}

const FTVACard* FTVAChapter::FindCard(const FString& CardId) const
{
    return Cards.FindByPredicate([&](const FTVACard& K) { return K.Id == CardId; });
}

FString FTVAChapter::PersonName(const FString& Key) const
{
    if (const FTVAPerson* P = People.Find(Key))
    {
        return P->Name;
    }
    return Key == TEXT("ty") ? FString(TEXT("Ty")) : Key;
}

FLinearColor FTVAChapter::PersonColor(const FString& Key) const
{
    if (const FTVAPerson* P = People.Find(Key))
    {
        return P->Color;
    }
    return FLinearColor(0.9f, 0.45f, 0.08f);
}

namespace
{
    FString Str(const FObj& O, const TCHAR* Key)
    {
        FString S;
        if (O.IsValid())
        {
            O->TryGetStringField(Key, S);
        }
        return S;
    }

    double Num(const FObj& O, const TCHAR* Key, double Default = 0.0)
    {
        double V = Default;
        if (O.IsValid())
        {
            O->TryGetNumberField(Key, V);
        }
        return V;
    }

    FArr Arr(const FObj& O, const TCHAR* Key)
    {
        const FArr* A = nullptr;
        if (O.IsValid() && O->TryGetArrayField(Key, A))
        {
            return *A;
        }
        return FArr();
    }

    FObj Obj(const TSharedPtr<FJsonValue>& V)
    {
        const FObj* O = nullptr;
        return V.IsValid() && V->TryGetObject(O) ? *O : FObj();
    }

    FObj Child(const FObj& O, const TCHAR* Key)
    {
        const FObj* C = nullptr;
        return O.IsValid() && O->TryGetObjectField(Key, C) ? *C : FObj();
    }

    TArray<FString> Strings(const FArr& A)
    {
        TArray<FString> Out;
        for (const auto& V : A)
        {
            FString S;
            if (V->TryGetString(S))
            {
                Out.Add(S);
            }
            else if (FObj O = Obj(V))
            {
                FString T = Str(O, TEXT("text"));
                if (T.IsEmpty()) T = Str(O, TEXT("nazev"));
                const FString Url = Str(O, TEXT("url"));
                if (!Url.IsEmpty()) T += (T.IsEmpty() ? TEXT("") : TEXT(" – ")) + Url;
                Out.Add(T);
            }
        }
        return Out;
    }

    TArray<FTVALine> Lines(const FObj& O, const TCHAR* Key)
    {
        TArray<FTVALine> Out;
        if (!O.IsValid() || !O->HasField(Key))
        {
            return Out;
        }
        FString Single;
        if (O->TryGetStringField(Key, Single))
        {
            Out.Add({TEXT(""), Single, TEXT("")});
            return Out;
        }
        for (const auto& V : Arr(O, Key))
        {
            FString S;
            if (V->TryGetString(S))
            {
                Out.Add({TEXT(""), S, TEXT("")});
            }
            else if (FObj L = Obj(V))
            {
                Out.Add({Str(L, TEXT("kdo")), Str(L, TEXT("text")), Str(L, TEXT("hlas"))});
            }
        }
        return Out;
    }

    TSharedPtr<FJsonValue> ParseFile(const FString& Path)
    {
        FString Text;
        TSharedPtr<FJsonValue> Root;
        if (TVAData::ReadText(Path, Text))
        {
            TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Text);
            if (!FJsonSerializer::Deserialize(Reader, Root))
            {
                UE_LOG(LogTVA, Error, TEXT("Vadný JSON: %s (%s)"), *Path, *Reader->GetErrorMessage());
            }
        }
        return Root;
    }

    FTVAQuestion ParseQuestion(const FObj& Q)
    {
        FTVAQuestion Out;
        Out.Id = Str(Q, TEXT("id"));
        Out.Topic = Str(Q, TEXT("tema"));
        Out.Text = Str(Q, TEXT("text"));
        Out.Explanation = Str(Q, TEXT("vysvetleni"));
        Out.Options = Strings(Arr(Q, TEXT("moznosti")));
        Out.Cards = Strings(Arr(Q, TEXT("vyklad")));
        Out.Steps = Strings(Arr(Q, TEXT("postup")));
        Out.Mistakes = Strings(Arr(Q, TEXT("omyly")));
        Out.Correct = FMath::Clamp((int32)Num(Q, TEXT("spravna")), 0, FMath::Max(0, Out.Options.Num() - 1));
        Out.Difficulty = (int32)Num(Q, TEXT("obtiznost"), 1);
        return Out;
    }

    void ParseChapter(const FObj& Root, FTVAChapter& C)
    {
        C.Goals = Strings(Arr(Root, TEXT("cile")));
        C.Sources = Strings(Arr(Root, TEXT("zdroje")));
        for (const auto& V : Arr(Root, TEXT("postavy")))
        {
            FObj P = Obj(V);
            FTVAPerson Person;
            Person.Name = Str(P, TEXT("jmeno"));
            Person.Role = Str(P, TEXT("role"));
            const FString Color = Str(P, TEXT("barva"));
            if (!Color.IsEmpty())
            {
                Person.Color = FLinearColor(FColor::FromHex(Color));
            }
            C.People.Add(Str(P, TEXT("klic")), Person);
        }
        for (const auto& V : Arr(Root, TEXT("vyklad")))
        {
            FObj K = Obj(V);
            C.Cards.Add({Str(K, TEXT("id")), Str(K, TEXT("nazev")), Str(K, TEXT("kdo")), Str(K, TEXT("text")), Str(K, TEXT("priklad"))});
        }
        C.Intro = Lines(Root, TEXT("uvod"));
        C.Outro = Lines(Root, TEXT("zaver"));
        for (const auto& V : Arr(Root, TEXT("mise")))
        {
            FObj M = Obj(V);
            FTVAMission Mi;
            Mi.Id = Str(M, TEXT("id"));
            Mi.Name = Str(M, TEXT("nazev"));
            Mi.Client = Str(M, TEXT("klient"));
            FObj Place = Child(M, TEXT("misto"));
            Mi.PlaceDesc = Str(Place, TEXT("popis"));
            Mi.PlaceType = Str(Place, TEXT("typ"));
            Mi.Street = Str(Place, TEXT("ulice"));
            Mi.Lat = Num(Place, TEXT("lat"));
            Mi.Lon = Num(Place, TEXT("lon"));
            Mi.bExact = Place.IsValid() && Place->HasField(TEXT("povrch"));
            {
                TArray<FString> Legs;
                for (const auto& U : Arr(Child(Place, TEXT("cesta")), TEXT("useky")))
                {
                    FObj Leg = Obj(U);
                    Legs.Add(FString::Printf(TEXT("%s %s: %s → %s"), *Str(Leg, TEXT("typ")), *Str(Leg, TEXT("linka")),
                                             *Str(Leg, TEXT("z")), *Str(Leg, TEXT("do"))));
                }
                Mi.Connection = FString::Join(Legs, TEXT("\n"));
            }
            Mi.Problem = Str(M, TEXT("problem"));
            Mi.Talk = Lines(M, TEXT("rozhovor"));
            Mi.Notes = Strings(Arr(M, TEXT("poznamky")));
            Mi.Topics = Strings(Arr(M, TEXT("temata")));
            for (const auto& SV : Arr(M, TEXT("kroky")))
            {
                FObj S = Obj(SV);
                Mi.Steps.Add({Str(S, TEXT("nazev")), Str(S, TEXT("hlaska")), Str(S, TEXT("tema"))});
            }
            Mi.Reward = (int32)Num(M, TEXT("odmena"), 50);
            Mi.DoneLines = Lines(M, TEXT("dokonceno"));
            C.Missions.Add(MoveTemp(Mi));
        }
        for (const auto& V : Arr(Root, TEXT("otazky")))
        {
            FTVAQuestion Q = ParseQuestion(Obj(V));
            if (Q.Options.Num() >= 2)
            {
                C.Questions.Add(MoveTemp(Q));
            }
        }
    }
}

namespace TVAData
{
    FString Dir()
    {
        return FPaths::ProjectContentDir() / TEXT("Data");
    }

    bool ReadText(const FString& Path, FString& Out)
    {
        TArray<uint8> Bytes;
        if (!FFileHelper::LoadFileToArray(Bytes, *Path, FILEREAD_Silent))
        {
            return false;
        }
        const int32 Skip = Bytes.Num() >= 3 && Bytes[0] == 0xEF && Bytes[1] == 0xBB && Bytes[2] == 0xBF ? 3 : 0;
        const FUTF8ToTCHAR Conv(reinterpret_cast<const ANSICHAR*>(Bytes.GetData()) + Skip, Bytes.Num() - Skip);
        Out = FString(Conv.Length(), Conv.Get());
        return true;
    }

    bool LoadCity(FTVACityMeta& Out)
    {
        TSharedPtr<FJsonValue> Root = ParseFile(Dir() / TEXT("map/city.json"));
        FObj R = Obj(Root);
        if (!R.IsValid())
        {
            return false;
        }
        Out.TileSize = Num(R, TEXT("dlazdice"), 500);
        Out.TexMargin = Num(R, TEXT("tex_okraj"), 48);
        Out.E0 = Num(R, TEXT("e0"), Out.E0);
        Out.N0 = Num(R, TEXT("n0"), Out.N0);
        FObj Far = Child(R, TEXT("far"));
        Out.FarOrigin = FVector2D(Num(Far, TEXT("x0")), Num(Far, TEXT("y0")));
        Out.FarSize = Num(Far, TEXT("velikost"), 1);
        for (const auto& V : Arr(R, TEXT("klice")))
        {
            const FArr& K = V->AsArray();
            Out.Keys.Add(FIntPoint((int32)K[0]->AsNumber(), (int32)K[1]->AsNumber()));
        }
        for (const auto& V : Arr(R, TEXT("mc")))
        {
            FObj M = Obj(V);
            FTVADistrict D;
            D.Name = Str(M, TEXT("nazev"));
            D.Short = Str(M, TEXT("kratky"));
            const FArr C = Arr(M, TEXT("stred"));
            if (C.Num() == 2)
            {
                D.Center = FVector2D(C[0]->AsNumber(), C[1]->AsNumber()) * 100.0;
            }
            for (const auto& RV : Arr(M, TEXT("hranice")))
            {
                const FArr& Flat = RV->AsArray();
                TArray<FVector2D> Ring;
                for (int32 I = 0; I + 1 < Flat.Num(); I += 2)
                {
                    Ring.Add(FVector2D(Flat[I]->AsNumber(), Flat[I + 1]->AsNumber()) * 100.0);
                }
                D.Rings.Add(MoveTemp(Ring));
            }
            Out.Districts.Add(MoveTemp(D));
        }
        Out.bValid = Out.Keys.Num() > 0;
        return Out.bValid;
    }

    void LoadChapters(TArray<FTVAChapter>& Out, const FTVACityMeta& City)
    {
        const FString Base = Dir() / TEXT("obsah");
        TSharedPtr<FJsonValue> Root = ParseFile(Base / TEXT("index.json"));
        FArr Index;
        if (Root.IsValid())
        {
            Index = Root->Type == EJson::Array ? Root->AsArray() : Arr(Obj(Root), TEXT("kapitoly"));
        }
        for (const auto& V : Index)
        {
            FObj E = Obj(V);
            FTVAChapter C;
            C.Id = Str(E, TEXT("id"));
            C.Order = (int32)Num(E, TEXT("poradi"), Out.Num() + 1);
            C.District = Str(E, TEXT("mestska_cast"));
            C.Name = Str(E, TEXT("nazev"));
            C.Topic = Str(E, TEXT("tema"));
            C.File = Str(E, TEXT("soubor"));
            C.bReady = Str(E, TEXT("stav")) != TEXT("osnova");
            if (FObj Full = Obj(ParseFile(Base / C.File)))
            {
                ParseChapter(Full, C);
            }
            C.bReady &= C.Missions.Num() > 0 && C.Questions.Num() > 0;
            Out.Add(MoveTemp(C));
        }
        // městské části bez učiva mají kapitolu jako "připravuje se"
        for (const FTVADistrict& D : City.Districts)
        {
            if (!Out.ContainsByPredicate([&](const FTVAChapter& C) { return C.District == D.Name || C.District == D.Short; }))
            {
                FTVAChapter C;
                C.Id = D.Short;
                C.Order = Out.Num() + 1;
                C.District = D.Name;
                C.Name = D.Short;
                C.Topic = TEXT("Učivo se připravuje");
                Out.Add(MoveTemp(C));
            }
        }
        Out.StableSort([](const FTVAChapter& A, const FTVAChapter& B) { return A.Order < B.Order; });
        UE_LOG(LogTVA, Display, TEXT("Kapitol: %d, hotových: %d"), Out.Num(),
               Out.FilterByPredicate([](const FTVAChapter& C) { return C.bReady; }).Num());
    }

    void LoadSubtitles(const FString& Name, TArray<FTVASubtitle>& Out)
    {
        Out.Reset();
        FObj Root = Obj(ParseFile(Dir() / TEXT("film") / (Name + TEXT(".json"))));
        if (!Root.IsValid())
        {
            return;
        }
        for (const auto& V : Arr(Root, TEXT("titulky")))
        {
            FObj S = Obj(V);
            Out.Add({(float)Num(S, TEXT("od")), (float)Num(S, TEXT("do")), Str(S, TEXT("jmeno")), Str(S, TEXT("text"))});
        }
    }

    void LoadSkins(TArray<FTVASkin>& Out)
    {
        // postavy z ue/postavy (do /Game/Postavy je nahraje postavy/import_ue.py)
        TSharedPtr<FJsonValue> Root = ParseFile(Dir() / TEXT("postavy/katalog.json"));
        FArr List;
        if (Root.IsValid())
        {
            List = Root->Type == EJson::Array ? Root->AsArray() : Arr(Obj(Root), TEXT("postavy"));
        }
        for (const auto& V : List)
        {
            FObj E = Obj(V);
            FTVASkin S;
            S.Id = Str(E, TEXT("id"));
            S.Name = Str(E, TEXT("nazev"));
            S.Description = Str(E, TEXT("popis"));
            S.Price = (int32)Num(E, TEXT("cena"));
            const FString Asset = FPaths::GetBaseFilename(Str(E, TEXT("mesh")));
            S.MeshPath = FString::Printf(TEXT("/Game/Postavy/Modely/%s.%s"), *Asset, *Asset);
            S.AnimPrefix = TEXT("/Game/Postavy/Animace/A_");
            S.ThumbPath = FString::Printf(TEXT("/Game/Postavy/Nahledy/%s.%s"), *S.Id, *S.Id);
            const FString Rarity = Str(E, TEXT("vzacnost"));
            S.bCommon = Rarity.IsEmpty() || Rarity == TEXT("běžná");
            if (!S.Id.IsEmpty() && !Asset.IsEmpty())
            {
                Out.Add(S);
            }
        }
        Out.StableSort([](const FTVASkin& A, const FTVASkin& B) { return A.Price < B.Price; });
    }

    FVector2D FromLatLon(double Lat, double Lon)
    {
        // kvadratická náhrada převodu do EPSG:5514, na území Brna přesná na 2 cm
        const double A = Lat - 49.2, O = Lon - 16.6;
        const double X = -68281.350178 + 7244831.981253 * O + 1196492.185199 * A + 5179.038625 * O * O
            - 146220.968142 * O * A + 134.803074 * A * A;
        const double Y = 14965.192348 + 784061.470418 * O - 11055735.63937 * A - 47904.451892 * O * O
            - 15808.161622 * O * A - 851.36477 * A * A;
        return FVector2D(X, Y);
    }
}
