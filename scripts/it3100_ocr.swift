import Foundation
import PDFKit
import Vision
import AppKit

struct OcrTask: Decodable {
    let materialId: String
    let diskPath: String
    let isImage: Bool
    let pages: [Int] // 1-based for PDF, [1] for image
    let outputPath: String
}

struct PageOcrOut: Encodable {
    let page: Int
    let widthPx: Int
    let heightPx: Int
    let lineCount: Int
    let charCount: Int
    let avgConfidence: Double
    let piiHitTypes: [String: Int]
    let text: String
    let error: String?
}

struct DocOcrOut: Encodable {
    let materialId: String
    let engine: String
    let languages: [String]
    let ocrPages: [Int]
    let totalChars: Int
    let avgConfidence: Double
    let piiHitTypes: [String: Int]
    let pages: [PageOcrOut]
}

final class Redactor {
    private let emailRe = try! NSRegularExpression(pattern: #"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"#)
    private let phoneRe = try! NSRegularExpression(pattern: #"(?<!\d)(?:\+?84|0)(?:[ .-]?)([35789]\d(?:[ .-]?\d{3,4}){2})(?!\d)"#)
    private let mssvRe = try! NSRegularExpression(pattern: #"(?<!\d)(?:20(?:1[4-9]|2[0-6])\d{4}|(?:19|20|21|22|23|24)52\d{4})(?!\d)"#)
    private let studocuDlRe = try! NSRegularExpression(pattern: #"(?i)Downloaded by\s+[^\n]{1,80}"#)
    private let studocuIdRe = try! NSRegularExpression(pattern: #"(?i)lOMoARcPSD\|\d+"#)
    private let queryTokenRe = try! NSRegularExpression(pattern: #"(?i)(attempt=\d+|cmid=\d+|fbclid=[A-Za-z0-9_-]+|sesskey=[A-Za-z0-9]+)"#)
    private let greetingRe = try! NSRegularExpression(pattern: #"(?i)Hi,\s+[^\.\n]{1,40}\.\s+When you submit this form"#)

    private func isLikelyDate(_ s: String) -> Bool {
        guard s.count == 8 else { return false }
        let mm = Int(s.dropFirst(4).prefix(2)) ?? 0
        let dd = Int(s.dropFirst(6).prefix(2)) ?? 0
        return (1...12).contains(mm) && (1...31).contains(dd)
    }

    func redact(_ input: String) -> (String, [String: Int]) {
        var s = input
        var hits: [String: Int] = [:]

        func sub(_ re: NSRegularExpression, _ repl: String, _ key: String) {
            let r = NSRange(s.startIndex..., in: s)
            let n = re.numberOfMatches(in: s, range: r)
            if n > 0 {
                hits[key, default: 0] += n
                s = re.stringByReplacingMatches(in: s, range: r, withTemplate: repl)
            }
        }

        sub(emailRe, "[REDACTED_EMAIL]", "email")
        sub(studocuDlRe, "[REDACTED_STUDOCU_DOWNLOADER]", "studocu_downloader")
        sub(studocuIdRe, "[REDACTED_STUDOCU_ID]", "studocu_id")
        sub(queryTokenRe, "[REDACTED_PARAM]", "url_query_token")
        sub(greetingRe, "Hi, [REDACTED_USER]. When you submit this form", "form_greeting")

        // Phones
        let pMatches = phoneRe.matches(in: s, range: NSRange(s.startIndex..., in: s)).reversed()
        for m in pMatches {
            guard let r = Range(m.range, in: s) else { continue }
            let raw = String(s[r])
            let digits = raw.filter { $0.isNumber }
            let norm = digits.hasPrefix("84") ? "0" + digits.dropFirst(2) : digits
            if norm.count == 10 && !["0912345678", "0987654321", "0900000000"].contains(norm) {
                s.replaceSubrange(r, with: "[REDACTED_PHONE]")
                hits["vn_mobile_phone", default: 0] += 1
            }
        }

        // MSSV
        let mMatches = mssvRe.matches(in: s, range: NSRange(s.startIndex..., in: s)).reversed()
        for m in mMatches {
            guard let r = Range(m.range, in: s) else { continue }
            let val = String(s[r])
            if isLikelyDate(val) { continue }
            if let y1 = Int(val.prefix(4)), let y2 = Int(val.suffix(4)), y2 == y1 + 1 { continue }
            s.replaceSubrange(r, with: "[REDACTED_MSSV]")
            hits["mssv_8digit", default: 0] += 1
        }

        return (s, hits)
    }
}

func recognizeCGImage(_ cgImage: CGImage) throws -> (String, Int, Double) {
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = true
    request.recognitionLanguages = ["vi-VT", "en-US"]

    let handler = VNImageRequestHandler(cgImage: cgImage, options: [:])
    try handler.perform([request])

    guard let observations = request.results else {
        return ("", 0, 0.0)
    }

    // Sort top-to-bottom, left-to-right
    let sorted = observations.sorted { a, b in
        let ay = a.boundingBox.midY
        let by = b.boundingBox.midY
        if abs(ay - by) > 0.012 {
            return ay > by
        }
        return a.boundingBox.minX < b.boundingBox.minX
    }

    var lines: [String] = []
    var confSum = 0.0
    for obs in sorted {
        if let top = obs.topCandidates(1).first {
            lines.append(top.string)
            confSum += Double(top.confidence)
        }
    }
    let avg = lines.isEmpty ? 0.0 : confSum / Double(lines.count)
    return (lines.joined(separator: "\n"), lines.count, avg)
}

func renderPdfPage(_ page: PDFPage, dpi: CGFloat = 200.0) -> CGImage? {
    let bounds = page.bounds(for: .mediaBox)
    let scale = dpi / 72.0
    let maxDim: CGFloat = 3200.0
    var width = bounds.width * scale
    var height = bounds.height * scale
    if max(width, height) > maxDim {
        let factor = maxDim / max(width, height)
        width *= factor
        height *= factor
    }
    let w = max(1, Int(round(width)))
    let h = max(1, Int(round(height)))

    guard let cs = CGColorSpace(name: CGColorSpace.sRGB),
          let ctx = CGContext(
            data: nil,
            width: w,
            height: h,
            bitsPerComponent: 8,
            bytesPerRow: 0,
            space: cs,
            bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
          ) else {
        return nil
    }
    ctx.setFillColor(CGColor(red: 1, green: 1, blue: 1, alpha: 1))
    ctx.fill(CGRect(x: 0, y: 0, width: w, height: h))

    let sx = CGFloat(w) / bounds.width
    let sy = CGFloat(h) / bounds.height
    ctx.scaleBy(x: sx, y: sy)
    ctx.translateBy(x: -bounds.origin.x, y: -bounds.origin.y)
    page.draw(with: .mediaBox, to: ctx)
    return ctx.makeImage()
}

func loadImageFile(_ path: String) -> CGImage? {
    let url = URL(fileURLWithPath: path)
    guard let img = NSImage(contentsOf: url) else { return nil }
    var rect = CGRect(origin: .zero, size: img.size)
    return img.cgImage(forProposedRect: &rect, context: nil, hints: nil)
}

let args = CommandLine.arguments
guard args.count >= 2 else {
    fputs("Usage: it3100_ocr <jobs.json>\n", stderr)
    exit(2)
}

let jobsUrl = URL(fileURLWithPath: args[1])
let jobsData = try Data(contentsOf: jobsUrl)
let jobs = try JSONDecoder().decode([OcrTask].self, from: jobsData)
let redactor = Redactor()
let encoder = JSONEncoder()
encoder.outputFormatting = [.prettyPrinted, .sortedKeys]

for job in jobs {
    var pageOuts: [PageOcrOut] = []
    var docPii: [String: Int] = [:]
    var totalChars = 0
    var confSum = 0.0
    var confCount = 0

    if job.isImage {
        if let cg = loadImageFile(job.diskPath) {
            do {
                let (rawText, lineCount, avgConf) = try recognizeCGImage(cg)
                let (cleanText, hits) = redactor.redact(rawText)
                for (k, v) in hits { docPii[k, default: 0] += v }
                totalChars += cleanText.count
                confSum += avgConf
                confCount += 1
                pageOuts.append(PageOcrOut(
                    page: 1,
                    widthPx: cg.width,
                    heightPx: cg.height,
                    lineCount: lineCount,
                    charCount: cleanText.count,
                    avgConfidence: round(avgConf * 1000) / 1000,
                    piiHitTypes: hits,
                    text: cleanText,
                    error: nil
                ))
            } catch {
                pageOuts.append(PageOcrOut(page: 1, widthPx: cg.width, heightPx: cg.height, lineCount: 0, charCount: 0, avgConfidence: 0, piiHitTypes: [:], text: "", error: "\(error)"))
            }
        } else {
            pageOuts.append(PageOcrOut(page: 1, widthPx: 0, heightPx: 0, lineCount: 0, charCount: 0, avgConfidence: 0, piiHitTypes: [:], text: "", error: "Failed to load image"))
        }
    } else {
        let url = URL(fileURLWithPath: job.diskPath)
        guard let pdf = PDFDocument(url: url) else {
            fputs("ERROR opening PDF: \(job.materialId)\n", stderr)
            continue
        }
        for pnum in job.pages {
            autoreleasepool {
                guard pnum >= 1 && pnum <= pdf.pageCount, let page = pdf.page(at: pnum - 1) else {
                    pageOuts.append(PageOcrOut(page: pnum, widthPx: 0, heightPx: 0, lineCount: 0, charCount: 0, avgConfidence: 0, piiHitTypes: [:], text: "", error: "Invalid page"))
                    return
                }
                guard let cg = renderPdfPage(page, dpi: 180.0) else {
                    pageOuts.append(PageOcrOut(page: pnum, widthPx: 0, heightPx: 0, lineCount: 0, charCount: 0, avgConfidence: 0, piiHitTypes: [:], text: "", error: "Render failed"))
                    return
                }
                do {
                    let (rawText, lineCount, avgConf) = try recognizeCGImage(cg)
                    let (cleanText, hits) = redactor.redact(rawText)
                    for (k, v) in hits { docPii[k, default: 0] += v }
                    totalChars += cleanText.count
                    confSum += avgConf
                    confCount += 1
                    pageOuts.append(PageOcrOut(
                        page: pnum,
                        widthPx: cg.width,
                        heightPx: cg.height,
                        lineCount: lineCount,
                        charCount: cleanText.count,
                        avgConfidence: round(avgConf * 1000) / 1000,
                        piiHitTypes: hits,
                        text: cleanText,
                        error: nil
                    ))
                } catch {
                    pageOuts.append(PageOcrOut(page: pnum, widthPx: cg.width, heightPx: cg.height, lineCount: 0, charCount: 0, avgConfidence: 0, piiHitTypes: [:], text: "", error: "\(error)"))
                }
            }
        }
    }

    let docOut = DocOcrOut(
        materialId: job.materialId,
        engine: "Apple Vision VNRecognizeTextRequest (.accurate)",
        languages: ["vi-VT", "en-US"],
        ocrPages: job.pages,
        totalChars: totalChars,
        avgConfidence: confCount > 0 ? round((confSum / Double(confCount)) * 1000) / 1000 : 0.0,
        piiHitTypes: docPii,
        pages: pageOuts
    )
    let outUrl = URL(fileURLWithPath: job.outputPath)
    try FileManager.default.createDirectory(at: outUrl.deletingLastPathComponent(), withIntermediateDirectories: true)
    let data = try encoder.encode(docOut)
    try data.write(to: outUrl)
    print("OCR_DONE \(job.materialId) pages=\(job.pages.count) chars=\(totalChars) avgConf=\(docOut.avgConfidence) pii=\(docPii)")
}
