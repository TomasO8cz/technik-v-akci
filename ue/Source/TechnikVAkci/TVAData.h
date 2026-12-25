#pragma once

#include "CoreMinimal.h"

/** Data hry: město, kapitoly (učivo), skiny. Vše se čte z Content/Data. */

struct FTVADistrict
{
    FString Name;                    // "Brno-Slatina"
    FString Short;                   // "Slatina"
    FVector2D Center = FVector2D::ZeroVector;   // cm
    TArray<TArray<FVector2D>> Rings; // cm
    bool Contains(const FVector2D& P) const;
};

struct FTVACityMeta
{
    double TileSize = 500.0;         // m
    double TexMargin = 48.0;         // m
    double E0 = -598000.0;
    double N0 = -1160000.0;
    FVector2D FarOrigin = FVector2D::ZeroVector; // m
    double FarSize = 1.0;            // m
    TArray<FIntPoint> Keys;
    TArray<FTVADistrict> Districts;
    bool bValid = false;
    const FTVADistrict* DistrictAt(const FVector2D& Cm) const;
    const FTVADistrict* FindDistrict(const FString& Name) const;
};

struct FTVALine
{
    FString Who;
    FString Text;
    FString Voice;   // klíč nahrávky, může být prázdný
};

/** Titulek filmové scény (čas v sekundách od začátku filmu). */
struct FTVASubtitle
{
    float From = 0.f;
    float To = 0.f;
    FString Who;         // prázdné u vypravěče
    FString Text;
};

/** Karta výkladu: co hráč uslyší před otázkou, která z ní vychází. */
struct FTVACard
{
    FString Id;          // zároveň klíč nahrávky
    FString Name;
    FString Who;
    FString Text;
    FString Example;     // jen se čte
};

struct FTVAQuestion
{
    FString Id;
    FString Topic;
    FString Text;
    FString Explanation;
    TArray<FString> Options;
    TArray<FString> Cards;      // karty výkladu, které musí hráč vidět předem
    TArray<FString> Steps;      // postup výpočtu
    TArray<FString> Mistakes;   // proč neplatí jednotlivé možnosti (stejné pořadí jako Options)
    int32 Correct = 0;
    int32 Difficulty = 1;
};

struct FTVAStep
{
    FString Name;
    FString Message;
    FString Topic;
};

struct FTVAPerson
{
    FString Name;
    FString Role;
    FLinearColor Color = FLinearColor(0.9f, 0.5f, 0.15f);
};

struct FTVAMission
{
    FString Id;
    FString Name;
    FString Client;
    FString PlaceDesc;
    FString PlaceType;
    FString Street;
    FString Connection; // spojení MHD z předchozí mise, pro navigaci
    FString Problem;
    double Lat = 0.0;
    double Lon = 0.0;
    bool bExact = false; // bod je ověřený na chodníku, neposouvá se
    TArray<FTVALine> Talk;
    TArray<FString> Notes;
    TArray<FTVAStep> Steps;
    TArray<FString> Topics;
    TArray<FTVALine> DoneLines;
    int32 Reward = 50;
};

struct FTVAChapter
{
    FString Id;
    int32 Order = 0;
    FString District;
    FString Name;
    FString Topic;
    FString File;
    bool bReady = false;            // hotová (ne jen osnova)
    TArray<FString> Goals;
    TMap<FString, FTVAPerson> People;
    TArray<FTVALine> Intro;
    TArray<FTVAMission> Missions;
    TArray<FTVALine> Outro;
    TArray<FTVAQuestion> Questions;
    TArray<FTVACard> Cards;
    TArray<FString> Sources;
    const FTVACard* FindCard(const FString& CardId) const;
    FString PersonName(const FString& Key) const;
    FLinearColor PersonColor(const FString& Key) const;
};

struct FTVASkin
{
    FString Id;
    FString Name;
    FString Description;
    int32 Price = 0;
    FString MeshPath;                // /Game/... kostry
    FString AnimPrefix;              // složka s animacemi importovaného skinu, prázdné = mannequin
    FLinearColor Tint = FLinearColor::White;
    bool bTint = false;
    FString ThumbPath;               // náhled do obchodu
    bool bCommon = true;             // běžný vzhled (může ho mít i zákazník)
};

namespace TVAData
{
    FString Dir();                                       // Content/Data
    void LoadSubtitles(const FString& Name, TArray<FTVASubtitle>& Out);   // Data/film/<Name>.json
    bool ReadText(const FString& Path, FString& Out);    // UTF-8
    bool LoadCity(FTVACityMeta& Out);
    void LoadChapters(TArray<FTVAChapter>& Out, const FTVACityMeta& City);
    void LoadSkins(TArray<FTVASkin>& Out);
    /** WGS84 -> herní cm (přes předpočítanou místní aproximaci S-JTSK). */
    FVector2D FromLatLon(double Lat, double Lon);
}
