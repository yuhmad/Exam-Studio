import Foundation
import PDFKit
import Vision
import AppKit

struct OcrJob: Decodable {
    let materialId: String
    let subjectId: String
    let relativePath: String
    let diskPath: String
    let totalPdfPages: Int
    let pages: [Int]
    let dpi: Double?
    let holdPrivacy: Bool?
    let textLayerStatus: String?
    let outputPath: String
}

struct OcrPageResult: Encodable {
    let page: Int
    let widthPx: Int
    let heightPx: Int
    let dpiUsed: Double
    let lineCount: Int
    let charCount: Int
    let avgConfidence: Double
    let minConfidence: Double
    let lowConfidenceLineCount: Int
    let riskFlags: [String]
    let piiRedactionCounts: [String: Int]
    let text: String
    let error: String?
}

struct OcrDocumentResult: Encodable {
    let schemaVersion: String
    let generatedAt: String
    let engine: String
    let languages: [String]
    let materialId: String
    let subjectId: String
    let relativePath: String
    let totalPdfPages: Int
    let textLayerStatus: String
    let holdPrivacy: Bool
    let ocrPageCount: Int
    let ocrPages: [Int]
    let totalChars: Int
    let avgConfidence: Double
    let pagesWithLowConfidence: Int
    let pagesWithMathRisk: Int
    let pagesWithDiagramRisk: Int
    let pagesWithPiiRedacted: Int
    let elapsedSeconds: Double
    let pages: [OcrPageResult]
}

struct SanitizeOutcome {
    let text: String
    let counts: [String: Int]
}

final class PiiRedactor {
    private let emailRe = try! NSRegularExpression(pattern: #"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"#)
    private let phoneRe = try! NSRegularExpression(pattern: #"(?<!\d)(?:\+?84|0)(?:[ .-]?)([35789]\d(?:[ .-]?\d{3,4}){2})(?!\d)"#)
    private let nameAndMssvLineRe = try! NSRegularExpression(pattern: #"(?m)^[^\n]{0,60}\b(20(?:1[4-9]|2[0-6])\d{4})\b[^\n]{0,20}$"#)
    private let mssvRe = try! NSRegularExpression(pattern: #"(?<!\d)(20(?:1[4-9]|2[0-6])\d{4})(?!\d)"#)
    private let hoTenLineRe = try! NSRegularExpression(pattern: #"(?i)(Họ\s*(?:và\s*)?tên\s*[:：]\s*)([^\n]{2,60})"#)
    private let mssvLabelLineRe = try! NSRegularExpression(pattern: #"(?i)(MSSV\s*[:：]\s*|Mã\s*số\s*sinh\s*viên\s*[:：]\s*)([0-9OIl\s]{6,14})"#)
    private let greetingRe = try! NSRegularExpression(pattern: #"(?i)Hi,\s+[^\.\n]{1,40}\.\s+When you submit this form"#)
    private let studocuDlRe = try! NSRegularExpression(pattern: #"(?i)Downloaded by\s+[^\n]{1,80}"#)
    private let queryTokenRe = try! NSRegularExpression(pattern: #"(?i)(attempt=\d+|cmid=\d+|fbclid=[A-Za-z0-9_-]+|id=[A-Za-z0-9_-]{12,})"#)

    private func isLikelyDate(_ s: String) -> Bool {
        guard s.count == 8 else { return false }
        let mmIdx = s.index(s.startIndex, offsetBy: 4)
        let ddIdx = s.index(s.startIndex, offsetBy: 6)
        guard let mm = Int(s[mmIdx..<ddIdx]), let dd = Int(s[ddIdx...]) else { return false }
        return (1...12).contains(mm) && (1...31).contains(dd)
    }

    private func apply(_ re: NSRegularExpression, to input: String, replacement: String, key: String, counts: inout [String: Int]) -> String {
        let range = NSRange(input.startIndex..., in: input)
        let matches = re.numberOfMatches(in: input, range: range)
        if matches > 0 {
            counts[key, default: 0] += matches
            return re.stringByReplacingMatches(in: input, range: range, withTemplate: replacement)
        }
        return input
    }

    func sanitize(_ raw: String, holdPrivacy: Bool) -> SanitizeOutcome {
        var s = raw
        var counts: [String: Int] = [:]

        s = apply(emailRe, to: s, replacement: "[REDACTED_EMAIL]", key: "email", counts: &counts)
        s = apply(greetingRe, to: s, replacement: "Hi, [REDACTED_USER]. When you submit this form", key: "form_greeting", counts: &counts)
        s = apply(studocuDlRe, to: s, replacement: "[REDACTED_DOWNLOADER]", key: "studocu_downloader", counts: &counts)
        s = apply(queryTokenRe, to: s, replacement: "[REDACTED_PARAM]", key: "url_param", counts: &counts)

        // Handwritten/form "Họ và tên: <name>" lines (skip blank dot lines)
        let htMatches = hoTenLineRe.matches(in: s, range: NSRange(s.startIndex..., in: s)).reversed()
        for m in htMatches {
            guard let fullRange = Range(m.range, in: s),
                  let labelRange = Range(m.range(at: 1), in: s),
                  let valRange = Range(m.range(at: 2), in: s) else { continue }
            let val = String(s[valRange]).trimmingCharacters(in: CharacterSet(charactersIn: " .…_-\t"))
            let lower = val.lowercased()
            if val.count >= 2 && !lower.hasPrefix("mã") && !lower.hasPrefix("mssv") && !lower.hasPrefix("họ") {
                s.replaceSubrange(fullRange, with: "\(s[labelRange])[REDACTED_STUDENT_NAME]")
                counts["student_name_header", default: 0] += 1
            }
        }

        // Labeled MSSV line
        s = apply(mssvLabelLineRe, to: s, replacement: "$1[REDACTED_MSSV]", key: "mssv_label", counts: &counts)

        // Moodle navigation header line with "<Student Name> <8-digit MSSV>"
        let nmMatches = nameAndMssvLineRe.matches(in: s, range: NSRange(s.startIndex..., in: s)).reversed()
        for m in nmMatches {
            guard let fullRange = Range(m.range, in: s),
                  let idRange = Range(m.range(at: 1), in: s) else { continue }
            let idStr = String(s[idRange])
            if isLikelyDate(idStr) { continue }
            let lineStr = String(s[fullRange])
            // If line looks like a short name + MSSV (<= 6 words, alphabetic characters before MSSV)
            let prefix = String(lineStr[..<lineStr.range(of: idStr)!.lowerBound]).trimmingCharacters(in: .whitespaces)
            let hasLetters = prefix.rangeOfCharacter(from: .letters) != nil
            let wordCount = prefix.split(separator: " ").count
            if hasLetters && wordCount >= 1 && wordCount <= 6 && !prefix.lowercased().contains("câu") && !prefix.lowercased().contains("question") {
                s.replaceSubrange(fullRange, with: "[REDACTED_STUDENT_NAME_AND_MSSV]")
                counts["student_name_and_mssv", default: 0] += 1
            }
        }

        // Any remaining standalone 8-digit HUST MSSV
        let idMatches = mssvRe.matches(in: s, range: NSRange(s.startIndex..., in: s)).reversed()
        for m in idMatches {
            guard let r = Range(m.range(at: 1), in: s) else { continue }
            let val = String(s[r])
            if !isLikelyDate(val) {
                s.replaceSubrange(r, with: "[REDACTED_MSSV]")
                counts["mssv_8digit", default: 0] += 1
            }
        }

        // Vietnamese 10-digit mobile phones
        let phMatches = phoneRe.matches(in: s, range: NSRange(s.startIndex..., in: s)).reversed()
        for m in phMatches {
            guard let r = Range(m.range, in: s) else { continue }
            let digits = String(s[r]).filter { $0.isNumber }
            let norm = digits.hasPrefix("84") ? "0" + digits.dropFirst(2) : digits
            let dummy: Set<String> = ["0123456789", "0987654321", "0912345678", "0901234567", "0900000000"]
            if norm.count == 10 && !dummy.contains(norm) {
                s.replaceSubrange(r, with: "[REDACTED_PHONE]")
                counts["vn_phone", default: 0] += 1
            }
        }

        // Extra pass on handwritten HOLD_PRIVACY split lines where Vision puts name on next line after "Họ và tên"
        if holdPrivacy {
            let rawLines = s.components(separatedBy: "\n")
            var outLines: [String] = []
            var skipNextName = 0
            for ln in rawLines {
                let low = ln.lowercased().trimmingCharacters(in: .whitespaces)
                if skipNextName > 0 {
                    if !low.hasPrefix("mssv") && !low.hasPrefix("học phần") && !low.hasPrefix("mã") && !low.hasPrefix("ngày") && !low.hasPrefix("câu") && ln.count <= 32 {
                        outLines.append("[REDACTED_STUDENT_NAME]")
                        counts["student_name_split_line", default: 0] += 1
                        skipNextName -= 1
                        continue
                    } else {
                        skipNextName = 0
                    }
                }
                if (low.hasPrefix("họ và tên") || low.hasPrefix("họ tên") || low.contains("họ và tên :")) && !ln.contains("[REDACTED_STUDENT_NAME]") {
                    let afterColon = ln.components(separatedBy: ":").dropFirst().joined(separator: ":").trimmingCharacters(in: CharacterSet(charactersIn: " .…_-"))
                    if afterColon.isEmpty || afterColon.count < 4 {
                        outLines.append("Họ và tên: [REDACTED_STUDENT_NAME]")
                        skipNextName = 1
                    } else {
                        outLines.append("Họ và tên: [REDACTED_STUDENT_NAME]")
                        skipNextName = 1
                    }
                    counts["student_name_header", default: 0] += 1
                } else {
                    outLines.append(ln)
                }
            }
            s = outLines.joined(separator: "\n")
        }

        return SanitizeOutcome(text: s, counts: counts)
    }
}

let mathRiskRe = try! NSRegularExpression(
    pattern: #"(?i)([∑∫√∂λθσμΣ∏≤≥≠≈∈±×÷]|\b(?:argmax|argmin|softmax|sigmoid|entropy|gini|gradient|euclidean|manhattan|mahalanobis|bayes|pca|svd|eigen|covariance|variance|rmse|mse|mae|f1|precision|recall|roc|auc|svm|margin|kernel|kmeans|k-means|log2|ln\(|exp\(|p\([a-z]|[xyz]\d?\s*=|\(\s*-?\d+(?:[.,]\d+)?\s*[;,]\s*-?\d+))"#
)
let diagramRiskRe = try! NSRegularExpression(
    pattern: #"(?i)(biểu đồ|sơ đồ|hình vẽ|hình bên|hình dưới|hình sau|mô hình sau|sau đây|dưới đây|use\s*case|usecase|include|extend|sequence|activity|state\s*machine|class\s*diagram|deployment|collaboration|erd|dfd|uml|cây quyết định|decision tree|neural|perceptron|network|đồ thị|cfg|1\.\.\*|0\.\.\*|0\.\.1)"#
)

struct ObsLine {
    let text: String
    let conf: Double
    let topY: CGFloat    // 0 = top, 1 = bottom
    let leftX: CGFloat
    let height: CGFloat
}

func sortObservationsReadingOrder(_ raw: [ObsLine]) -> [String] {
    guard !raw.isEmpty else { return [] }
    let sortedY = raw.sorted { $0.topY < $1.topY }
    var rows: [[ObsLine]] = []
    for item in sortedY {
        if var lastRow = rows.popLast() {
            let refY = lastRow.map(\.topY).reduce(0, +) / CGFloat(lastRow.count)
            let refH = max(0.008, lastRow.map(\.height).reduce(0, +) / CGFloat(lastRow.count))
            if abs(item.topY - refY) <= refH * 0.55 {
                lastRow.append(item)
                rows.append(lastRow)
            } else {
                rows.append(lastRow)
                rows.append([item])
            }
        } else {
            rows.append([item])
        }
    }
    return rows.map { row in
        row.sorted { $0.leftX < $1.leftX }
            .map(\.text)
            .joined(separator: "  ")
    }
}

func round4(_ v: Double) -> Double {
    (v * 10000.0).rounded() / 10000.0
}

func ocrSinglePage(doc: PDFDocument, pageNum1: Int, targetDpi: Double, holdPrivacy: Bool, redactor: PiiRedactor, languages: [String]) -> OcrPageResult {
    return autoreleasepool {
        guard pageNum1 >= 1, pageNum1 <= doc.pageCount, let page = doc.page(at: pageNum1 - 1) else {
            return OcrPageResult(
                page: pageNum1, widthPx: 0, heightPx: 0, dpiUsed: 0,
                lineCount: 0, charCount: 0, avgConfidence: 0, minConfidence: 0,
                lowConfidenceLineCount: 0, riskFlags: ["PAGE_OPEN_FAILED"],
                piiRedactionCounts: [:], text: "", error: "invalid_page_index"
            )
        }
        let bounds = page.bounds(for: .cropBox)
        let media = page.bounds(for: .mediaBox)
        let box = (bounds.width > 1 && bounds.height > 1) ? bounds : media
        let maxDimPt = max(box.width, box.height, 1.0)
        let requestedScale = CGFloat(targetDpi / 72.0)
        let maxPx: CGFloat = 2400.0
        let scale = min(requestedScale, maxPx / maxDimPt)
        let dpiUsed = round4(Double(scale * 72.0))
        let w = max(1, Int((box.width * scale).rounded()))
        let h = max(1, Int((box.height * scale).rounded()))

        guard let cs = CGColorSpace(name: CGColorSpace.sRGB),
              let ctx = CGContext(
                data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0,
                space: cs, bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue
              ) else {
            return OcrPageResult(
                page: pageNum1, widthPx: w, heightPx: h, dpiUsed: dpiUsed,
                lineCount: 0, charCount: 0, avgConfidence: 0, minConfidence: 0,
                lowConfidenceLineCount: 0, riskFlags: ["RENDER_CTX_FAILED"],
                piiRedactionCounts: [:], text: "", error: "cgcontext_alloc_failed"
            )
        }
        ctx.setFillColor(red: 1.0, green: 1.0, blue: 1.0, alpha: 1.0)
        ctx.fill(CGRect(x: 0, y: 0, width: w, height: h))
        ctx.interpolationQuality = .high
        ctx.scaleBy(x: scale, y: scale)
        ctx.translateBy(x: -box.origin.x, y: -box.origin.y)
        page.draw(with: .cropBox, to: ctx)

        guard let cgImg = ctx.makeImage() else {
            return OcrPageResult(
                page: pageNum1, widthPx: w, heightPx: h, dpiUsed: dpiUsed,
                lineCount: 0, charCount: 0, avgConfidence: 0, minConfidence: 0,
                lowConfidenceLineCount: 0, riskFlags: ["IMAGE_CREATE_FAILED"],
                piiRedactionCounts: [:], text: "", error: "cgimage_failed"
            )
        }

        let req = VNRecognizeTextRequest()
        req.recognitionLevel = .accurate
        req.recognitionLanguages = languages
        req.usesLanguageCorrection = true

        let handler = VNImageRequestHandler(cgImage: cgImg, options: [:])
        do {
            try handler.perform([req])
            let results = req.results ?? []
            var obs: [ObsLine] = []
            obs.reserveCapacity(results.count)
            var confs: [Double] = []
            confs.reserveCapacity(results.count)
            for r in results {
                guard let cand = r.topCandidates(1).first else { continue }
                let str = cand.string.trimmingCharacters(in: .whitespacesAndNewlines)
                if str.isEmpty { continue }
                let conf = Double(cand.confidence)
                confs.append(conf)
                let bb = r.boundingBox
                obs.append(ObsLine(
                    text: str,
                    conf: conf,
                    topY: 1.0 - bb.midY,
                    leftX: bb.minX,
                    height: bb.height
                ))
            }
            let orderedLines = sortObservationsReadingOrder(obs)
            let joinedRaw = orderedLines.joined(separator: "\n")
            let sanitized = redactor.sanitize(joinedRaw, holdPrivacy: holdPrivacy)
            let finalText = sanitized.text
            let avgConf = confs.isEmpty ? 0.0 : round4(confs.reduce(0, +) / Double(confs.count))
            let minConf = confs.isEmpty ? 0.0 : round4(confs.min() ?? 0.0)
            let lowConfCount = confs.filter { $0 < 0.70 }.count

            var flags: [String] = []
            if finalText.count < 40 { flags.append("SPARSE_TEXT") }
            if !confs.isEmpty && avgConf < 0.78 { flags.append("LOW_CONFIDENCE") }
            let nsRange = NSRange(finalText.startIndex..., in: finalText)
            if mathRiskRe.firstMatch(in: finalText, range: nsRange) != nil {
                flags.append("MATH_FORMULA_RISK")
            }
            if diagramRiskRe.firstMatch(in: finalText, range: nsRange) != nil {
                flags.append("DIAGRAM_OR_UML_RISK")
            }
            if !sanitized.counts.isEmpty { flags.append("PII_REDACTED") }
            if holdPrivacy { flags.append("HOLD_PRIVACY_SOURCE") }

            return OcrPageResult(
                page: pageNum1,
                widthPx: w,
                heightPx: h,
                dpiUsed: dpiUsed,
                lineCount: orderedLines.count,
                charCount: finalText.count,
                avgConfidence: avgConf,
                minConfidence: minConf,
                lowConfidenceLineCount: lowConfCount,
                riskFlags: flags,
                piiRedactionCounts: sanitized.counts,
                text: finalText,
                error: nil
            )
        } catch {
            return OcrPageResult(
                page: pageNum1, widthPx: w, heightPx: h, dpiUsed: dpiUsed,
                lineCount: 0, charCount: 0, avgConfidence: 0, minConfidence: 0,
                lowConfidenceLineCount: 0, riskFlags: ["OCR_ERROR"],
                piiRedactionCounts: [:], text: "", error: "\(error)"
            )
        }
    }
}

// MARK: - CLI Entry
var jobJsonPath: String?
var skipExisting = false
var args = Array(CommandLine.arguments.dropFirst())
var idx = 0
while idx < args.count {
    let a = args[idx]
    if a == "--job-json", idx + 1 < args.count {
        jobJsonPath = args[idx + 1]
        idx += 2
    } else if a == "--skip-existing" {
        skipExisting = true
        idx += 1
    } else if a == "--help" || a == "-h" {
        print("Usage: ocr_pages --job-json <jobs.json> [--skip-existing]")
        exit(0)
    } else {
        fputs("Unknown arg: \(a)\n", stderr)
        exit(2)
    }
}

guard let jpath = jobJsonPath else {
    fputs("ERROR: --job-json <path> is required\n", stderr)
    exit(2)
}

guard let jobData = try? Data(contentsOf: URL(fileURLWithPath: jpath)),
      let jobs = try? JSONDecoder().decode([OcrJob].self, from: jobData) else {
    fputs("ERROR: Could not read/decode job JSON at \(jpath)\n", stderr)
    exit(2)
}

let languages = ["vi-VT", "en-US"]
let redactor = PiiRedactor()
let encoder = JSONEncoder()
encoder.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
let iso = ISO8601DateFormatter()
let fm = FileManager.default

var totalDonePages = 0
let globalStart = Date()

for job in jobs {
    let outUrl = URL(fileURLWithPath: job.outputPath)
    if skipExisting && fm.fileExists(atPath: job.outputPath) {
        print("SKIP \(job.materialId) (exists: \(job.outputPath))")
        fflush(stdout)
        continue
    }
    try? fm.createDirectory(at: outUrl.deletingLastPathComponent(), withIntermediateDirectories: true)

    let jobStart = Date()
    let dpi = job.dpi ?? 190.0
    let holdPrivacy = job.holdPrivacy ?? false
    guard let doc = PDFDocument(url: URL(fileURLWithPath: job.diskPath)) else {
        fputs("ERROR: Failed to open PDF for \(job.materialId) at \(job.diskPath)\n", stderr)
        exit(1)
    }

    var pageResults: [OcrPageResult] = []
    pageResults.reserveCapacity(job.pages.count)
    for pg in job.pages {
        let pr = ocrSinglePage(
            doc: doc,
            pageNum1: pg,
            targetDpi: dpi,
            holdPrivacy: holdPrivacy,
            redactor: redactor,
            languages: languages
        )
        pageResults.append(pr)
        totalDonePages += 1
    }

    let elapsed = round4(Date().timeIntervalSince(jobStart))
    let nonEmptyConfs = pageResults.filter { $0.lineCount > 0 }.map(\.avgConfidence)
    let docAvgConf = nonEmptyConfs.isEmpty ? 0.0 : round4(nonEmptyConfs.reduce(0, +) / Double(nonEmptyConfs.count))
    let totalChars = pageResults.map(\.charCount).reduce(0, +)
    let lowConfPages = pageResults.filter { $0.riskFlags.contains("LOW_CONFIDENCE") }.count
    let mathPages = pageResults.filter { $0.riskFlags.contains("MATH_FORMULA_RISK") }.count
    let diagPages = pageResults.filter { $0.riskFlags.contains("DIAGRAM_OR_UML_RISK") }.count
    let piiPages = pageResults.filter { $0.riskFlags.contains("PII_REDACTED") }.count

    let docRes = OcrDocumentResult(
        schemaVersion: "1.0.0",
        generatedAt: iso.string(from: Date()),
        engine: "Apple Vision VNRecognizeTextRequest (.accurate, PDFKit raster)",
        languages: languages,
        materialId: job.materialId,
        subjectId: job.subjectId,
        relativePath: job.relativePath,
        totalPdfPages: job.totalPdfPages,
        textLayerStatus: job.textLayerStatus ?? "SCANNED_IMAGE_ONLY",
        holdPrivacy: holdPrivacy,
        ocrPageCount: pageResults.count,
        ocrPages: job.pages,
        totalChars: totalChars,
        avgConfidence: docAvgConf,
        pagesWithLowConfidence: lowConfPages,
        pagesWithMathRisk: mathPages,
        pagesWithDiagramRisk: diagPages,
        pagesWithPiiRedacted: piiPages,
        elapsedSeconds: elapsed,
        pages: pageResults
    )

    let encoded = try! encoder.encode(docRes)
    try! encoded.write(to: outUrl, options: [.atomic])
    print("OK \(job.materialId) | pages=\(pageResults.count)/\(job.totalPdfPages) | chars=\(totalChars) | avgConf=\(docAvgConf) | lowConf=\(lowConfPages) | math=\(mathPages) | diag=\(diagPages) | piiRedacted=\(piiPages) | \(elapsed)s")
    fflush(stdout)
}

let totalElapsed = round4(Date().timeIntervalSince(globalStart))
print("ALL_DONE | jobs=\(jobs.count) | pages=\(totalDonePages) | elapsed=\(totalElapsed)s")
