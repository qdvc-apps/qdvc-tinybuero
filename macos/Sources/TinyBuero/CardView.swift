import AppKit
import SwiftUI
import TinyBueroCore

/// The card backgrounds' colours (GLIDEDECK.md §2.1), light and dark.
enum CardPalette {
    static func background(_ token: String, dark: Bool) -> RGB? {
        switch token {
        case "surface": return dark ? RGB(0x1E1B29) : RGB(0xFFFFFF)
        case "surface-alt": return dark ? RGB(0x2A2638) : RGB(0xF3F1F8)
        case "accent": return Brand.crimson
        case "accent-soft": return dark ? RGB(0x4A1622) : Brand.crimsonLighter
        case "inverse": return dark ? RGB(0xECE9F5) : Brand.ink
        default: return RGB.parse(token)
        }
    }

    static func box(_ style: String, dark: Bool) -> RGB? {
        switch style {
        case "card": return dark ? RGB(0x2A2638) : RGB(0xFFFFFF)
        case "accent": return Brand.crimson
        case "inverse": return dark ? RGB(0xECE9F5) : Brand.ink
        default: return nil
        }
    }
}

/**
 One glidedeck card (GLIDEDECK.md §3). The 360 × 640 design area is always
 fully visible: in a taller frame the extra height is bleed, and boxes move
 with their anchor; in a wider frame the design area is centred and the
 background extends sideways.
 */
struct CardView: View {
    let doc: ParsedDoc
    let card: Card
    let number: Int
    let total: Int
    let numbers: String
    let images: ImageStore
    var rounded = true

    @Environment(\.colorScheme) private var scheme

    var body: some View {
        GeometryReader { geo in
            let w = geo.size.width
            let h = geo.size.height
            let dw = CGFloat(Glidedeck.designWidth)
            let dh = CGFloat(Glidedeck.designHeight)
            let unit = (h / Swift.max(w, 1) >= dh / dw) ? w / dw : h / dh
            let offX = (w - unit * dw) / 2
            let extraH = h - unit * dh
            content(w: w, h: h, unit: unit, offX: offX, extraH: extraH)
        }
        .clipShape(RoundedRectangle(cornerRadius: rounded ? 10 : 0))
    }

    private var dark: Bool { scheme == .dark }

    @ViewBuilder
    private func content(w: CGFloat, h: CGFloat, unit: CGFloat, offX: CGFloat, extraH: CGFloat) -> some View {
        let _ = images.revision
        let bgToken = card.background
        let bgImage = Sidecar.entryOf(bgToken) != nil ? images.image(bgToken) : nil
        let base = CardPalette.background(bgToken, dark: dark) ?? CardPalette.background("surface", dark: dark)!
        let hero = card.layout == "hero"
        let fg: RGB = (bgImage != nil && (hero || card.layout == "title" || card.layout == "statement")) ? RGB(0xFFFFFF) : base.textOn
        let layoutScale = Self.layoutScale(card.layout)
        let align: TextAlignment = card.layout == "title" || card.layout == "statement" ? .center : .leading
        let style = RenderStyle(design: fontDesign(doc.font()), scale: unit * layoutScale, text: fg.color,
                                secondary: fg.color.opacity(0.75),
                                accent: fg == RGB(0xFFFFFF) ? .white : Brand.crimson.color, align: align,
                                codeBackground: fg.color.opacity(0.10))
        let ctx = RenderContext(style: style, images: images, onLink: { _ in })
        let flow = card.flow.map { doc.blocks[$0].block }
        let pad = unit * 28
        let innerW = Swift.max(0, w - 2 * (offX + pad))

        ZStack(alignment: .topLeading) {
            base.color
            if let bgImage {
                Image(nsImage: bgImage)
                    .resizable()
                    .scaledToFill()
                    .frame(width: w, height: h)
                    .clipped()
                if hero || card.layout != "content" {
                    LinearGradient(stops: [.init(color: .clear, location: 0.4),
                                           .init(color: .black.opacity(0.6), location: 1)],
                                   startPoint: .top, endPoint: .bottom)
                }
            }

            Group {
                switch card.layout {
                case "title", "statement":
                    MdBlocksView(blocks: flow, ctx: ctx)
                        .frame(width: innerW, height: h, alignment: .center)
                case "hero":
                    MdBlocksView(blocks: flow, ctx: ctx)
                        .frame(width: innerW, height: Swift.max(0, h - unit * 48), alignment: .bottom)
                default:
                    MdBlocksView(blocks: flow, ctx: ctx)
                        .frame(width: innerW, alignment: .topLeading)
                        .padding(.top, unit * 40)
                }
            }
            .offset(x: offX + pad)

            ForEach(Array(card.boxes.enumerated()), id: \.offset) { _, box in
                boxView(box, unit: unit, offX: offX, extraH: extraH, design: style.design, cardText: fg)
            }

            if numbers != "none" && card.showsNumber {
                Text(numbers == "number-of-total" ? "\(number) / \(total)" : "\(number)")
                    .font(.system(size: 11 * unit, weight: .medium, design: style.design))
                    .foregroundStyle(fg.color.opacity(0.7))
                    .frame(width: Swift.max(0, w - offX - unit * 18), height: Swift.max(0, h - unit * 14), alignment: .bottomTrailing)
            }
        }
        .frame(width: w, height: h)
        .environment(\.openURL, OpenURLAction { _ in .handled })
    }

    /// How much larger than on a content card the text is (GLIDEDECK.md §3.2).
    static func layoutScale(_ layout: String) -> CGFloat {
        switch layout {
        case "title": return 1.35
        case "statement": return 1.8
        case "hero": return 1.1
        default: return 1
        }
    }

    private func boxView(_ box: CardBox, unit: CGFloat, offX: CGFloat, extraH: CGFloat, design: Font.Design,
                         cardText: RGB) -> some View {
        let shift: CGFloat
        switch box.anchor {
        case "middle": shift = extraH / 2
        case "bottom": shift = extraH
        default: shift = 0
        }
        let bg = CardPalette.box(box.style, dark: dark)
        let fg = bg?.textOn ?? cardText
        let align: TextAlignment = box.align == "center" ? .center : (box.align == "right" ? .trailing : .leading)
        let style = RenderStyle(design: design, scale: unit, text: fg.color, secondary: fg.color.opacity(0.75),
                                accent: fg == RGB(0xFFFFFF) ? .white : Brand.crimson.color, align: align,
                                codeBackground: fg.color.opacity(0.10))
        let ctx = RenderContext(style: style, images: images, onLink: { _ in })
        let frameAlign: Alignment = align == .center ? .center : (align == .trailing ? .trailing : .leading)
        return MdBlocksView(blocks: box.blocks, ctx: ctx, spacing: 8)
            .padding(unit * 14)
            .frame(width: unit * CGFloat(box.w), height: unit * CGFloat(box.h), alignment: frameAlign)
            .background(bg?.color ?? .clear)
            .clipShape(RoundedRectangle(cornerRadius: unit * 14))
            .offset(x: offX + unit * CGFloat(box.x), y: unit * CGFloat(box.y) + shift)
    }
}

/// A card at its 9:16 shape inside whatever space it's given.
struct FittedCard: View {
    let doc: ParsedDoc
    let cards: [Card]
    let index: Int
    let images: ImageStore
    var rounded = true

    var body: some View {
        if cards.indices.contains(index) {
            CardView(doc: doc, card: cards[index], number: index + 1, total: cards.count,
                     numbers: Glidedeck.cardNumbers(doc), images: images, rounded: rounded)
                .aspectRatio(CGFloat(Glidedeck.designWidth) / CGFloat(Glidedeck.designHeight), contentMode: .fit)
        }
    }
}
