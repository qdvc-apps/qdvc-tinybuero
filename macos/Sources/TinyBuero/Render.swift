import AppKit
import SwiftUI
import TinyBueroCore

/// How Markdown is drawn: the document's font family, a scale (zoom, or a
/// card's design unit), colours and alignment.
struct RenderStyle {
    var design: Font.Design = .default
    var scale: CGFloat = 1
    var text: Color = .primary
    var secondary: Color = .secondary
    var accent: Color = .accentColor
    var align: TextAlignment = .leading
    /// Cards draw on their own backgrounds, not the window's.
    var codeBackground: Color = Color(nsColor: .quaternaryLabelColor).opacity(0.5)

    var frameAlignment: Alignment {
        switch align {
        case .center: return .center
        case .trailing: return .trailing
        default: return .leading
        }
    }

    var horizontal: HorizontalAlignment {
        switch align {
        case .center: return .center
        case .trailing: return .trailing
        default: return .leading
        }
    }

    func font(_ size: CGFloat, weight: Font.Weight = .regular) -> Font {
        .system(size: size * scale, weight: weight, design: design)
    }

    func s(_ v: CGFloat) -> CGFloat { v * scale }

    static let bodySize: CGFloat = 16
    static let headingSizes: [CGFloat] = [30, 24, 20, 17, 16, 15]
}

/// What a renderer needs besides the blocks.
struct RenderContext {
    var style: RenderStyle
    var images: ImageStore
    /// Called for a link that isn't a web address: "#anchor" or another file.
    var onLink: (String) -> Void
}

// MARK: - Inlines

enum InlineText {
    /// Inline Markdown as an attributed string, with fonts set per run.
    static func attributed(_ inlines: [Inline], size: CGFloat, weight: Font.Weight = .regular,
                           style: RenderStyle) -> AttributedString {
        var out = AttributedString()
        for x in inlines {
            out.append(run(x, size: size, weight: weight, italic: false, strike: false, link: nil, style: style))
        }
        return out
    }

    private static func run(_ x: Inline, size: CGFloat, weight: Font.Weight, italic: Bool, strike: Bool,
                            link: URL?, style: RenderStyle) -> AttributedString {
        func styled(_ s: String, mono: Bool = false) -> AttributedString {
            var a = AttributedString(s)
            var font: Font = mono
                ? .system(size: size * style.scale * 0.92, weight: weight, design: .monospaced)
                : style.font(size, weight: weight)
            if italic { font = font.italic() }
            // Explicit attribute keys: AppKit and SwiftUI both define these names.
            a[AttributeScopes.SwiftUIAttributes.FontAttribute.self] = font
            if strike { a[AttributeScopes.SwiftUIAttributes.StrikethroughStyleAttribute.self] = .single }
            if let link {
                a[AttributeScopes.FoundationAttributes.LinkAttribute.self] = link
                a[AttributeScopes.SwiftUIAttributes.ForegroundColorAttribute.self] = style.accent
            }
            if mono { a[AttributeScopes.SwiftUIAttributes.BackgroundColorAttribute.self] = style.codeBackground }
            return a
        }
        func children(_ list: [Inline], weight w: Font.Weight, italic i: Bool, strike s: Bool, link l: URL?) -> AttributedString {
            var a = AttributedString()
            for c in list {
                a.append(run(c, size: size, weight: w, italic: i, strike: s, link: l, style: style))
            }
            return a
        }
        switch x {
        case .text(let t): return styled(t)
        case .code(let t): return styled(t, mono: true)
        case .emph(let c): return children(c, weight: weight, italic: true, strike: strike, link: link)
        case .strong(let c): return children(c, weight: .bold, italic: italic, strike: strike, link: link)
        case .strike(let c): return children(c, weight: weight, italic: italic, strike: true, link: link)
        case .link(let href, _, let c):
            return children(c, weight: weight, italic: italic, strike: strike, link: linkURL(href) ?? link)
        case .image(_, let alt, _): return styled(alt.isEmpty ? "[image]" : "[\(alt)]")
        case .softBreak: return styled(" ")
        case .hardBreak: return styled("\n")
        }
    }

    /// A URL for a link target, percent-encoding anything that needs it.
    static func linkURL(_ href: String) -> URL? {
        URL(string: href) ?? href.addingPercentEncoding(withAllowedCharacters: .urlFragmentAllowed).flatMap { URL(string: $0) }
    }
}

// MARK: - Blocks

struct MdBlocksView: View {
    let blocks: [MdBlock]
    let ctx: RenderContext
    var spacing: CGFloat = 12

    var body: some View {
        VStack(alignment: ctx.style.horizontal, spacing: ctx.style.s(spacing)) {
            ForEach(Array(blocks.enumerated()), id: \.offset) { _, block in
                MdBlockView(block: block, ctx: ctx)
            }
        }
    }
}

struct MdBlockView: View {
    let block: MdBlock
    let ctx: RenderContext

    private var style: RenderStyle { ctx.style }

    var body: some View {
        switch block {
        case .heading(let level, let text):
            heading(level, text)
        case .paragraph(let text):
            paragraph(text)
        case .thematicBreak:
            Divider().padding(.vertical, style.s(6))
        case .code(_, let code):
            CodeBlockView(code: code, style: style)
        case .quote(let children, let alert):
            if let alert {
                AlertView(kind: alert, children: children, ctx: ctx)
            } else {
                HStack(alignment: .top, spacing: style.s(12)) {
                    RoundedRectangle(cornerRadius: 1.5).fill(style.secondary.opacity(0.5)).frame(width: 3)
                    MdBlocksView(blocks: children, ctx: dimmed)
                }
                .fixedSize(horizontal: false, vertical: true)
            }
        case .list(let ordered, let start, let items, let tight):
            ListView(ordered: ordered, start: start, items: items, tight: tight, ctx: ctx)
        case .table(let header, let aligns, let rows):
            TableBlockView(header: header, aligns: aligns, rows: rows, ctx: ctx)
        case .html(let raw):
            Unsupported(label: "HTML isn’t shown", raw: raw, style: style)
        case .leaf(let d):
            Unsupported(label: "“\(d.name)” block isn’t shown", raw: nil, style: style)
        case .container(let d, _, _):
            Unsupported(label: "“\(d.name)” block isn’t shown", raw: nil, style: style)
        }
    }

    private var dimmed: RenderContext {
        var c = ctx
        c.style.text = style.secondary
        return c
    }

    @ViewBuilder
    private func heading(_ level: Int, _ text: String) -> some View {
        let size = RenderStyle.headingSizes[Swift.min(Swift.max(level, 1), 6) - 1]
        VStack(alignment: style.horizontal, spacing: style.s(4)) {
            Text(InlineText.attributed(MarkdownInline.parse(text), size: size, weight: level <= 2 ? .bold : .semibold,
                                       style: style))
                .foregroundStyle(style.text)
                .multilineTextAlignment(style.align)
                .frame(maxWidth: .infinity, alignment: style.frameAlignment)
                .padding(.top, style.s(level <= 2 ? 8 : 4))
            if level <= 2 && style.align == .leading {
                Divider()
            }
        }
    }

    @ViewBuilder
    private func paragraph(_ text: String) -> some View {
        let inlines = MarkdownInline.parse(text)
        if let figure = Self.figure(inlines) {
            FigureView(src: figure.src, alt: figure.alt, title: figure.title, ctx: ctx)
        } else {
            Text(InlineText.attributed(inlines, size: RenderStyle.bodySize, style: style))
                .foregroundStyle(style.text)
                .lineSpacing(style.s(3))
                .multilineTextAlignment(style.align)
                .frame(maxWidth: .infinity, alignment: style.frameAlignment)
        }
    }

    /// A paragraph that is only an image is a figure (COMMON §4.3).
    static func figure(_ inlines: [Inline]) -> (src: String, alt: String, title: String?)? {
        let meaningful = inlines.filter {
            if case .text(let t) = $0 { return !isBlank(t) }
            if case .softBreak = $0 { return false }
            return true
        }
        guard meaningful.count == 1, case .image(let src, let alt, let title) = meaningful[0] else { return nil }
        return (src, alt, title)
    }
}

struct FigureView: View {
    let src: String
    let alt: String
    let title: String?
    let ctx: RenderContext

    var body: some View {
        // Reading the revision redraws the figure when the images change.
        let _ = ctx.images.revision
        VStack(spacing: ctx.style.s(6)) {
            if let image = ctx.images.image(src) {
                Image(nsImage: image)
                    .resizable()
                    .scaledToFit()
                    .frame(maxWidth: .infinity)
                    .clipShape(RoundedRectangle(cornerRadius: ctx.style.s(8)))
                    .accessibilityLabel(alt)
            } else {
                VStack(spacing: 6) {
                    Image(systemName: "photo")
                        .font(.system(size: ctx.style.s(28)))
                    Text(alt.isEmpty ? src : alt)
                        .font(ctx.style.font(13))
                        .multilineTextAlignment(.center)
                }
                .foregroundStyle(ctx.style.secondary)
                .frame(maxWidth: .infinity, minHeight: ctx.style.s(120))
                .background(RoundedRectangle(cornerRadius: ctx.style.s(8)).strokeBorder(ctx.style.secondary.opacity(0.4),
                                                                                         style: StrokeStyle(lineWidth: 1, dash: [5, 4])))
                .help("Image not found: \(src)")
            }
            if let title, !title.isEmpty {
                Text(title).font(ctx.style.font(13)).foregroundStyle(ctx.style.secondary)
            }
        }
    }
}

struct CodeBlockView: View {
    let code: String
    let style: RenderStyle

    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            Text(code)
                .font(.system(size: style.s(13), design: .monospaced))
                .foregroundStyle(style.text)
                .fixedSize(horizontal: true, vertical: false)
                .padding(style.s(12))
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: style.s(8)).fill(style.codeBackground))
    }
}

struct AlertView: View {
    let kind: String
    let children: [MdBlock]
    let ctx: RenderContext

    var body: some View {
        let look = Self.look(kind)
        let colour = look.0
        VStack(alignment: .leading, spacing: ctx.style.s(6)) {
            Label(look.2, systemImage: look.1)
                .font(ctx.style.font(14, weight: .semibold))
                .foregroundStyle(colour)
            MdBlocksView(blocks: children, ctx: ctx, spacing: 8)
        }
        .padding(ctx.style.s(12))
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: ctx.style.s(8)).fill(colour.opacity(0.08)))
        .overlay(alignment: .leading) {
            RoundedRectangle(cornerRadius: 2).fill(colour).frame(width: 4)
        }
    }

    static func look(_ kind: String) -> (Color, String, String) {
        switch kind {
        case "TIP": return (.green, "lightbulb", "Tip")
        case "IMPORTANT": return (Brand.inkLight.color, "exclamationmark.bubble", "Important")
        case "WARNING": return (.orange, "exclamationmark.triangle", "Warning")
        case "CAUTION": return (Brand.crimson.color, "exclamationmark.octagon", "Caution")
        default: return (Brand.sky.color, "info.circle", "Note")
        }
    }
}

struct ListView: View {
    let ordered: Bool
    let start: Int
    let items: [ListItem]
    let tight: Bool
    let ctx: RenderContext

    var body: some View {
        VStack(alignment: .leading, spacing: ctx.style.s(tight ? 4 : 10)) {
            ForEach(Array(items.enumerated()), id: \.offset) { i, item in
                HStack(alignment: .firstTextBaseline, spacing: ctx.style.s(8)) {
                    marker(i, item)
                        .frame(minWidth: ctx.style.s(18), alignment: .trailing)
                    MdBlocksView(blocks: item.children, ctx: ctx, spacing: tight ? 4 : 8)
                }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    @ViewBuilder
    private func marker(_ i: Int, _ item: ListItem) -> some View {
        if let done = item.task {
            Image(systemName: done ? "checkmark.square.fill" : "square")
                .font(ctx.style.font(RenderStyle.bodySize))
                .foregroundStyle(done ? ctx.style.accent : ctx.style.secondary)
        } else if ordered {
            Text("\(start + i).")
                .font(ctx.style.font(RenderStyle.bodySize))
                .monospacedDigit()
                .foregroundStyle(ctx.style.secondary)
        } else {
            Text("•")
                .font(ctx.style.font(RenderStyle.bodySize, weight: .bold))
                .foregroundStyle(ctx.style.secondary)
        }
    }
}

struct TableBlockView: View {
    let header: [String]
    let aligns: [Align]
    let rows: [[String]]
    let ctx: RenderContext

    var body: some View {
        ScrollView(.horizontal, showsIndicators: true) {
            Grid(alignment: .leading, horizontalSpacing: ctx.style.s(18), verticalSpacing: ctx.style.s(8)) {
                GridRow {
                    ForEach(Array(header.enumerated()), id: \.offset) { c, cell in
                        self.cell(cell, column: c, weight: .semibold)
                    }
                }
                Divider().gridCellUnsizedAxes(.horizontal)
                ForEach(Array(rows.enumerated()), id: \.offset) { _, row in
                    GridRow {
                        ForEach(Array(row.enumerated()), id: \.offset) { c, cell in
                            self.cell(cell, column: c, weight: .regular)
                        }
                    }
                }
            }
            .padding(ctx.style.s(12))
        }
        .background(RoundedRectangle(cornerRadius: ctx.style.s(8)).strokeBorder(Color(nsColor: .separatorColor)))
    }

    private func cell(_ text: String, column: Int, weight: Font.Weight) -> some View {
        let align: Alignment
        switch column < aligns.count ? aligns[column] : .none {
        case .center: align = .center
        case .right: align = .trailing
        default: align = .leading
        }
        return Text(InlineText.attributed(MarkdownInline.parse(text), size: 15, weight: weight, style: ctx.style))
            .foregroundStyle(ctx.style.text)
            .frame(minWidth: ctx.style.s(40), maxWidth: ctx.style.s(320), alignment: align)
            .fixedSize(horizontal: false, vertical: true)
    }
}

struct Unsupported: View {
    let label: String
    let raw: String?
    let style: RenderStyle

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(label).font(style.font(12, weight: .medium))
            if let raw {
                Text(raw).font(.system(size: style.s(12), design: .monospaced)).lineLimit(4)
            }
        }
        .foregroundStyle(style.secondary)
        .padding(style.s(10))
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: style.s(6)).strokeBorder(style.secondary.opacity(0.35),
                                                                             style: StrokeStyle(lineWidth: 1, dash: [4, 3])))
    }
}
