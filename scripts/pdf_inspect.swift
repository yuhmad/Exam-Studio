import Foundation
import PDFKit

struct PdfInspectResult: Encodable {
    let path: String
    let opened: Bool
    let error: String?
    let isEncrypted: Bool
    let isLocked: Bool
    let allowsCopying: Bool
    let allowsPrinting: Bool
    let majorVersion: Int
    let minorVersion: Int
    let pageCount: Int
    let metadata: [String: String]
    let pageTexts: [String]
    let nilPageIndices: [Int]
    let outlineCount: Int
}

func extractMetadata(_ doc: PDFDocument) -> [String: String] {
    var result: [String: String] = [:]
    guard let attrs = doc.documentAttributes else { return result }
    let keys: [(PDFDocumentAttribute, String)] = [
        (.titleAttribute, "title"),
        (.authorAttribute, "author"),
        (.subjectAttribute, "subject"),
        (.creatorAttribute, "creator"),
        (.producerAttribute, "producer"),
        (.keywordsAttribute, "keywords"),
        (.creationDateAttribute, "creationDate"),
        (.modificationDateAttribute, "modificationDate"),
    ]
    let iso = ISO8601DateFormatter()
    for (attr, name) in keys {
        if let val = attrs[attr] {
            if let s = val as? String {
                let trimmed = s.trimmingCharacters(in: .whitespacesAndNewlines)
                if !trimmed.isEmpty {
                    result[name] = trimmed
                }
            } else if let arr = val as? [String] {
                let joined = arr.map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }
                    .filter { !$0.isEmpty }
                    .joined(separator: ", ")
                if !joined.isEmpty {
                    result[name] = joined
                }
            } else if let dt = val as? Date {
                result[name] = iso.string(from: dt)
            }
        }
    }
    return result
}

func countOutline(_ node: PDFOutline?) -> Int {
    guard let node = node else { return 0 }
    var total = 0
    for i in 0..<node.numberOfChildren {
        if let child = node.child(at: i) {
            total += 1 + countOutline(child)
        }
    }
    return total
}

func inspectPdf(path: String) -> PdfInspectResult {
    return autoreleasepool {
        let url = URL(fileURLWithPath: path)
        guard FileManager.default.fileExists(atPath: path) else {
            return PdfInspectResult(
                path: path, opened: false, error: "file_not_found",
                isEncrypted: false, isLocked: false, allowsCopying: false, allowsPrinting: false,
                majorVersion: 0, minorVersion: 0, pageCount: 0,
                metadata: [:], pageTexts: [], nilPageIndices: [], outlineCount: 0
            )
        }
        guard let doc = PDFDocument(url: url) else {
            return PdfInspectResult(
                path: path, opened: false, error: "pdfkit_open_failed",
                isEncrypted: false, isLocked: false, allowsCopying: false, allowsPrinting: false,
                majorVersion: 0, minorVersion: 0, pageCount: 0,
                metadata: [:], pageTexts: [], nilPageIndices: [], outlineCount: 0
            )
        }
        let count = doc.pageCount
        var texts: [String] = []
        texts.reserveCapacity(count)
        var nilPages: [Int] = []
        for i in 0..<count {
            autoreleasepool {
                if let page = doc.page(at: i) {
                    texts.append(page.string ?? "")
                } else {
                    nilPages.append(i + 1)
                    texts.append("")
                }
            }
        }
        return PdfInspectResult(
            path: path,
            opened: true,
            error: nil,
            isEncrypted: doc.isEncrypted,
            isLocked: doc.isLocked,
            allowsCopying: doc.allowsCopying,
            allowsPrinting: doc.allowsPrinting,
            majorVersion: doc.majorVersion,
            minorVersion: doc.minorVersion,
            pageCount: count,
            metadata: extractMetadata(doc),
            pageTexts: texts,
            nilPageIndices: nilPages,
            outlineCount: countOutline(doc.outlineRoot)
        )
    }
}

let encoder = JSONEncoder()
encoder.outputFormatting = [.withoutEscapingSlashes]

var paths: [String] = []
if CommandLine.arguments.count > 1 {
    if CommandLine.arguments[1] == "--stdin-json" {
        let data = FileHandle.standardInput.readDataToEndOfFile()
        if let arr = try? JSONDecoder().decode([String].self, from: data) {
            paths = arr
        } else {
            fputs("ERROR: Invalid JSON array on stdin\n", stderr)
            exit(2)
        }
    } else {
        paths = Array(CommandLine.arguments.dropFirst())
    }
} else {
    while let line = readLine() {
        let trimmed = line.trimmingCharacters(in: .newlines)
        if !trimmed.isEmpty {
            paths.append(trimmed)
        }
    }
}

let stdout = FileHandle.standardOutput
let newline = Data([0x0A])

for path in paths {
    autoreleasepool {
        let res = inspectPdf(path: path)
        if let data = try? encoder.encode(res) {
            stdout.write(data)
            stdout.write(newline)
        } else {
            fputs("ERROR: Failed to encode result for \(path)\n", stderr)
        }
    }
}
