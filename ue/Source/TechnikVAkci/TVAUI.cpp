#include "TVAUI.h"
#include "TVAGame.h"
#include "TVACity.h"
#include "TVATransit.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/Texture2D.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Brushes/SlateColorBrush.h"
#include "Brushes/SlateImageBrush.h"
#include "Styling/CoreStyle.h"
#include "Styling/SlateStyle.h"
#include "Rendering/DrawElements.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Widgets/SLeafWidget.h"
#include "Widgets/SOverlay.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SDPIScaler.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/Layout/SSpacer.h"
#include "Widgets/Text/STextBlock.h"
#include "Widgets/Text/SRichTextBlock.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Input/SSlider.h"
#include "Widgets/Images/SImage.h"
#include "ImageUtils.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonSerializer.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"

namespace TVAStyle
{
    const FLinearColor Ink(0.91f, 0.93f, 0.96f);
    const FLinearColor Dim(0.55f, 0.6f, 0.68f);
    const FLinearColor Accent(0.95f, 0.17f, 0.008f);
    const FLinearColor Gold(1.f, 0.62f, 0.02f);
    const FLinearColor Good(0.05f, 0.45f, 0.09f);
    const FLinearColor Bad(0.55f, 0.03f, 0.03f);
    const FLinearColor Card(0.016f, 0.022f, 0.04f, 0.96f);
    const FLinearColor Panel(0.006f, 0.009f, 0.018f, 0.88f);

    FSlateFontInfo Font(int32 Size, const char* Face = "Regular")
    {
        return FCoreStyle::GetDefaultFontStyle(Face, Size);
    }

    const FSlateBrush* PanelBrush()
    {
        static const FSlateRoundedBoxBrush B(Panel, 14.f);
        return &B;
    }
    const FSlateBrush* CardBrush()
    {
        static const FSlateRoundedBoxBrush B(Card, 10.f);
        return &B;
    }
    const FSlateBrush* ShadeBrush()
    {
        static const FSlateColorBrush B(FLinearColor(0.f, 0.f, 0.005f, 0.6f));
        return &B;
    }
    const FSlateBrush* BlackBrush()
    {
        static const FSlateColorBrush B(FLinearColor::Black);
        return &B;
    }
    const FSlateBrush* WhiteBrush()
    {
        static const FSlateColorBrush B(FLinearColor::White);
        return &B;
    }

    FButtonStyle MakeButton(const FLinearColor& Normal, const FLinearColor& Hover)
    {
        FButtonStyle S;
        S.SetNormal(FSlateRoundedBoxBrush(Normal, 9.f));
        S.SetHovered(FSlateRoundedBoxBrush(Hover, 9.f));
        S.SetPressed(FSlateRoundedBoxBrush(Hover * 0.7f, 9.f));
        S.SetDisabled(FSlateRoundedBoxBrush(FLinearColor(0.03f, 0.035f, 0.045f, 0.8f), 9.f));
        S.SetNormalPadding(FMargin(0));
        S.SetPressedPadding(FMargin(0, 1, 0, 0));
        return S;
    }

    const FButtonStyle* Plain()
    {
        static const FButtonStyle S = MakeButton(FLinearColor(0.045f, 0.06f, 0.1f), FLinearColor(0.09f, 0.13f, 0.22f));
        return &S;
    }
    const FButtonStyle* Primary()
    {
        static const FButtonStyle S = MakeButton(Accent * 0.85f, Accent);
        return &S;
    }
    const FButtonStyle* Right()
    {
        static const FButtonStyle S = MakeButton(Good, Good);
        return &S;
    }
    const FButtonStyle* Wrong()
    {
        static const FButtonStyle S = MakeButton(Bad, Bad);
        return &S;
    }

    /** Styl pro texty s <b>zvýrazněním</> z učiva. */
    const ISlateStyle& Rich(int32 Size)
    {
        static TMap<int32, TSharedPtr<FSlateStyleSet>> Sets;
        TSharedPtr<FSlateStyleSet>& S = Sets.FindOrAdd(Size);
        if (!S.IsValid())
        {
            S = MakeShared<FSlateStyleSet>(FName(*FString::Printf(TEXT("TVARich%d"), Size)));
            FTextBlockStyle Base = FCoreStyle::Get().GetWidgetStyle<FTextBlockStyle>("NormalText");
            Base.SetFont(Font(Size)).SetColorAndOpacity(Ink);
            FTextBlockStyle Bold = Base;
            Bold.SetFont(Font(Size, "Bold")).SetColorAndOpacity(Gold);
            S->Set("Default", Base);
            S->Set("b", Bold);
        }
        return *S;
    }
}

namespace
{
    FText T(const FString& S)
    {
        return FText::FromString(S);
    }

    /** Štětec s náhledem postavy; texturu drží naživu, dokud hra běží. */
    const FSlateBrush* Thumb(const FString& Path)
    {
        static TMap<FString, TSharedPtr<FSlateBrush>> Brushes;
        TSharedPtr<FSlateBrush>& B = Brushes.FindOrAdd(Path);
        if (!B.IsValid())
        {
            B = MakeShared<FSlateBrush>();
            UTexture2D* Tex = LoadObject<UTexture2D>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
            if (Tex)
            {
                Tex->AddToRoot();
                B->SetResourceObject(Tex);
                B->ImageSize = FVector2D(96, 128);
            }
            else
            {
                B->DrawAs = ESlateBrushDrawType::NoDrawType;
            }
        }
        return B.Get();
    }

    TSharedRef<STextBlock> Label(const FString& S, int32 Size = 18, const FLinearColor& Color = TVAStyle::Ink,
                                 const char* Face = "Regular", float Wrap = 0.f)
    {
        return SNew(STextBlock).Text(T(S)).Font(TVAStyle::Font(Size, Face)).ColorAndOpacity(Color)
            .WrapTextAt(Wrap).AutoWrapText(Wrap <= 0.f);
    }

    TSharedRef<STextBlock> Line(const FString& S, int32 Size = 18, const FLinearColor& Color = TVAStyle::Ink, const char* Face = "Regular")
    {
        return SNew(STextBlock).Text(T(S)).Font(TVAStyle::Font(Size, Face)).ColorAndOpacity(Color);
    }

    TSharedRef<SWidget> RichText(FString S, int32 Size)
    {
        S.ReplaceInline(TEXT("</b>"), TEXT("</>"));
        const ISlateStyle& Style = TVAStyle::Rich(Size);
        return SNew(SRichTextBlock)
            .Text(T(S))
            .DecoratorStyleSet(&Style)
            .TextStyle(&Style.GetWidgetStyle<FTextBlockStyle>("Default"))
            .LineHeightPercentage(1.15f)
            .AutoWrapText(true);
    }

    TSharedRef<SButton> Button(const FString& Text, TFunction<void()> Click, const FButtonStyle* Style = nullptr,
                               int32 Size = 18, bool bEnabled = true, float WrapAt = 0.f)
    {
        return SNew(SButton)
            .ButtonStyle(Style ? Style : TVAStyle::Plain())
            .ContentPadding(FMargin(18, 10))
            .HAlign(HAlign_Center)
            .IsFocusable(false)
            .IsEnabled(bEnabled)
            .OnClicked_Lambda([Click]()
            {
                Click();
                return FReply::Handled();
            })
            [
                // automatické zalamování v tlačítku láme text zbytečně, zalamuje se jen na zadanou šířku
                SNew(STextBlock).Text(T(Text)).Font(TVAStyle::Font(Size, "Bold")).ColorAndOpacity(TVAStyle::Ink)
                    .WrapTextAt(WrapAt)
            ];
    }

    TSharedRef<SBorder> Box(const TSharedRef<SWidget>& Inner, const FSlateBrush* Brush = nullptr, const FMargin& Pad = FMargin(22))
    {
        return SNew(SBorder).BorderImage(Brush ? Brush : TVAStyle::PanelBrush()).Padding(Pad)[Inner];
    }

    /** Okno uprostřed s nadpisem a tlačítkem zpět. */
    TSharedRef<SWidget> Window(const FString& Title, const TSharedRef<SWidget>& Body, TFunction<void()> Close,
                               float Width = 900.f, float Height = 860.f)
    {
        return SNew(SBorder).BorderImage(TVAStyle::ShadeBrush()).HAlign(HAlign_Center).VAlign(VAlign_Center)
        [
            SNew(SBox).WidthOverride(Width).MaxDesiredHeight(Height)
            [
                Box(SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 14)
                    [
                        SNew(SHorizontalBox)
                        + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[Label(Title, 30, TVAStyle::Ink, "Bold")]
                        + SHorizontalBox::Slot().AutoWidth()[Button(TEXT("Zpět (Esc)"), Close, nullptr, 15)]
                    ]
                    + SVerticalBox::Slot().FillHeight(1)[Body])
            ]
        ];
    }

    // ------------------------------------------------------------ mapa

    class STVAMap : public SLeafWidget
    {
    public:
        SLATE_BEGIN_ARGS(STVAMap) : _Owner(nullptr), _Mini(false), _Pick(false) {}
        SLATE_ARGUMENT(ATVAPlayerController*, Owner)
        SLATE_ARGUMENT(bool, Mini)
        SLATE_ARGUMENT(bool, Pick)
        SLATE_END_ARGS()

        void Construct(const FArguments& A)
        {
            PC = A._Owner;
            bMini = A._Mini;
            bPick = A._Pick;
            SetClipping(EWidgetClipping::ClipToBounds);
        }

        virtual FVector2D ComputeDesiredSize(float) const override
        {
            return bMini ? FVector2D(300, 300) : FVector2D(1000, 800);
        }

        /** Střed pohledu (cm) a měřítko (jednotky widgetu na cm). */
        void View(const FVector2D& Size, FVector2D& Center, double& Scale) const
        {
            const FTVACityMeta& M = PC->Game()->City;
            const double Full = FMath::Min(Size.X, Size.Y) / FMath::Max(1.0, M.FarSize * 100.0);
            if (bMini)
            {
                Center = FVector2D(PC->PlayerPos());
                Scale = Size.X / (PC->IsDriving() || PC->IsRiding() ? 45000.0 : 26000.0);
            }
            else if (bPick)
            {
                FBox2D B(ForceInit);
                for (const FTVADistrict& D : M.Districts)
                {
                    for (const auto& R : D.Rings) { for (const FVector2D& P : R) { B += P; } }
                }
                Center = B.GetCenter();
                Scale = 0.97 * FMath::Min(Size.X / B.GetSize().X, Size.Y / B.GetSize().Y);
            }
            else
            {
                Center = PC->MapCenter;
                Scale = Full * PC->MapZoom;
            }
        }

        const FSlateBrush* Brush(UTexture2D* Tex, const FBox2f& UV) const
        {
            static FSlateBrush B;
            B = FSlateBrush();
            B.SetResourceObject(Tex);
            B.ImageSize = FVector2D(Tex->GetSizeX(), Tex->GetSizeY());
            B.DrawAs = ESlateBrushDrawType::Image;
            B.SetUVRegion(UV);
            return &B;
        }

        virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& Cull, FSlateWindowElementList& Out,
                              int32 Layer, const FWidgetStyle& Style, bool bParentEnabled) const override
        {
            if (!PC || !PC->GetCity())
            {
                return Layer;
            }
            const FVector2D Size = G.GetLocalSize();
            FVector2D Center;
            double Scale;
            View(Size, Center, Scale);
            auto Px = [&](const FVector2D& W) { return (W - Center) * Scale + Size * 0.5; };
            auto Rect = [&](const FVector2D& At, const FVector2D& Dim, const FSlateBrush* B, const FLinearColor& C, int32 L)
            {
                FSlateDrawElement::MakeBox(Out, L, G.ToPaintGeometry(At, Dim), B, ESlateDrawEffect::None, C);
            };
            auto Dot = [&](const FVector2D& At, float R, const FLinearColor& C, int32 L)
            {
                static const FSlateRoundedBoxBrush Round(FLinearColor::White); // bez poloměru = kruh
                Rect(At - FVector2D(R, R), FVector2D(2 * R, 2 * R), &Round, C, L);
            };
            auto Text = [&](const FVector2D& At, const FString& S, int32 FontSize, const FLinearColor& C, int32 L)
            {
                const FSlateFontInfo F = TVAStyle::Font(FontSize, "Bold");
                const FVector2D Sz = FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(S, F);
                FSlateDrawElement::MakeText(Out, L, G.ToPaintGeometry(At - Sz * 0.5 + FVector2D(1, 1), Sz), S, F, ESlateDrawEffect::None, FLinearColor(0, 0, 0, 0.9f));
                FSlateDrawElement::MakeText(Out, L + 1, G.ToPaintGeometry(At - Sz * 0.5, Sz), S, F, ESlateDrawEffect::None, C);
            };

            Rect(FVector2D::ZeroVector, Size, TVAStyle::WhiteBrush(), FLinearColor(0.02f, 0.035f, 0.03f), Layer);
            const FTVACityMeta& M = PC->Game()->City;
            ATVACity* City = PC->GetCity();
            if (UTexture2D* Far = City->GetFarTexture())
            {
                const FVector2D A = Px(M.FarOrigin * 100.0);
                const FVector2D Dim(M.FarSize * 100.0 * Scale, M.FarSize * 100.0 * Scale);
                Rect(A, Dim, Brush(Far, FBox2f(FVector2f(0, 0), FVector2f(1, 1))), bPick ? FLinearColor(0.35f, 0.35f, 0.4f) : FLinearColor::White, Layer + 1);
            }
            // podrobné dlaždice kolem hráče
            const double TileCm = M.TileSize * 100.0;
            if (!bPick && TileCm * Scale > 60.0)
            {
                const float E = M.TexMargin / (M.TileSize + 2 * M.TexMargin);
                const FIntPoint A = City->KeyAt(Center - Size * 0.5 / Scale), B = City->KeyAt(Center + Size * 0.5 / Scale);
                for (int32 Y = A.Y; Y <= FMath::Min(B.Y, A.Y + 8); ++Y)
                {
                    for (int32 X = A.X; X <= FMath::Min(B.X, A.X + 8); ++X)
                    {
                        if (UTexture2D* Tex = City->GetTileTexture(FIntPoint(X, Y)))
                        {
                            const FSlateBrush* Br = Brush(Tex, FBox2f(FVector2f(E, E), FVector2f(1 - E, 1 - E)));
                            Rect(Px(FVector2D(X * TileCm, Y * TileCm)), FVector2D(TileCm * Scale + 0.6, TileCm * Scale + 0.6), Br,
                                 FLinearColor::White, Layer + 2);
                        }
                    }
                }
            }
            // hranice městských částí
            if (!bMini)
            {
                const FTVAChapter* Cur = PC->Chapter();
                for (int32 I = 0; I < M.Districts.Num(); ++I)
                {
                    const FTVADistrict& D = M.Districts[I];
                    FLinearColor Col(1, 1, 1, 0.45f);
                    float Width = 1.f;
                    if (bPick)
                    {
                        const int32 Ch = PC->Game()->Chapters.IndexOfByPredicate([&](const FTVAChapter& C) { return C.District == D.Name; });
                        if (Ch >= 0 && PC->Game()->Chapters[Ch].bReady)
                        {
                            Col = TVAStyle::Gold;
                            Width = 2.5f;
                        }
                        if (I == Hover)
                        {
                            Col = TVAStyle::Accent;
                            Width = 4.f;
                        }
                    }
                    else if (Cur && Cur->District == D.Name)
                    {
                        Col = TVAStyle::Gold;
                        Width = 3.f;
                    }
                    for (const auto& Ring : D.Rings)
                    {
                        TArray<FVector2D> Pts;
                        for (const FVector2D& P : Ring) { Pts.Add(Px(P)); }
                        if (Pts.Num() > 2)
                        {
                            Pts.Add(FVector2D(Pts[0]));
                            FSlateDrawElement::MakeLines(Out, Layer + 3, G.ToPaintGeometry(), Pts, ESlateDrawEffect::None, Col, true, Width);
                        }
                    }
                    if (bPick || PC->MapZoom < 5.f)
                    {
                        const int32 Ch = PC->Game()->Chapters.IndexOfByPredicate([&](const FTVAChapter& C) { return C.District == D.Name; });
                        const bool bReady = Ch >= 0 && PC->Game()->Chapters[Ch].bReady;
                        Text(Px(D.Center), D.Short, bPick && bReady ? 12 : 10, bReady ? TVAStyle::Gold : TVAStyle::Ink, Layer + 4);
                    }
                }
            }
            if (bPick)
            {
                return Layer + 6;
            }
            const FBox2D Seen(Center - Size * 0.5 / Scale, Center + Size * 0.5 / Scale);
            auto Line = [&](const TArray<FVector2D>& Pts, const FLinearColor& C, float Width, int32 L)
            {
                FSlateDrawElement::MakeLines(Out, L, G.ToPaintGeometry(), Pts, ESlateDrawEffect::None, C, true, Width);
            };
            // cesty: čím širší pohled, tím jen hlavnější
            if (PC->Roads.Loaded())
            {
                const double Span = Size.X / Scale / 100.0; // šířka pohledu v metrech
                const int32 MinClass = bMini ? 1 : Span > 7000 ? 3 : Span > 2500 ? 2 : 1;
                TArray<int32> Ways;
                PC->Roads.Query(Seen, MinClass, Ways);
                TArray<FVector2D> Pts;
                for (int32 Pass = 0; Pass < 2; ++Pass)
                {
                    for (int32 I : Ways)
                    {
                        const FTVARoads::FWay& W = PC->Roads.GetWays()[I];
                        Pts.Reset();
                        for (int32 N : W.Nodes)
                        {
                            const FVector2D P = Px(PC->Roads.Node(N));
                            if (!Pts.Num() || FVector2D::DistSquared(P, Pts.Last()) > 4.0)
                            {
                                Pts.Add(P);
                            }
                        }
                        if (Pts.Num() < 2)
                        {
                            continue;
                        }
                        const float Width = W.Class >= 3 ? 4.5f : W.Class == 2 ? 3.f : 1.8f;
                        if (Pass == 0)
                        {
                            Line(Pts, FLinearColor(0.f, 0.f, 0.f, 0.85f), Width + 2.f, Layer + 3);
                        }
                        else
                        {
                            Line(Pts, W.Class >= 3 ? FLinearColor(1.f, 0.62f, 0.12f) : W.Class == 2 ? FLinearColor(0.85f, 0.85f, 0.8f)
                                                                                                     : FLinearColor(0.5f, 0.5f, 0.48f),
                                 Width, Layer + 4);
                        }
                    }
                }
            }
            // trasa k cíli
            if (PC->NavRoute.Num() > 1)
            {
                TArray<FVector2D> Pts;
                for (const FVector2D& P : PC->NavRoute)
                {
                    Pts.Add(Px(P));
                }
                Line(Pts, FLinearColor(0.f, 0.02f, 0.08f), bMini ? 9.f : 10.f, Layer + 5);
                Line(Pts, FLinearColor(0.02f, 0.55f, 1.f), bMini ? 5.f : 6.f, Layer + 6);
            }
            // parkoviště: bílé P v modrém čtverečku
            if (PC->Roads.Loaded() && (bMini || PC->MapZoom >= 5.f))
            {
                for (const FVector2D& Lot : PC->Roads.GetParking())
                {
                    if (!Seen.IsInside(Lot))
                    {
                        continue;
                    }
                    const FVector2D P = Px(Lot);
                    Rect(P - FVector2D(9, 9), FVector2D(18, 18), TVAStyle::WhiteBrush(), FLinearColor::White, Layer + 7);
                    Rect(P - FVector2D(8, 8), FVector2D(16, 16), TVAStyle::WhiteBrush(), FLinearColor(0.f, 0.09f, 0.55f), Layer + 8);
                    Text(P, TEXT("P"), 10, FLinearColor::White, Layer + 9);
                }
            }
            // zastávky
            if (ATVATransit* Tr = PC->GetTransit())
            {
                if (bMini || PC->MapZoom >= 8.f)
                {
                    for (const FTVAStop& S : Tr->GetStops())
                    {
                        const FVector2D P = Px(S.Pos);
                        if (P.X > 0 && P.Y > 0 && P.X < Size.X && P.Y < Size.Y)
                        {
                            Dot(P, 6.f, FLinearColor::White, Layer + 7);
                            Dot(P, 4.f, FLinearColor(0.1f, 0.35f, 0.9f), Layer + 8);
                            if (!bMini && PC->MapZoom >= 16.f) { Text(P + FVector2D(0, 14), S.Name, 9, TVAStyle::Ink, Layer + 8); }
                        }
                    }
                }
            }
            FVector Spot;
            if (PC->MissionSpot(Spot))
            {
                FVector2D P = Px(FVector2D(Spot));
                if (bMini)
                {
                    P = FVector2D(FMath::Clamp(P.X, 12.0, Size.X - 12.0), FMath::Clamp(P.Y, 12.0, Size.Y - 12.0));
                }
                Dot(P, 11.f, FLinearColor::Black, Layer + 8);
                Dot(P, 8.5f, TVAStyle::Accent, Layer + 9);
                Text(P, TEXT("!"), 11, FLinearColor::White, Layer + 10);
            }
            if (PC->bHasTarget)
            {
                FVector2D P = Px(PC->Target);
                if (bMini)
                {
                    P = FVector2D(FMath::Clamp(P.X, 12.0, Size.X - 12.0), FMath::Clamp(P.Y, 12.0, Size.Y - 12.0));
                }
                Dot(P, 10.f, FLinearColor::White, Layer + 9);
                Dot(P, 7.f, TVAStyle::Good, Layer + 10);
            }
            // hráč
            const FVector2D Me = Px(FVector2D(PC->PlayerPos()));
            const float Yaw = FMath::DegreesToRadians(PC->PlayerYaw());
            const FVector2D F(FMath::Cos(Yaw), FMath::Sin(Yaw)), R(-F.Y, F.X);
            TArray<FVector2D> Arrow = {Me + F * 15.0, Me - F * 9.0 + R * 9.0, Me - F * 4.0, Me - F * 9.0 - R * 9.0, Me + F * 15.0};
            FSlateDrawElement::MakeLines(Out, Layer + 11, G.ToPaintGeometry(), Arrow, ESlateDrawEffect::None, FLinearColor::Black, true, 7.f);
            FSlateDrawElement::MakeLines(Out, Layer + 12, G.ToPaintGeometry(), Arrow, ESlateDrawEffect::None, FLinearColor::White, true, 3.f);
            Text(FVector2D(Size.X * 0.5, 14), TEXT("S"), 12, TVAStyle::Ink, Layer + 13);
            if (!bMini)
            {
                // měřítko
                double Meters = 100;
                while (Meters * 100 * Scale < 90) { Meters *= 2; }
                const float W = Meters * 100 * Scale;
                Rect(FVector2D(20, Size.Y - 26), FVector2D(W, 4), TVAStyle::WhiteBrush(), FLinearColor::White, Layer + 13);
                Text(FVector2D(20 + W * 0.5, Size.Y - 40),
                     Meters >= 1000 ? FString::Printf(TEXT("%.1f km"), Meters / 1000) : FString::Printf(TEXT("%.0f m"), Meters),
                     11, TVAStyle::Ink, Layer + 13);
            }
            return Layer + 15;
        }

        FVector2D ToWorld(const FGeometry& G, const FPointerEvent& E) const
        {
            const FVector2D Size = G.GetLocalSize();
            FVector2D Center;
            double Scale;
            View(Size, Center, Scale);
            return Center + (G.AbsoluteToLocal(E.GetScreenSpacePosition()) - Size * 0.5) / Scale;
        }

        virtual FReply OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E) override
        {
            if (bMini)
            {
                return FReply::Unhandled();
            }
            Down = E.GetScreenSpacePosition();
            Last = Down;
            bDown = true;
            return FReply::Handled().CaptureMouse(SharedThis(this));
        }

        virtual FReply OnMouseMove(const FGeometry& G, const FPointerEvent& E) override
        {
            if (bPick)
            {
                const FVector2D W = ToWorld(G, E);
                Hover = PC->Game()->City.Districts.IndexOfByPredicate([&](const FTVADistrict& D) { return D.Contains(W); });
            }
            else if (bDown && !bMini)
            {
                const FVector2D Size = G.GetLocalSize();
                FVector2D Center;
                double Scale;
                View(Size, Center, Scale);
                PC->MapCenter -= (G.AbsoluteToLocal(E.GetScreenSpacePosition()) - G.AbsoluteToLocal(Last)) / Scale;
                Last = E.GetScreenSpacePosition();
            }
            return FReply::Unhandled();
        }

        virtual FReply OnMouseButtonUp(const FGeometry& G, const FPointerEvent& E) override
        {
            if (!bDown)
            {
                return FReply::Unhandled();
            }
            bDown = false;
            FReply Reply = FReply::Handled().ReleaseMouseCapture();
            if (FVector2D::Distance(E.GetScreenSpacePosition(), Down) < 6.0)
            {
                const FVector2D W = ToWorld(G, E);
                if (bPick)
                {
                    const FTVADistrict* D = PC->Game()->City.DistrictAt(W);
                    if (D)
                    {
                        const int32 Ch = PC->Game()->Chapters.IndexOfByPredicate([&](const FTVAChapter& C) { return C.District == D->Name; });
                        if (Ch >= 0)
                        {
                            PC->StartChapter(Ch);
                        }
                    }
                }
                else
                {
                    FVector2D Center;
                    double Scale;
                    View(G.GetLocalSize(), Center, Scale);
                    PC->SetTargetAt(W, 16.0 / Scale);
                }
            }
            return Reply;
        }

        virtual FReply OnMouseWheel(const FGeometry& G, const FPointerEvent& E) override
        {
            if (bMini || bPick)
            {
                return FReply::Unhandled();
            }
            PC->MapZoom = FMath::Clamp(PC->MapZoom * (E.GetWheelDelta() > 0 ? 1.3f : 1.f / 1.3f), 1.f, 40.f);
            return FReply::Handled();
        }

    private:
        ATVAPlayerController* PC = nullptr;
        bool bMini = false;
        bool bPick = false;
        bool bDown = false;
        int32 Hover = -1;
        FVector2D Down = FVector2D::ZeroVector;
        FVector2D Last = FVector2D::ZeroVector;
    };

    /** Značka zákazníka nad postavou ve 3D světě. */
    class STVAMarker : public SLeafWidget
    {
    public:
        SLATE_BEGIN_ARGS(STVAMarker) : _Owner(nullptr) {}
        SLATE_ARGUMENT(ATVAPlayerController*, Owner)
        SLATE_END_ARGS()

        void Construct(const FArguments& A) { PC = A._Owner; }
        virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(10, 10); }

        virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& Cull, FSlateWindowElementList& Out,
                              int32 Layer, const FWidgetStyle& Style, bool bParentEnabled) const override
        {
            FVector Spot;
            if (!PC || !PC->MissionSpot(Spot))
            {
                return Layer;
            }
            FVector2D Screen;
            const bool bFront = PC->ProjectWorldLocationToScreen(Spot + FVector(0, 0, 240), Screen, true);
            int32 VX = 0, VY = 0;
            PC->GetViewportSize(VX, VY);
            const FVector2D Size = G.GetLocalSize();
            if (!bFront || VX <= 0)
            {
                return Layer;
            }
            FVector2D P(Screen.X / VX * Size.X, Screen.Y / VY * Size.Y);
            P.X = FMath::Clamp(P.X, 40.0, Size.X - 40.0);
            P.Y = FMath::Clamp(P.Y, 160.0, Size.Y - 200.0);
            static const FSlateRoundedBoxBrush Round(FLinearColor::White); // bez poloměru = kruh
            auto Dot = [&](float R, const FLinearColor& C, int32 L)
            {
                FSlateDrawElement::MakeBox(Out, L, G.ToPaintGeometry(P - FVector2D(R, R), FVector2D(2 * R, 2 * R)), &Round, ESlateDrawEffect::None, C);
            };
            Dot(21, FLinearColor::White, Layer);
            Dot(17, TVAStyle::Accent, Layer + 1);
            const FSlateFontInfo F = TVAStyle::Font(20, "Bold");
            FSlateDrawElement::MakeText(Out, Layer + 2, G.ToPaintGeometry(P - FVector2D(4, 17), FVector2D(20, 34)), TEXT("!"), F, ESlateDrawEffect::None, FLinearColor::White);
            const FString Dist = FString::Printf(TEXT("%d m"), (int32)(FVector::Dist2D(PC->PlayerPos(), Spot) / 100));
            const FSlateFontInfo F2 = TVAStyle::Font(13, "Bold");
            const FVector2D Sz = FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(Dist, F2);
            FSlateDrawElement::MakeText(Out, Layer + 2, G.ToPaintGeometry(P + FVector2D(-Sz.X * 0.5 + 1, 25), Sz), Dist, F2, ESlateDrawEffect::None, FLinearColor::Black);
            FSlateDrawElement::MakeText(Out, Layer + 3, G.ToPaintGeometry(P + FVector2D(-Sz.X * 0.5, 24), Sz), Dist, F2, ESlateDrawEffect::None, FLinearColor::White);
            return Layer + 4;
        }

    private:
        ATVAPlayerController* PC = nullptr;
    };
}

// ---------------------------------------------------------------- kořen

void STVARoot::Construct(const FArguments& Args)
{
    PC = Args._Owner;
    ChildSlot
    [
        SNew(SDPIScaler)
        .DPIScale(TAttribute<float>::Create([]()
        {
            FVector2D V(1920, 1080);
            if (GEngine && GEngine->GameViewport)
            {
                GEngine->GameViewport->GetViewportSize(V);
            }
            return FMath::Clamp(FMath::Min(V.Y / 1080.f, V.X / 1800.f), 0.55f, 2.5f);
        }))
        [
            SNew(SOverlay)
            + SOverlay::Slot()[Hud()]
            + SOverlay::Slot()[SAssignNew(Content, SBox)]
            + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(0, 120, 0, 0)
            [
                SNew(SBox).MaxDesiredWidth(900)
                .Visibility_Lambda([this]() { return PC->ToastLeft > 0.f && PC->Screen != ETVAScreen::Video ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
                [
                    SNew(SBorder).BorderImage(TVAStyle::CardBrush()).Padding(FMargin(20, 12))
                    [
                        SNew(STextBlock).Text_Lambda([this]() { return T(PC->ToastText); })
                            .Font(TVAStyle::Font(19, "Bold")).ColorAndOpacity(TVAStyle::Gold).WrapTextAt(940.f)
                            .Justification(ETextJustify::Center)
                    ]
                ]
            ]
        ]
    ];
}

void STVARoot::Refresh()
{
    TSharedRef<SWidget> W = SNullWidget::NullWidget;
    switch (PC->Screen)
    {
    case ETVAScreen::Menu: W = Menu(); break;
    case ETVAScreen::Chapters: W = Chapters(); break;
    case ETVAScreen::Shop: W = Shop(); break;
    case ETVAScreen::Settings: W = Settings(); break;
    case ETVAScreen::Results: W = Results(); break;
    case ETVAScreen::Sources: W = Sources(); break;
    case ETVAScreen::Help: W = Help(); break;
    case ETVAScreen::Pause: W = Pause(); break;
    case ETVAScreen::Map: W = Map(); break;
    case ETVAScreen::Notebook: W = Notebook(); break;
    case ETVAScreen::Dialog: W = Dialog(); break;
    case ETVAScreen::Quiz: W = Quiz(); break;
    case ETVAScreen::Video: W = Video(); break;
    case ETVAScreen::Loading: W = Loading(); break;
    default: break;
    }
    Content->SetContent(W);
}

TSharedRef<SWidget> STVARoot::Hud()
{
    // dopravní značka „nejvyšší dovolená rychlost“
    static const FSlateRoundedBoxBrush SignBrush(FLinearColor::White, 46.f, FLinearColor(0.62f, 0.015f, 0.01f), 10.f);
    auto Shown = [this](TFunction<bool()> Extra)
    {
        return TAttribute<EVisibility>::Create([this, Extra]()
        {
            return PC->Screen == ETVAScreen::Play && Extra() ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
        });
    };
    auto Always = []() { return true; };
    auto Dyn = [](TFunction<FString()> F, int32 Size, const FLinearColor& Color, const char* Face)
    {
        return SNew(STextBlock).Text_Lambda([F]() { return T(F()); }).Font(TVAStyle::Font(Size, Face)).ColorAndOpacity(Color)
            .ShadowOffset(FVector2D(1, 1)).ShadowColorAndOpacity(FLinearColor(0, 0, 0, 0.8f));
    };

    return SNew(SOverlay).Visibility(EVisibility::SelfHitTestInvisible)
        + SOverlay::Slot()
        [
            SNew(SBox).Visibility(Shown(Always))[SNew(STVAMarker).Owner(PC)]
        ]
        + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(24)
        [
            SNew(SBorder).BorderImage(TVAStyle::PanelBrush()).Padding(FMargin(18, 12))
            .Visibility(Shown([this]() { return !PC->Objective.IsEmpty(); }))
            [Dyn([this]() { return PC->Objective; }, 17, TVAStyle::Ink, "Bold")]
        ]
        + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(24)
        [
            SNew(SBorder).BorderImage(TVAStyle::PanelBrush()).Padding(FMargin(18, 10)).Visibility(Shown(Always))
            [
                Dyn([this]() { return FString::Printf(TEXT("%d Kč   ·   %s"), PC->Game()->Save->Coins, *PC->ClockText()); }, 20, TVAStyle::Gold, "Bold")
            ]
        ]
        + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(24)
        [
            SNew(SVerticalBox).Visibility(Shown(Always))
            + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
            [Dyn([this]() { return PC->Place; }, 16, TVAStyle::Ink, "Bold")]
            + SVerticalBox::Slot().AutoHeight()
            [
                SNew(SBorder).BorderImage(TVAStyle::PanelBrush()).Padding(5)
                [SNew(SBox).WidthOverride(290).HeightOverride(290)[SNew(STVAMap).Owner(PC).Mini(true)]]
            ]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 0)
            [Dyn([this]()
            {
                const FString Way = PC->NavText();
                return (Way.IsEmpty() ? FString() : TEXT("➤ ") + Way + TEXT("   ·   ")) + TEXT("M mapa");
            }, 15, TVAStyle::Gold, "Bold")]
        ]
        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 112)
        [
            SNew(SHorizontalBox).Visibility(Shown([this]() { return PC->DrivingCar(); }))
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 18, 0)
            [
                SNew(SBorder).BorderImage(TVAStyle::PanelBrush()).Padding(FMargin(18, 8))
                [
                    SNew(STextBlock)
                    .Text_Lambda([this]() { return T(FString::Printf(TEXT("%.0f km/h"), PC->CarKmh())); })
                    .Font(TVAStyle::Font(30, "Bold"))
                    .ColorAndOpacity_Lambda([this]()
                    {
                        return FSlateColor(PC->SpeedLimit > 0 && PC->CarKmh() > PC->SpeedLimit + 3.f ? FLinearColor(1.f, 0.16f, 0.1f) : FLinearColor(TVAStyle::Ink));
                    })
                ]
            ]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
            [
                SNew(SBox).WidthOverride(92).HeightOverride(92)
                .Visibility_Lambda([this]() { return PC->SpeedLimit > 0 ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
                [
                    SNew(SBorder).BorderImage(&SignBrush).HAlign(HAlign_Center).VAlign(VAlign_Center)
                    [
                        SNew(STextBlock).Text_Lambda([this]() { return T(FString::FromInt(PC->SpeedLimit)); })
                        .Font(TVAStyle::Font(30, "Bold")).ColorAndOpacity(FLinearColor::Black)
                    ]
                ]
            ]
        ]
        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 40)
        [
            SNew(SBorder).BorderImage(TVAStyle::CardBrush()).Padding(FMargin(22, 12))
            .Visibility(Shown([this]() { return !PC->Prompt.IsEmpty(); }))
            [Dyn([this]() { return PC->Prompt; }, 20, TVAStyle::Ink, "Bold")]
        ]
        + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(24)
        [
            SNew(SBorder).BorderImage(TVAStyle::PanelBrush()).Padding(FMargin(16, 12))
            .Visibility(Shown([this]() { return !PC->DepartureText.IsEmpty(); }))
            [Dyn([this]() { return PC->DepartureText; }, 14, TVAStyle::Ink, "Regular")]
        ];
}

TSharedRef<SWidget> STVARoot::Loading()
{
    static const FSlateColorBrush Dark(FLinearColor(0.008f, 0.01f, 0.016f, 1.f));
    const FTVAChapter* C = PC->Chapter();
    if (PC->bLoadFilm)
    {
        TSharedRef<SHorizontalBox> Buttons = SNew(SHorizontalBox);
        if (PC->bIntroFilm)
        {
            Buttons->AddSlot().AutoWidth().Padding(0, 0, 12, 0)[Button(TEXT("Přeskočit (Esc)"), [this]() { PC->SkipIntroFilm(); }, nullptr, 16)];
        }
        return SNew(SOverlay)
            + SOverlay::Slot()[Film()]
            + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(30, 30, 30, 40)[Buttons]
            + SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Bottom)
            [
                SNew(SBox).HeightOverride(8)
                [
                    SNew(SProgressBar).Percent_Lambda([this]() { return TOptional<float>(PC->LoadingShown); })
                    .FillColorAndOpacity(TVAStyle::Gold)
                ]
            ];
    }
    return SNew(SBorder).BorderImage(&Dark).HAlign(HAlign_Center).VAlign(VAlign_Center)
    [
        SNew(SBox).WidthOverride(760)
        [
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[Line(TEXT("TECHNIK V AKCI"), 40, TVAStyle::Ink, "Bold")]
            + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 8, 0, 34)
            [Label(C ? C->District + TEXT(" · ") + C->Name : FString(), 20, TVAStyle::Gold)]
            + SVerticalBox::Slot().AutoHeight()
            [
                SNew(SBox).HeightOverride(14)
                [
                    SNew(SProgressBar).Percent_Lambda([this]() { return TOptional<float>(PC->LoadingShown); })
                    .FillColorAndOpacity(TVAStyle::Gold)
                ]
            ]
            + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 18, 0, 0)
            [Label(TEXT("Načítám městskou část, chvilku to potrvá…"), 16, TVAStyle::Ink)]
        ]
    ];
}

TSharedRef<SWidget> STVARoot::Menu()
{
    UTVAGameInstance* GI = PC->Game();
    TSharedRef<SVerticalBox> List = SNew(SVerticalBox);
    auto Add = [&](const FString& Text, TFunction<void()> Click, const FButtonStyle* Style = nullptr)
    {
        List->AddSlot().AutoHeight().Padding(0, 5)[Button(Text, Click, Style, 21)];
    };
    List->AddSlot().AutoHeight()[Line(TEXT("TECHNIK V AKCI"), 46, TVAStyle::Ink, "Bold")];
    List->AddSlot().AutoHeight().Padding(0, 0, 0, 22)[Label(TEXT("Elektro a počítačové sítě v ulicích Brna"), 18, TVAStyle::Gold)];

    // pokračovat v první rozpracované kapitole
    int32 Continue = INDEX_NONE;
    for (int32 I = 0; I < GI->Chapters.Num(); ++I)
    {
        const FTVAProgress* P = GI->Save->Chapters.Find(GI->Chapters[I].Id);
        if (GI->Chapters[I].bReady && P && P->bIntroSeen && !P->bFinished)
        {
            Continue = I;
            break;
        }
    }
    if (Continue != INDEX_NONE)
    {
        Add(TEXT("Pokračovat: ") + GI->Chapters[Continue].Name, [this, Continue]() { PC->StartChapter(Continue); }, TVAStyle::Primary());
    }
    else if (GI->Chapters.Num())
    {
        Add(TEXT("Začít hrát"), [this]() { PC->StartChapter(0); }, TVAStyle::Primary());
    }
    Add(TEXT("Kapitoly – mapa Brna"), [this]() { PC->Show(ETVAScreen::Chapters); });
    Add(TEXT("Obchod s postavami"), [this]() { PC->Show(ETVAScreen::Shop); });
    Add(TEXT("Výsledky"), [this]() { PC->Show(ETVAScreen::Results); });
    Add(TEXT("Nastavení"), [this]() { PC->Show(ETVAScreen::Settings); });
    Add(TEXT("O hře"), [this]() { PC->Show(ETVAScreen::Sources); });
    if (ATVAPlayerController::HasFilm(TEXT("uvod")))
    {
        Add(TEXT("Úvodní scéna"), [this]() { PC->ShowIntroFilm(); });
    }
    Add(TEXT("Konec"), [this]() { UKismetSystemLibrary::QuitGame(PC, PC, EQuitPreference::Quit, false); });

    List->AddSlot().AutoHeight().Padding(0, 16, 0, 0)
    [Label(TEXT("Učivo je před použitím ve výuce potřeba nechat zkontrolovat učitelem."), 13, TVAStyle::Dim)];

    return SNew(SOverlay)
        + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Center).Padding(70, 0, 0, 0)
        [SNew(SBox).WidthOverride(560)[Box(List, nullptr, FMargin(34))]];
}

TSharedRef<SWidget> STVARoot::Chapters()
{
    UTVAGameInstance* GI = PC->Game();
    TSharedRef<SScrollBox> List = SNew(SScrollBox);
    for (int32 I = 0; I < GI->Chapters.Num(); ++I)
    {
        const FTVAChapter& C = GI->Chapters[I];
        const int32 Done = GI->DoneCount(C);
        const FString State = !C.bReady ? FString(TEXT("učivo se připravuje"))
            : Done >= C.Missions.Num() ? FString(TEXT("dokončeno ✓"))
            : FString::Printf(TEXT("%d z %d zakázek"), Done, C.Missions.Num());
        List->AddSlot().Padding(0, 4, 8, 4)
        [
            Box(SNew(SHorizontalBox)
                + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
                [
                    SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight()[Label(FString::Printf(TEXT("%d. %s"), C.Order, *C.District), 13, TVAStyle::Dim)]
                    + SVerticalBox::Slot().AutoHeight()[Label(C.bReady ? C.Topic : C.Name, 18, C.bReady ? TVAStyle::Ink : TVAStyle::Dim, "Bold")]
                    + SVerticalBox::Slot().AutoHeight()[Label(State, 13, C.bReady ? TVAStyle::Gold : TVAStyle::Dim)]
                ]
                + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(10, 0, 0, 0)
                [
                    Button(C.bReady ? TEXT("Hrát") : TEXT("Prozkoumat"), [this, I]() { PC->StartChapter(I); },
                           C.bReady ? TVAStyle::Primary() : nullptr, 15)
                ], TVAStyle::CardBrush(), FMargin(16, 10))
        ];
    }
    return Window(TEXT("Kapitoly – každá městská část Brna je jedna"),
        SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.1f).Padding(0, 0, 16, 0)
        [
            SNew(SVerticalBox)
            + SVerticalBox::Slot().FillHeight(1)[SNew(STVAMap).Owner(PC).Pick(true)]
            + SVerticalBox::Slot().AutoHeight().Padding(0, 8)
            [Label(TEXT("Klikni na městskou část. Oranžově orámované mají hotové učivo.\nUčivo připravila AI; před použitím ve výuce ho musí zkontrolovat učitel."), 14, TVAStyle::Dim)]
        ]
        + SHorizontalBox::Slot().FillWidth(1)[List],
        [this]() { PC->Show(ETVAScreen::Menu); }, 1640, 940);
}

TSharedRef<SWidget> STVARoot::Shop()
{
    UTVAGameInstance* GI = PC->Game();
    TSharedRef<SScrollBox> List = SNew(SScrollBox);
    for (const FTVASkin& S : GI->Skins)
    {
        const bool bOwned = GI->Owns(S);
        const bool bWorn = GI->Save->Skin == S.Id;
        const FString Id = S.Id;
        const FString Action = bWorn ? FString(TEXT("Oblečeno ✓")) : bOwned ? FString(TEXT("Obléct"))
                                     : FString::Printf(TEXT("Koupit za %d Kč"), S.Price);
        const bool bCan = !bWorn && (bOwned || GI->Save->Coins >= S.Price);
        TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 16, 0)
        [
            SNew(SBox).WidthOverride(96).HeightOverride(128)[SNew(SImage).Image(Thumb(S.ThumbPath))]
        ];
        Row->AddSlot().FillWidth(1).VAlign(VAlign_Center)
        [
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()[Label(S.Name, 22, TVAStyle::Ink, "Bold")]
            + SVerticalBox::Slot().AutoHeight()[Label(S.Description, 14, TVAStyle::Dim)]
        ];
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center)
        [
            SNew(SBox).WidthOverride(240)
            [
                Button(Action, [this, Id]()
                {
                    UTVAGameInstance* G = PC->Game();
                    if (const FTVASkin* Sk = G->FindSkin(Id))
                    {
                        if (G->Owns(*Sk) || G->Buy(*Sk))
                        {
                            G->Save->Skin = Id;
                            G->Write();
                            PC->ApplySkin();
                        }
                    }
                    Refresh();
                }, bOwned ? nullptr : TVAStyle::Primary(), 16, bCan)
            ]
        ];
        List->AddSlot().Padding(0, 5)[Box(Row, TVAStyle::CardBrush(), FMargin(16, 12))];
    }
    return Window(FString::Printf(TEXT("Obchod s postavami – máš %d Kč"), GI->Save->Coins),
        SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
        [Label(TEXT("Herní koruny získáváš za splněné zakázky. Za skutečné peníze se nic nekupuje."), 15, TVAStyle::Dim)]
        + SVerticalBox::Slot().FillHeight(1)[List],
        [this]() { PC->Back(); }, 900, 880);
}

TSharedRef<SWidget> STVARoot::Settings()
{
    UTVAGameInstance* GI = PC->Game();
    UTVASave* S = GI->Save;
    TSharedRef<SVerticalBox> V = SNew(SVerticalBox);
    auto Row = [&](const FString& Name, const TSharedRef<SWidget>& W)
    {
        V->AddSlot().AutoHeight().Padding(0, 8)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(0.45f).VAlign(VAlign_Center)[Label(Name, 18)]
            + SHorizontalBox::Slot().FillWidth(0.55f).VAlign(VAlign_Center)[W]
        ];
    };
    Row(TEXT("Hlasitost hlasů a videí"), SNew(SSlider).Value(S->Volume).IsFocusable(false)
        .OnValueChanged_Lambda([S](float X) { S->Volume = X; }));
    Row(TEXT("Citlivost myši"), SNew(SSlider).Value((S->Sensitivity - 0.2f) / 2.3f).IsFocusable(false)
        .OnValueChanged_Lambda([S](float X) { S->Sensitivity = 0.2f + X * 2.3f; }));
    TSharedRef<SHorizontalBox> Q = SNew(SHorizontalBox);
    const TCHAR* Names[] = {TEXT("Nízká"), TEXT("Střední"), TEXT("Vysoká")};
    for (int32 I = 0; I < 3; ++I)
    {
        Q->AddSlot().FillWidth(1).Padding(3, 0)
        [Button(Names[I], [this, S, I]() { S->Quality = I; PC->ApplySettings(); Refresh(); }, S->Quality == I ? TVAStyle::Primary() : nullptr, 15)];
    }
    Row(TEXT("Kvalita obrazu"), Q);
    Row(TEXT("Namluvené dialogy"), Button(S->bVoice ? TEXT("Zapnuté") : TEXT("Vypnuté"),
        [this, S]() { S->bVoice = !S->bVoice; PC->StopVoice(); Refresh(); }, nullptr, 15));
    Row(TEXT("Zobrazení"), Button(S->bFullscreen ? TEXT("Celá obrazovka") : TEXT("Okno"),
        [this, S]() { S->bFullscreen = !S->bFullscreen; PC->ApplySettings(); Refresh(); }, nullptr, 15));
    // ---- kamera ve vozidle: zvlášť pro každý druh, změny jsou hned vidět za oknem
    const FString Driven = PC->CameraKind();
    if (!Driven.IsEmpty())
    {
        CamKind = Driven;
    }
    V->AddSlot().AutoHeight().Padding(0, 24, 0, 4)[Label(TEXT("Kamera ve vozidle"), 21, TVAStyle::Gold, "Bold")];
    TSharedRef<SHorizontalBox> Kinds = SNew(SHorizontalBox);
    for (const TCHAR* Kind : {TEXT("auto"), TEXT("šalina"), TEXT("autobus"), TEXT("trolejbus")})
    {
        const FString Name = Kind;
        Kinds->AddSlot().FillWidth(1).Padding(3, 0)
        [Button(Name, [this, Name]() { CamKind = Name; Refresh(); }, CamKind == Name ? TVAStyle::Primary() : nullptr, 14, Driven.IsEmpty() || Driven == Name)];
    }
    V->AddSlot().AutoHeight().Padding(0, 4)[Kinds];
    const FString Kind = CamKind;
    auto Cam = [S, Kind]() -> FTVACam& { return S->Cams.FindOrAdd(Kind); };
    auto Slide = [&](const FString& Name, float Min, float Max, TFunction<float&()> Field, float Scale, const TCHAR* Unit)
    {
        Row(Name, SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
            [
                SNew(SSlider).IsFocusable(false)
                .Value_Lambda([Field, Min, Max]() { return (Field() - Min) / (Max - Min); })
                .OnValueChanged_Lambda([Field, Min, Max](float X) { Field() = Min + X * (Max - Min); })
            ]
            + SHorizontalBox::Slot().AutoWidth().Padding(10, 0, 0, 0)
            [
                SNew(SBox).WidthOverride(72)
                [
                    SNew(STextBlock).Font(TVAStyle::Font(14, "Regular")).ColorAndOpacity(TVAStyle::Dim)
                    .Text_Lambda([Field, Scale, Unit]() { return T(FString::Printf(TEXT("%d %s"), FMath::RoundToInt(Field() * Scale), Unit)); })
                ]
            ]);
    };
    Slide(TEXT("Vzdálenost za vozem"), 0.4f, 2.5f, [Cam]() -> float& { return Cam().Dist; }, 100.f, TEXT("%"));
    Slide(TEXT("Výška kamery"), -100.f, 400.f, [Cam]() -> float& { return Cam().Height; }, 1.f, TEXT("cm"));
    Slide(TEXT("Náklon"), -24.f, 24.f, [Cam]() -> float& { return Cam().Tilt; }, 1.f, TEXT("°"));
    Slide(TEXT("Zorné pole"), -30.f, 30.f, [Cam]() -> float& { return Cam().Fov; }, 1.f, TEXT("°"));
    Slide(TEXT("Citlivost za jízdy"), 0.2f, 2.5f, [Cam]() -> float& { return Cam().Sens; }, 100.f, TEXT("%"));
    Row(TEXT("Otáčení kamery za vozem"), Button(Cam().bAuto ? TEXT("Zapnuté") : TEXT("Vypnuté"),
        [this, Cam]() { Cam().bAuto = !Cam().bAuto; Refresh(); }, nullptr, 15));
    if (Kind == TEXT("auto"))
    {
        Slide(TEXT("Sedačka vpřed / vzad"), -40.f, 40.f, [Cam]() -> float& { return reinterpret_cast<float&>(Cam().Seat.X); }, 1.f, TEXT("cm"));
    }
    V->AddSlot().AutoHeight().Padding(0, 8)
    [Button(TEXT("Výchozí kamera"), [this, Cam]() { Cam() = FTVACam(); Refresh(); }, nullptr, 15)];
    if (Driven == TEXT("auto"))
    {
        V->AddSlot().AutoHeight().Padding(0, 4)
        [Button(TEXT("Přepnout pohled: z kabiny / zvenku"), [this]() { PC->ToggleCab(); Refresh(); }, nullptr, 15)];
    }

    V->AddSlot().AutoHeight().Padding(0, 30, 0, 0)
    [Label(TEXT("Pro dalšího žáka na stejném počítači: nejdřív exportuj výsledky, pak smaž postup."), 14, TVAStyle::Dim)];
    V->AddSlot().AutoHeight().Padding(0, 8)
    [
        Button(bConfirmReset ? TEXT("Opravdu smazat postup, peníze i výsledky?") : TEXT("Smazat postup"), [this]()
        {
            if (bConfirmReset)
            {
                PC->Game()->ResetProgress();
                PC->Toast(TEXT("Postup je smazaný."));
                if (PC->Chapter())
                {
                    PC->ExitToMenu();
                    return;
                }
            }
            bConfirmReset = !bConfirmReset;
            Refresh();
        }, bConfirmReset ? TVAStyle::Wrong() : nullptr, 15)
    ];
    TSharedRef<SScrollBox> Scroll = SNew(SScrollBox);
    Scroll->AddSlot().Padding(0, 0, 14, 0)[V];
    auto Close = [this]() { bConfirmReset = false; PC->Game()->Write(); PC->Back(); };
    if (Driven.IsEmpty())
    {
        return Window(TEXT("Nastavení"), Scroll, Close, 820, 860);
    }
    // za jízdy okno uhne doprava a nestíní, aby byla změna kamery vidět
    return SNew(SOverlay)
        + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Fill).Padding(16)
        [
            SNew(SBox).WidthOverride(560)
            [
                Box(SNew(SVerticalBox)
                    + SVerticalBox::Slot().AutoHeight()[Label(TEXT("Nastavení"), 24, TVAStyle::Gold, "Bold")]
                    + SVerticalBox::Slot().FillHeight(1).Padding(0, 10)[Scroll]
                    + SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right)[Button(TEXT("Zpět"), Close, TVAStyle::Primary(), 17)])
            ]
        ];
}

TSharedRef<SWidget> STVARoot::Results()
{
    UTVAGameInstance* GI = PC->Game();
    TSharedRef<SScrollBox> List = SNew(SScrollBox);
    int32 Total = 0, Good = 0;
    for (const FTVAChapter& C : GI->Chapters)
    {
        const FTVAProgress* P = GI->Save->Chapters.Find(C.Id);
        if (!P || (P->Correct + P->Wrong == 0 && !P->Done.Num()))
        {
            continue;
        }
        const int32 N = P->Correct + P->Wrong;
        Total += N;
        Good += P->Correct;
        List->AddSlot().Padding(0, 4)
        [
            Box(SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()[Label(C.District + TEXT(" – ") + C.Topic, 18, TVAStyle::Ink, "Bold")]
                + SVerticalBox::Slot().AutoHeight()
                [Label(FString::Printf(TEXT("Zakázky %d/%d  ·  správně %d z %d odpovědí (%d %%)"), GI->DoneCount(C), C.Missions.Num(),
                                       P->Correct, N, N ? FMath::RoundToInt(100.f * P->Correct / N) : 0), 15, TVAStyle::Gold)],
                TVAStyle::CardBrush(), FMargin(16, 10))
        ];
    }
    if (!Total)
    {
        List->AddSlot()[Label(TEXT("Zatím tu nic není. Splň první zakázku."), 17, TVAStyle::Dim)];
    }
    TSharedRef<SVerticalBox> V = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 12, 0)[Line(TEXT("Jméno žáka:"), 17)]
            + SHorizontalBox::Slot().FillWidth(1)
            [
                SNew(SEditableTextBox).Text(T(GI->Save->PlayerName)).Font(TVAStyle::Font(17))
                    .HintText(T(TEXT("jméno a třída")))
                    .OnTextChanged_Lambda([GI](const FText& X) { GI->Save->PlayerName = X.ToString().Left(60); })
            ]
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
        [Label(FString::Printf(TEXT("Celkem správně %d z %d odpovědí (%d %%)."), Good, Total, Total ? FMath::RoundToInt(100.f * Good / Total) : 0), 18)]
        + SVerticalBox::Slot().FillHeight(1)[List]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 12, 0, 0)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth()
            [Button(TEXT("Exportovat pro učitele (CSV)"), [this]() { PC->Game()->Write(); ExportedPath = PC->ExportResults(); Refresh(); }, TVAStyle::Primary(), 16)]
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center).Padding(14, 0)
            [Label(ExportedPath.IsEmpty() ? FString() : TEXT("Uloženo: ") + ExportedPath, 13, TVAStyle::Dim)]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
            [
                ExportedPath.IsEmpty() ? SNullWidget::NullWidget : StaticCastSharedRef<SWidget>(Button(TEXT("Otevřít složku"),
                    [this]() { FPlatformProcess::ExploreFolder(*ExportedPath); }, nullptr, 14))
            ]
        ];
    return Window(TEXT("Výsledky"), V, [this]() { PC->Game()->Write(); PC->Back(); }, 900, 860);
}

TSharedRef<SWidget> STVARoot::Sources()
{
    TSharedRef<SScrollBox> List = SNew(SScrollBox);
    auto Add = [&](const FString& Head, const FString& Body)
    {
        List->AddSlot().Padding(0, 6)
        [
            SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight()[Label(Head, 17, TVAStyle::Gold, "Bold")]
            + SVerticalBox::Slot().AutoHeight()[Label(Body, 15)]
        ];
    };
    Add(TEXT("3D model budov a výškopis"), TEXT("© Statutární město Brno, data.brno.cz, CC BY 4.0. Upraveno pro hru."));
    Add(TEXT("Letecké snímky"), TEXT("Ortofoto © ČÚZK, CC BY 4.0. Upraveno pro hru."));
    Add(TEXT("Ulice, koleje, stromy a hranice městských částí"), TEXT("© přispěvatelé OpenStreetMap, ODbL."));
    Add(TEXT("Jízdní řády a trasy MHD"), TEXT("Jízdní řády: KORDIS JMK (CC BY 4.0). Trasy linek, ulice a městské části: statutární město Brno, data.brno.cz (CC BY-SA a CC BY 4.0). Upraveno; data MHD ve hře jsou pod CC BY-SA 4.0.\n") + PC->GetTransit()->Info);
    Add(TEXT("Postavy a animace"), TEXT("Těla, oblečení a vlasy: MakeHuman (CC0). Animace: Quaternius, Universal Animation Library (CC0). Postavy jsou smyšlené."));
    Add(TEXT("Vozidla"), TEXT("Vlastní modely podle skutečných brněnských vozů, bez log dopravce a výrobců."));
    Add(TEXT("Filmy a hlasy"), TEXT("Filmové scény a hlasy vytvořila umělá inteligence (Higgsfield, ElevenLabs, Supertonic)."));
    Add(TEXT("Herní engine"), TEXT("Unreal® Engine, © Epic Games, Inc. Unreal je ochranná známka společnosti Epic Games."));
    Add(TEXT("Upozornění"), TEXT("Hra je výuková pomůcka. Není schválená ministerstvem ani jinou institucí; učivo připravila AI a před použitím ve výuce ho musí zkontrolovat učitel. Projekt není spojen s DPMB ani se statutárním městem Brnem."));
    return Window(TEXT("O hře"), List, [this]() { PC->Back(); }, 1000, 900);
}

TSharedRef<SWidget> STVARoot::Help()
{
    static const TCHAR* Rows[][2] = {
        {TEXT("W A S D"), TEXT("chůze a řízení")}, {TEXT("myš"), TEXT("rozhlížení")}, {TEXT("Shift"), TEXT("běh")},
        {TEXT("mezerník"), TEXT("skok, brzda, další replika")}, {TEXT("E"), TEXT("promluvit, nastoupit, vystoupit, dveře vozu")},
        {TEXT("F"), TEXT("převzít řízení: ve voze z kabiny úplně vpředu")},
        {TEXT("uvnitř vozu"), TEXT("W A S D chůze, E sednout, vstát nebo vystoupit dveřmi v zastávce")},
        {TEXT("A / D"), TEXT("při řízení šaliny přehodit výhybku")}, {TEXT("R"), TEXT("za špatnou výhybkou: vrátit šalinu před ni")},
        {TEXT("V"), TEXT("přivolat auto")}, {TEXT("C"), TEXT("v autě: pohled řidiče / zvenku")}, {TEXT("G"), TEXT("zatancovat")}, {TEXT("B"), TEXT("klakson")}, {TEXT("M"), TEXT("mapa a rychlý přesun")}, {TEXT("N"), TEXT("zápisník")},
        {TEXT("1 – 4"), TEXT("odpověď na otázku")}, {TEXT("Esc / P"), TEXT("pauza")}, {TEXT("H"), TEXT("tato nápověda")}};
    TSharedRef<SVerticalBox> V = SNew(SVerticalBox);
    for (const auto& R : Rows)
    {
        V->AddSlot().AutoHeight().Padding(0, 4)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(0.3f)[Label(R[0], 19, TVAStyle::Gold, "Bold")]
            + SHorizontalBox::Slot().FillWidth(0.7f)[Label(R[1], 19)]
        ];
    }
    V->AddSlot().AutoHeight().Padding(0, 16, 0, 0)
    [Label(TEXT("Šaliny, trolejbusy a autobusy jezdí podle jízdního řádu. Počkej na zastávce, odjezdy vidíš vpravo dole; nastoupit můžeš, když vůz stojí."), 16, TVAStyle::Dim)];
    return Window(TEXT("Ovládání"), V, [this]() { PC->Back(); }, 800, 800);
}

TSharedRef<SWidget> STVARoot::Pause()
{
    TSharedRef<SVerticalBox> V = SNew(SVerticalBox);
    auto Add = [&](const FString& Text, TFunction<void()> Click, const FButtonStyle* Style = nullptr)
    {
        V->AddSlot().AutoHeight().Padding(0, 4)[Button(Text, Click, Style, 19)];
    };
    V->AddSlot().AutoHeight().Padding(0, 0, 0, 14)[Label(TEXT("Pauza"), 32, TVAStyle::Ink, "Bold")];
    Add(TEXT("Zpátky do hry"), [this]() { PC->Show(ETVAScreen::Play); }, TVAStyle::Primary());
    Add(TEXT("Mapa"), [this]() { PC->Show(ETVAScreen::Map); });
    Add(TEXT("Zápisník"), [this]() { PC->Show(ETVAScreen::Notebook); });
    if (PC->Chapter() && PC->Chapter()->Questions.Num())
    {
        Add(TEXT("Procvičit otázku z kapitoly"), [this]() { PC->Practice(); });
    }
    Add(TEXT("Obchod s postavami"), [this]() { PC->Show(ETVAScreen::Shop); });
    Add(TEXT("Výsledky"), [this]() { PC->Show(ETVAScreen::Results); });
    Add(TEXT("Ovládání"), [this]() { PC->Show(ETVAScreen::Help); });
    Add(TEXT("Nastavení"), [this]() { PC->Show(ETVAScreen::Settings); });
    Add(TEXT("Hlavní nabídka"), [this]() { PC->ExitToMenu(); });
    return SNew(SBorder).BorderImage(TVAStyle::ShadeBrush()).HAlign(HAlign_Center).VAlign(VAlign_Center)
        [SNew(SBox).WidthOverride(460)[Box(V, nullptr, FMargin(30))]];
}

TSharedRef<SWidget> STVARoot::Map()
{
    TSharedRef<SVerticalBox> V = SNew(SVerticalBox)
        + SVerticalBox::Slot().FillHeight(1)
        [SNew(SBox).HeightOverride(760)[SNew(STVAMap).Owner(PC)]]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 10, 0, 0)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
            [
                    SNew(STextBlock).Font(TVAStyle::Font(14, "Regular")).ColorAndOpacity(TVAStyle::Ink).AutoWrapText(true)
                    .Text_Lambda([this]()
                    {
                        FString S = TEXT("Tažením posouváš, kolečkem přibližuješ, kliknutím vybereš cíl (zakázku, zastávku, místo).");
                        if (PC->bHasTarget)
                        {
                            S = TEXT("Cíl: ") + PC->TargetName + (PC->NavText().IsEmpty() ? FString() : TEXT("   ·   ") + PC->NavText());
                        }
                        else if (!PC->NavText().IsEmpty())
                        {
                            S = TEXT("K zakázce: ") + PC->NavText() + TEXT("   ·   kliknutím vybereš jiný cíl");
                        }
                        const FTVAChapter* C = PC->Chapter();
                        const int32 M = PC->NextMission();
                        if (C && C->Missions.IsValidIndex(M) && !C->Missions[M].Connection.IsEmpty())
                        {
                            S += TEXT("\nMHD k zakázce: ") + C->Missions[M].Connection.Replace(TEXT("\n"), TEXT(",  potom "));
                        }
                        return T(S);
                    })
                ]
            + SHorizontalBox::Slot().AutoWidth().Padding(8, 0)
            [Button(TEXT("Na zakázku"), [this]()
            {
                FVector Spot;
                if (PC->MissionSpot(Spot))
                {
                    PC->SetTargetAt(FVector2D(Spot), 100.0);
                    PC->MapCenter = FVector2D(Spot);
                }
            }, nullptr, 15)]
            + SHorizontalBox::Slot().AutoWidth()
            [
                SNew(SBox).IsEnabled_Lambda([this]() { return PC->bHasTarget; })
                [Button(TEXT("Přesunout se na vybrané místo"), [this]()
                {
                    PC->bHasTarget = false;
                    PC->FastTravel(PC->Target);
                }, TVAStyle::Primary(), 15)]
            ]
        ];
    return Window(TEXT("Mapa Brna"), V, [this]() { PC->Back(); }, 1500, 940);
}

/** Schéma k tématu ze souboru PNG; textury zůstávají načtené, ať se při listování nenačítají znovu. */
static const FSlateBrush* NoteImage(const FString& Path)
{
    static TMap<FString, TSharedPtr<FSlateBrush>> Cache;
    if (const TSharedPtr<FSlateBrush>* Found = Cache.Find(Path))
    {
        return Found->Get();
    }
    TSharedPtr<FSlateBrush> Brush;
    if (UTexture2D* Tex = FImageUtils::ImportFileAsTexture2D(Path))
    {
        Tex->AddToRoot();
        Brush = MakeShared<FSlateBrush>();
        Brush->SetResourceObject(Tex);
        const float W = FMath::Min(Tex->GetSizeX(), 860);
        Brush->ImageSize = FVector2D(W, W * Tex->GetSizeY() / Tex->GetSizeX());
    }
    Cache.Add(Path, Brush);
    return Brush.Get();
}

TSharedRef<SWidget> STVARoot::Notebook()
{
    UTVAGameInstance* GI = PC->Game();
    TSharedRef<SScrollBox> List = SNew(SScrollBox);

    // v nabídce jsou jen kapitoly, ze kterých už žák něco má
    TArray<int32> Open;
    for (int32 I = 0; I < GI->Chapters.Num(); ++I)
    {
        const FTVAChapter& K = GI->Chapters[I];
        const bool bSeen = K.Cards.ContainsByPredicate([GI](const FTVACard& Card) { return GI->Save->SeenCards.Contains(Card.Id); });
        if (K.bReady && (bSeen || GI->DoneCount(K) > 0 || PC->Chapter() == &K))
        {
            Open.Add(I);
        }
    }
    if (!Open.Contains(NoteChapter))
    {
        const int32 Current = Open.IndexOfByPredicate([this, GI](int32 I) { return PC->Chapter() == &GI->Chapters[I]; });
        NoteChapter = Open.Num() ? Open[FMath::Max(Current, 0)] : -1;
    }
    if (NoteChapter < 0)
    {
        List->AddSlot()[Label(TEXT("Zápisník se plní, když plníš zakázky."), 17, TVAStyle::Dim)];
        return Window(TEXT("Zápisník"), List, [this]() { PC->Back(); }, 1000, 900);
    }
    const FTVAChapter& C = GI->Chapters[NoteChapter];
    const bool bFull = C.Missions.Num() > 0 && GI->DoneCount(C) >= C.Missions.Num();

    TSharedPtr<FJsonObject> Note;
    FString Json;
    if (FFileHelper::LoadFileToString(Json, *(NoteDir() / C.Id + TEXT(".json"))))
    {
        FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), Note);
    }

    auto Add = [&](const TSharedRef<SWidget>& W, float Top = 2.f, float Left = 8.f)
    {
        List->AddSlot().Padding(Left, Top, 8, 2)[W];
    };
    auto Head = [&](const FString& S) { Add(Label(S, 20, TVAStyle::Gold, "Bold"), 18.f, 0.f); };
    // X_L ve vzorcích znamená dolní index, Slate ho neumí, píše se dohromady
    auto Text = [&](const FString& S, float Top = 2.f) { Add(RichText(S.Replace(TEXT("_"), TEXT("")), 16), Top); };
    auto Field = [](const TSharedPtr<FJsonObject>& O, const TCHAR* Key) { FString S; O->TryGetStringField(Key, S); return S; };
    auto Array = [](const TSharedPtr<FJsonObject>& O, const TCHAR* Key)
    {
        const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
        return O->TryGetArrayField(Key, A) ? *A : TArray<TSharedPtr<FJsonValue>>();
    };

    // listování mezi kapitolami
    const int32 At = Open.IndexOfByKey(NoteChapter);
    if (Open.Num() > 1)
    {
        TSharedRef<SHorizontalBox> Nav = SNew(SHorizontalBox);
        auto Go = [this, Open](int32 To) { NoteChapter = Open[(To + Open.Num()) % Open.Num()]; Refresh(); };
        Nav->AddSlot().AutoWidth()[Button(TEXT("◄ předchozí"), [Go, At]() { Go(At - 1); }, nullptr, 15)];
        Nav->AddSlot().FillWidth(1)[SNew(SSpacer)];
        Nav->AddSlot().AutoWidth()[Button(TEXT("další ►"), [Go, At]() { Go(At + 1); }, nullptr, 15)];
        Add(Nav, 0.f, 0.f);
    }

    if (bFull && Note.IsValid())
    {
        TSharedRef<SHorizontalBox> Save = SNew(SHorizontalBox);
        const FString Pdf = Field(Note, TEXT("pdf")), Docx = Field(Note, TEXT("docx"));
        Save->AddSlot().AutoWidth().Padding(0, 0, 8, 0)[Button(TEXT("Uložit PDF"), [this, Pdf]() { SaveNote(Pdf); }, TVAStyle::Primary(), 16)];
        Save->AddSlot().AutoWidth().Padding(0, 0, 8, 0)[Button(TEXT("Uložit Word"), [this, Docx]() { SaveNote(Docx); }, TVAStyle::Primary(), 16)];
        Save->AddSlot().AutoWidth()[Button(TEXT("Otevřít složku"), [this]()
        {
            IFileManager::Get().MakeDirectory(*ExportDir(), true);
            FPlatformProcess::ExploreFolder(*ExportDir());
        }, nullptr, 16)];
        Add(Save, 8.f, 0.f);
        if (!ExportedPath.IsEmpty())
        {
            Add(Label(TEXT("Uloženo: ") + ExportedPath, 14, TVAStyle::Dim), 2.f, 0.f);
        }
    }
    else
    {
        Add(Label(TEXT("Po dokončení kapitoly se tu objeví celý zápis a půjde uložit jako PDF nebo Word."), 15, TVAStyle::Dim), 6.f, 0.f);
    }

    if (!Note.IsValid())
    {
        Add(Label(TEXT("Zápis k této kapitole chybí."), 16, TVAStyle::Dim));
        return Window(TEXT("Zápisník – ") + C.Name, List, [this]() { PC->Back(); }, 1000, 900);
    }

    if (Array(Note, TEXT("cile")).Num())
    {
        Head(TEXT("Co se v kapitole naučíš"));
        for (const auto& V : Array(Note, TEXT("cile"))) { Text(TEXT("•  ") + V->AsString()); }
    }
    for (const auto& T : Array(Note, TEXT("temata")))
    {
        const TSharedPtr<FJsonObject> Topic = T->AsObject();
        bool bHead = false;
        for (const auto& V : Array(Topic, TEXT("vyklad")))
        {
            const TSharedPtr<FJsonObject> K = V->AsObject();
            if (!bFull && !GI->Save->SeenCards.Contains(Field(K, TEXT("id"))))
            {
                continue;
            }
            if (!bHead)
            {
                bHead = true;
                Head(Field(Topic, TEXT("nazev")));
                const TSharedPtr<FJsonObject>* Picture = nullptr;
                if (Topic->TryGetObjectField(TEXT("obrazek"), Picture))
                {
                    if (const FSlateBrush* Brush = NoteImage(NoteDir() / Field(*Picture, TEXT("soubor"))))
                    {
                        Add(SNew(SBox).HAlign(HAlign_Left)[SNew(SImage).Image(Brush)], 6.f, 0.f);
                        Add(Label(Field(*Picture, TEXT("popisek")), 13, TVAStyle::Dim), 2.f, 0.f);
                    }
                }
            }
            Add(Label(Field(K, TEXT("nazev")), 17, TVAStyle::Gold, "Bold"), 8.f, 0.f);
            Text(Field(K, TEXT("text")));
            if (!Field(K, TEXT("priklad")).IsEmpty()) { Text(TEXT("<b>Příklad:</b> ") + Field(K, TEXT("priklad"))); }
        }
    }
    if (bFull)
    {
        if (Array(Note, TEXT("vzorce")).Num())
        {
            Head(TEXT("Vzorce"));
            for (const auto& V : Array(Note, TEXT("vzorce")))
            {
                const TSharedPtr<FJsonObject> F = V->AsObject();
                Text(TEXT("<b>") + Field(F, TEXT("vzorec")) + TEXT("</b>   ") + Field(F, TEXT("nazev")), 8.f);
                for (const auto& Q : Array(F, TEXT("veliciny")))
                {
                    const TSharedPtr<FJsonObject> M = Q->AsObject();
                    Text(FString::Printf(TEXT("      %s – %s (%s)"), *Field(M, TEXT("znacka")), *Field(M, TEXT("nazev")), *Field(M, TEXT("jednotka"))));
                }
            }
        }
        if (Array(Note, TEXT("priklady")).Num())
        {
            Head(TEXT("Řešené příklady"));
            for (const auto& V : Array(Note, TEXT("priklady")))
            {
                const TSharedPtr<FJsonObject> P = V->AsObject();
                Text(TEXT("<b>") + Field(P, TEXT("zadani")) + TEXT("</b>"), 10.f);
                for (const auto& Step : Array(P, TEXT("postup"))) { Text(TEXT("•  ") + Step->AsString()); }
                Text(TEXT("<b>Výsledek:</b> ") + Field(P, TEXT("vysledek")));
                Text(Field(P, TEXT("vysvetleni")));
            }
        }
        auto Points = [&](const TCHAR* Key, const TCHAR* Title)
        {
            if (Array(Note, Key).Num())
            {
                Head(Title);
                for (const auto& V : Array(Note, Key)) { Text(TEXT("•  ") + V->AsString()); }
            }
        };
        Points(TEXT("bezpecnost"), TEXT("Bezpečnost"));
        Points(TEXT("shrnuti"), TEXT("Shrnutí"));
        if (Array(Note, TEXT("otazky")).Num())
        {
            Head(TEXT("Otázky k procvičení"));
            int32 N = 0;
            for (const auto& V : Array(Note, TEXT("otazky")))
            {
                const TSharedPtr<FJsonObject> Q = V->AsObject();
                Text(FString::Printf(TEXT("<b>%d. %s</b>"), ++N, *Field(Q, TEXT("text"))), 10.f);
                const TArray<TSharedPtr<FJsonValue>> Options = Array(Q, TEXT("moznosti"));
                for (int32 I = 0; I < Options.Num(); ++I)
                {
                    Text(FString::Printf(TEXT("    %c) %s"), TEXT('a') + I, *Options[I]->AsString()));
                }
            }
        }
    }
    return Window(TEXT("Zápisník – ") + C.Name, List, [this]() { PC->Back(); }, 1000, 900);
}

FString STVARoot::NoteDir()
{
    return FPaths::ProjectContentDir() / TEXT("Data/obsah/zapisnik");
}

FString STVARoot::ExportDir()
{
    // Dokumenty mívá Windows chráněné proti zápisu z neznámých programů (Řízený přístup ke složkám),
    // proto se tam jen zkusí zapsat a jinak se použije složka Stažené soubory
    static FString Dir;
    if (Dir.IsEmpty())
    {
        const FString Docs = FPaths::ConvertRelativePathToFull(FString(FPlatformProcess::UserDir()) / TEXT("Technik v akci"));
        const FString Test = Docs / TEXT("zkouska.tmp");
        const bool bDocs = IFileManager::Get().MakeDirectory(*Docs, true) && FFileHelper::SaveStringToFile(TEXT("ok"), *Test);
        if (bDocs) { IFileManager::Get().Delete(*Test); }
        Dir = bDocs ? Docs : FPlatformMisc::GetEnvironmentVariable(TEXT("USERPROFILE")).Replace(TEXT("\\"), TEXT("/")) / TEXT("Downloads/Technik v akci");
    }
    return Dir;
}

bool STVARoot::SaveNote(const FString& File)
{
    const FString To = ExportDir() / File;
    IFileManager::Get().MakeDirectory(*ExportDir(), true);
    const bool bOk = !File.IsEmpty() && IFileManager::Get().Copy(*To, *(NoteDir() / File)) == COPY_OK;
    ExportedPath = bOk ? To : FString();
    PC->Toast(bOk ? TEXT("Uloženo: ") + To : TEXT("Soubor se nepodařilo uložit."), 8.f);
    return bOk;
}

TSharedRef<SWidget> STVARoot::Dialog()
{
    const FTVADialog& D = PC->Dialog;
    if (!D.Lines.IsValidIndex(D.Index))
    {
        return SNullWidget::NullWidget;
    }
    const FTVALine& L = D.Lines[D.Index];
    const FTVAChapter* C = PC->Chapter();
    FString Name = L.Who;
    FLinearColor Color = TVAStyle::Gold;
    if (Name.StartsWith(TEXT("#")))
    {
        Name.RightChopInline(1);
    }
    else if (C)
    {
        Name = C->PersonName(L.Who);
        Color = FLinearColor::LerpUsingHSV(C->PersonColor(L.Who), FLinearColor::White, 0.25f);
    }
    TSharedRef<SVerticalBox> V = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)[Label(Name, 21, Color, "Bold")]
        + SVerticalBox::Slot().AutoHeight()[SNew(SBox).MinDesiredHeight(90)[RichText(L.Text, 21)]]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 10, 0, 0)
        [
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
            [Label(FString::Printf(TEXT("%d / %d"), D.Index + 1, D.Lines.Num()), 13, TVAStyle::Dim)]
            + SHorizontalBox::Slot().AutoWidth()
            [Button(TEXT("Dál  (mezerník)"), [this]() { PC->NextLine(); }, TVAStyle::Primary(), 17)]
        ];
    return SNew(SOverlay)
        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 40)
        [SNew(SBox).WidthOverride(1100)[Box(V, nullptr, FMargin(28, 20))]];
}

TSharedRef<SWidget> STVARoot::Quiz()
{
    const FTVAQuiz& Q = PC->Quiz;
    TSharedRef<SVerticalBox> V = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()[Label(Q.Title, 15, TVAStyle::Gold)]
        + SVerticalBox::Slot().AutoHeight().Padding(0, 10, 0, 18)[RichText(Q.Q.Text, 25)];
    for (int32 I = 0; I < Q.Order.Num(); ++I)
    {
        const bool bCorrect = Q.Order[I] == Q.Q.Correct;
        if (Q.Answered() && !bCorrect && I != Q.Chosen)
        {
            continue; // po odpovědi zůstanou jen ty dvě, o kterých je řeč
        }
        const FButtonStyle* Style = TVAStyle::Plain();
        FString Mark;
        if (Q.Answered() && bCorrect)
        {
            Style = TVAStyle::Right();
            Mark = TEXT("   ✓");
        }
        else if (Q.Answered() && I == Q.Chosen)
        {
            Style = TVAStyle::Wrong();
            Mark = TEXT("   ✗");
        }
        V->AddSlot().AutoHeight().Padding(0, 5)
        [
            Button(FString::Printf(TEXT("%d.  %s%s"), I + 1, *Q.Q.Options[Q.Order[I]], *Mark), [this, I]() { PC->Choose(I); }, Style, 18, true, 880.f)
        ];
    }
    if (Q.Answered())
    {
        V->AddSlot().AutoHeight().Padding(0, 16, 0, 0)
        [Label(Q.Right() ? TEXT("Správně!") : TEXT("Tohle není ono."), 20, Q.Right() ? FLinearColor(0.2f, 0.8f, 0.25f) : FLinearColor(1.f, 0.3f, 0.25f), "Bold")];
        const int32 Picked = Q.Order[Q.Chosen];
        if (!Q.Right() && Q.Q.Mistakes.IsValidIndex(Picked) && !Q.Q.Mistakes[Picked].IsEmpty())
        {
            V->AddSlot().AutoHeight().Padding(0, 6, 0, 0)[RichText(TEXT("<b>Proč ne:</b> ") + Q.Q.Mistakes[Picked], 18)];
        }
        V->AddSlot().AutoHeight().Padding(0, 6, 0, 0)
        [RichText(Q.Right() ? Q.Q.Explanation : TEXT("<b>Jak je to správně:</b> ") + Q.Q.Explanation, 18)];
        if (!Q.Right())
        {
            for (int32 I = 0; I < Q.Q.Steps.Num(); ++I)
            {
                V->AddSlot().AutoHeight().Padding(12, I ? 3 : 10, 0, 0)[RichText(FString::Printf(TEXT("%d.  %s"), I + 1, *Q.Q.Steps[I]), 17)];
            }
        }
        const FTVAChapter* C = PC->Chapter();
        if (!Q.Right() && Q.bCards && C)
        {
            for (const FString& CardId : Q.Q.Cards)
            {
                if (const FTVACard* K = C->FindCard(CardId))
                {
                    V->AddSlot().AutoHeight().Padding(0, 14, 0, 0)[Label(K->Name, 18, TVAStyle::Gold, "Bold")];
                    V->AddSlot().AutoHeight()[RichText(K->Example.IsEmpty() ? K->Text : K->Text + TEXT("\n<b>Příklad:</b> ") + K->Example, 16)];
                }
            }
        }
    }
    TSharedRef<SHorizontalBox> Row = SNew(SHorizontalBox);
    if (Q.Answered())
    {
        const bool bStep = Q.Title != TEXT("Procvičování");
        if (!Q.Right() && Q.Q.Cards.Num())
        {
            Row->AddSlot().AutoWidth()
            [Button(Q.bCards ? TEXT("Skrýt výklad") : TEXT("Ukázat výklad znovu"), [this]() { PC->Quiz.bCards = !PC->Quiz.bCards; Refresh(); }, TVAStyle::Plain(), 17)];
        }
        Row->AddSlot().FillWidth(1)[SNullWidget::NullWidget];
        Row->AddSlot().AutoWidth()
        [Button(!Q.Right() && bStep ? TEXT("Zkusit jinou otázku  (Enter)") : TEXT("Pokračovat  (Enter)"), [this]() { PC->QuizContinue(); }, TVAStyle::Primary(), 17)];
    }
    // dlouhá otázka s vysvětlením se na nízkém okně nevejde: pak se posouvá kolečkem
    TSharedRef<SScrollBox> Scroll = SNew(SScrollBox) + SScrollBox::Slot()[V];
    return SNew(SBorder).BorderImage(TVAStyle::ShadeBrush()).HAlign(HAlign_Center).VAlign(VAlign_Center)
        [
            SNew(SBox).WidthOverride(1000).MaxDesiredHeight(1040)
            [
                Box(SNew(SVerticalBox)
                    + SVerticalBox::Slot().FillHeight(1)[Scroll]
                    + SVerticalBox::Slot().AutoHeight().Padding(0, 14, 0, 0)[Row], nullptr, FMargin(32, 26))
            ]
        ];
}

/** Video přes celou obrazovku a pod ním titulek. */
TSharedRef<SWidget> STVARoot::Film()
{
    static FSlateBrush Brush;
    Brush = FSlateBrush();
    Brush.SetResourceObject(PC->GetVideoMaterial());
    Brush.ImageSize = FVector2D(1280, 720);
    return SNew(SOverlay)
        + SOverlay::Slot()
        [
            SNew(SBorder).BorderImage(TVAStyle::BlackBrush()).HAlign(HAlign_Fill).VAlign(VAlign_Fill).Padding(0)
            [SNew(SScaleBox).Stretch(EStretch::ScaleToFit)[SNew(SBox).WidthOverride(1600).HeightOverride(900)[SNew(SImage).Image(&Brush)]]]
        ]
        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 110)
        [
            SNew(SBorder).BorderImage(TVAStyle::ShadeBrush()).Padding(FMargin(20, 8))
            .Visibility_Lambda([this]() { return PC->Subtitle().IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible; })
            [
                SNew(STextBlock).Text_Lambda([this]() { return FText::FromString(PC->Subtitle()); })
                .Font(TVAStyle::Font(22)).ColorAndOpacity(FLinearColor::White).Justification(ETextJustify::Center)
            ]
        ];
}

TSharedRef<SWidget> STVARoot::Video()
{
    return SNew(SOverlay)
        + SOverlay::Slot()[Film()]
        + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(30)
        [Button(TEXT("Přeskočit (Esc)"), [this]() { PC->SkipVideo(); }, nullptr, 15)];
}
