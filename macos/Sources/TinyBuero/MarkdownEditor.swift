import AppKit
import SwiftUI

// The Markdown editor: an NSTextView sized by SwiftUI to the width it is
// offered and the height of its text (the approach QDVC Response Letter
// uses for its editors), with the Format menu's commands, list continuation
// on Return, Escape and ⌘Return to finish, and its own undo history while
// typing (the document's undo history gets the finished change).

/// The text view, with the Format menu's actions. They reach it through the
/// responder chain (Platform.send) while it has the focus.
final class MarkdownTextView: NSTextView {
    var onFinish: (() -> Void)?

    // MARK: Finishing

    override func cancelOperation(_ sender: Any?) {
        if let onFinish { onFinish() } else { super.cancelOperation(sender) }
    }

    override func keyDown(with event: NSEvent) {
        let mods = event.modifierFlags.intersection(.deviceIndependentFlagsMask)
        if (event.keyCode == 36 || event.keyCode == 76) && mods == .command, let onFinish {
            onFinish()
            return
        }
        super.keyDown(with: event)
    }

    // MARK: Lists continue on Return

    private static let listPrefix = try! NSRegularExpression(
        pattern: "^([ \\t]*)(?:([-+*])( \\[[ xX]\\])?|([0-9]{1,9})([.)])|(>))[ \\t]+")

    override func insertNewline(_ sender: Any?) {
        let ns = string as NSString
        let caret = selectedRange()
        let lineRange = ns.lineRange(for: NSRange(location: caret.location, length: 0))
        var line = ns.substring(with: lineRange)
        if line.hasSuffix("\n") { line.removeLast() }
        let lineNS = line as NSString
        guard caret.length == 0,
              let m = Self.listPrefix.firstMatch(in: line, range: NSRange(location: 0, length: lineNS.length)) else {
            super.insertNewline(sender)
            return
        }
        let prefix = lineNS.substring(with: m.range)
        if lineNS.length == m.range.length {
            // An empty item: Return ends the list.
            insertText("", replacementRange: NSRange(location: lineRange.location, length: lineNS.length))
            return
        }
        var next = prefix
        let num = m.range(at: 4)
        if num.location != NSNotFound, let n = Int(lineNS.substring(with: num)) {
            let indent = lineNS.substring(with: m.range(at: 1))
            next = indent + String(n + 1) + lineNS.substring(with: m.range(at: 5)) + " "
        } else if m.range(at: 3).location != NSNotFound {
            // A task item continues with an empty box.
            let indent = lineNS.substring(with: m.range(at: 1))
            next = indent + lineNS.substring(with: m.range(at: 2)) + " [ ] "
        }
        insertText("\n" + next, replacementRange: caret)
    }

    // MARK: Format menu

    /// Wraps the selection in `marker` (or unwraps it), e.g. `**bold**`.
    func toggleWrap(_ marker: String, placeholder: String) {
        let ns = string as NSString
        let sel = selectedRange()
        let m = (marker as NSString).length
        // Already wrapped just outside the selection: unwrap.
        if sel.location >= m, sel.location + sel.length + m <= ns.length,
           ns.substring(with: NSRange(location: sel.location - m, length: m)) == marker,
           ns.substring(with: NSRange(location: sel.location + sel.length, length: m)) == marker {
            let inner = ns.substring(with: sel)
            insertText(inner, replacementRange: NSRange(location: sel.location - m, length: sel.length + 2 * m))
            setSelectedRange(NSRange(location: sel.location - m, length: (inner as NSString).length))
            return
        }
        let inner = sel.length > 0 ? ns.substring(with: sel) : placeholder
        insertText(marker + inner + marker, replacementRange: sel)
        setSelectedRange(NSRange(location: sel.location + m, length: (inner as NSString).length))
    }

    /// Sets each selected line's block prefix: a heading level, a list, a quote.
    func setLinePrefix(_ prefix: String, toggle: Bool) {
        let ns = string as NSString
        let range = ns.lineRange(for: selectedRange())
        let block = ns.substring(with: range)
        let strip = try! NSRegularExpression(pattern: "^(#{1,6} |[-+*] \\[[ xX]\\] |[-+*] |[0-9]{1,9}[.)] |> ?)")
        var lines = block.components(separatedBy: "\n")
        let trailing = lines.last == ""
        if trailing { lines.removeLast() }
        let allHave = !lines.isEmpty && lines.allSatisfy { $0.hasPrefix(prefix) }
        var number = 1
        let out = lines.map { line -> String in
            let l = line as NSString
            let bare: String
            if let m = strip.firstMatch(in: line, range: NSRange(location: 0, length: l.length)) {
                bare = l.substring(from: m.range.length)
            } else {
                bare = line
            }
            if toggle && allHave { return bare }
            if prefix == "1. " {
                defer { number += 1 }
                return "\(number). " + bare
            }
            return prefix + bare
        }
        let joined = out.joined(separator: "\n") + (trailing ? "\n" : "")
        insertText(joined, replacementRange: range)
        setSelectedRange(NSRange(location: range.location, length: (joined as NSString).length - (trailing ? 1 : 0)))
    }

    @objc func tbBold(_ sender: Any?) { toggleWrap("**", placeholder: "bold text") }
    @objc func tbItalic(_ sender: Any?) { toggleWrap("*", placeholder: "italic text") }
    @objc func tbStrikethrough(_ sender: Any?) { toggleWrap("~~", placeholder: "struck text") }
    @objc func tbCode(_ sender: Any?) { toggleWrap("`", placeholder: "code") }

    @objc func tbLink(_ sender: Any?) {
        let ns = string as NSString
        let sel = selectedRange()
        let label = sel.length > 0 ? ns.substring(with: sel) : "link text"
        let pasted = NSPasteboard.general.string(forType: .string)?.trimmingCharacters(in: .whitespacesAndNewlines)
        let url = (pasted.flatMap { URL(string: $0) }?.scheme != nil) ? pasted! : "https://"
        let text = "[\(label)](\(url))"
        insertText(text, replacementRange: sel)
        // Select the address, ready to type or paste over it.
        let start = sel.location + (label as NSString).length + 3
        setSelectedRange(NSRange(location: start, length: (url as NSString).length))
    }

    @objc func tbHeading1(_ sender: Any?) { setLinePrefix("# ", toggle: false) }
    @objc func tbHeading2(_ sender: Any?) { setLinePrefix("## ", toggle: false) }
    @objc func tbHeading3(_ sender: Any?) { setLinePrefix("### ", toggle: false) }
    @objc func tbBody(_ sender: Any?) { setLinePrefix("", toggle: false) }
    @objc func tbBullets(_ sender: Any?) { setLinePrefix("- ", toggle: true) }
    @objc func tbNumbers(_ sender: Any?) { setLinePrefix("1. ", toggle: true) }
    @objc func tbChecklist(_ sender: Any?) { setLinePrefix("- [ ] ", toggle: true) }
    @objc func tbQuote(_ sender: Any?) { setLinePrefix("> ", toggle: true) }
}

/// The height a text view needs to show all its text at `width`.
@MainActor
func fittingHeight(of tv: NSTextView, width: CGFloat) -> CGFloat {
    guard let lm = tv.layoutManager, let tc = tv.textContainer else { return 0 }
    let inset = tv.textContainerInset
    let lineWidth = Swift.max(1, width - 2 * inset.width)
    if abs(tc.containerSize.width - lineWidth) > 0.5 {
        tc.containerSize = NSSize(width: lineWidth, height: CGFloat.greatestFiniteMagnitude)
    }
    lm.ensureLayout(for: tc)
    let used = lm.usedRect(for: tc)
    let extra = lm.extraLineFragmentRect
    let line = (tv.font?.pointSize ?? 13) * 1.4
    return ceil(Swift.max(used.maxY, extra.maxY, line) + 2 * inset.height)
}

/// A Markdown source editor, as tall as its text.
struct MarkdownEditor: NSViewRepresentable {
    var text: String
    var font: NSFont
    var editable = true
    /// Focus the editor when it appears (and select everything, for a placeholder).
    var autofocus = false
    var selectAll = false
    var minHeight: CGFloat = 0
    var onChange: (String) -> Void
    /// Escape or ⌘Return.
    var onFinish: (() -> Void)?

    func makeCoordinator() -> Coordinator { Coordinator() }

    func makeNSView(context: Context) -> MarkdownTextView {
        let storage = NSTextStorage()
        let layout = NSLayoutManager()
        storage.addLayoutManager(layout)
        let container = NSTextContainer(size: NSSize(width: 0, height: CGFloat.greatestFiniteMagnitude))
        container.widthTracksTextView = true
        layout.addTextContainer(container)
        let tv = MarkdownTextView(frame: .zero, textContainer: container)
        tv.minSize = .zero
        tv.maxSize = NSSize(width: CGFloat.greatestFiniteMagnitude, height: CGFloat.greatestFiniteMagnitude)
        tv.isHorizontallyResizable = false
        // Sized by SwiftUI from sizeThatFits, not by itself.
        tv.isVerticallyResizable = false
        tv.autoresizingMask = []
        tv.textContainerInset = NSSize(width: 4, height: 6)
        tv.drawsBackground = false
        tv.isRichText = false
        tv.importsGraphics = false
        tv.allowsUndo = true
        tv.usesFindBar = true
        tv.isIncrementalSearchingEnabled = true
        tv.isContinuousSpellCheckingEnabled = true
        tv.isAutomaticQuoteSubstitutionEnabled = false
        tv.isAutomaticDashSubstitutionEnabled = false
        tv.isAutomaticTextReplacementEnabled = false
        tv.smartInsertDeleteEnabled = false
        tv.delegate = context.coordinator
        tv.isEditable = editable
        tv.isSelectable = true
        context.coordinator.parent = self
        tv.onFinish = onFinish.map { finish in { finish() } }
        context.coordinator.load(text, into: tv, font: font)
        if autofocus {
            let selectEverything = selectAll
            DispatchQueue.main.async {
                tv.window?.makeFirstResponder(tv)
                if selectEverything {
                    tv.selectAll(nil)
                } else {
                    tv.setSelectedRange(NSRange(location: (tv.string as NSString).length, length: 0))
                }
            }
        }
        return tv
    }

    func sizeThatFits(_ proposal: ProposedViewSize, nsView: MarkdownTextView, context: Context) -> CGSize? {
        let width = proposal.width.flatMap { $0.isFinite ? $0 : nil } ?? 400
        return CGSize(width: width, height: Swift.max(minHeight, fittingHeight(of: nsView, width: width)))
    }

    func updateNSView(_ tv: MarkdownTextView, context: Context) {
        context.coordinator.parent = self
        tv.onFinish = onFinish.map { finish in { finish() } }
        if tv.isEditable != editable { tv.isEditable = editable }
        if text != context.coordinator.lastText || font != tv.font {
            context.coordinator.load(text, into: tv, font: font)
        }
    }

    static func dismantleNSView(_ tv: MarkdownTextView, coordinator: Coordinator) {
        coordinator.undo.removeAllActions()
    }

    @MainActor
    final class Coordinator: NSObject, NSTextViewDelegate {
        var parent: MarkdownEditor?
        let undo = UndoManager()
        var lastText = ""
        var loading = false

        func load(_ text: String, into tv: NSTextView, font: NSFont) {
            loading = true
            defer { loading = false }
            let selection = tv.selectedRange()
            tv.string = text
            tv.font = font
            let style = NSMutableParagraphStyle()
            style.lineHeightMultiple = 1.15
            let attrs: [NSAttributedString.Key: Any] = [.font: font, .foregroundColor: NSColor.labelColor, .paragraphStyle: style]
            tv.textStorage?.setAttributes(attrs, range: NSRange(location: 0, length: (text as NSString).length))
            tv.typingAttributes = attrs
            tv.setSelectedRange(NSRange(location: Swift.min(selection.location, (text as NSString).length), length: 0))
            lastText = text
        }

        func undoManager(for view: NSTextView) -> UndoManager? { undo }

        func textDidChange(_ notification: Notification) {
            guard !loading, let tv = notification.object as? NSTextView else { return }
            lastText = tv.string
            parent?.onChange(tv.string)
        }
    }
}
