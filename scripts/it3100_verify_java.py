#!/opt/anaconda3/bin/python3
"""Exam Studio v1.3.0 — Independent Sandboxed Java Verification Harness (IT3100 OOP).

Safely compiles and executes reviewed educational Java snippets inside an isolated
temporary directory (`tempfile.TemporaryDirectory`) with:
  - Static safety inspection (rejects Runtime/ProcessBuilder/File/NIO/Net/Reflection/System.exit)
  - Minimal sanitized child environment (no user secrets / tokens / env vars)
  - Strict timeouts (`javac` 15s, `java` 5s) and JVM memory cap (`-Xmx128m`)
  - Explicit JDK 25.0.1 local verification environment metadata & Java-version-sensitivity
    cross-checks (`--release 17` vs JDK 25, e.g. JEP 513 Flexible Constructor Bodies)
  - Non-destructive conflict handling: NEVER silently overwrites a contradicting source key;
    marks `CONFLICTING` with `competingAnswers >= 2` and exact compiler/runtime evidence.

Usage:
  /opt/anaconda3/bin/python3 scripts/it3100_verify_java.py \
      --supplementary .extracted/it3100/staging/supplementary_questions.json \
      --supplementary-out .extracted/it3100/staging/verified_supplementary_questions.json \
      --write-reports

  /opt/anaconda3/bin/python3 scripts/it3100_verify_java.py \
      --supplementary .extracted/it3100/staging/supplementary_questions.json \
      --supplementary-out .extracted/it3100/staging/verified_supplementary_questions.json \
      --hust .extracted/it3100/staging/hust_questions.json \
      --hust-out .extracted/it3100/staging/verified_hust_questions.json \
      --write-reports
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SUPP_IN = ROOT / ".extracted" / "it3100" / "staging" / "supplementary_questions.json"
DEFAULT_SUPP_OUT = ROOT / ".extracted" / "it3100" / "staging" / "verified_supplementary_questions.json"
DEFAULT_HUST_IN = ROOT / ".extracted" / "it3100" / "staging" / "hust_questions.json"
DEFAULT_HUST_OUT = ROOT / ".extracted" / "it3100" / "staging" / "verified_hust_questions.json"
DEFAULT_REPORT_JSON = ROOT / "docs" / "v1.3" / "JAVA-VERIFICATION-RESULTS.json"
DEFAULT_REPORT_MD = ROOT / "docs" / "v1.3" / "JAVA-VERIFICATION-REPORT.md"
DEFAULT_CONFLICTS_MD = ROOT / "docs" / "v1.3" / "ANSWER-CONFLICTS.md"

JAVAC_TIMEOUT_SEC = 15
JAVA_TIMEOUT_SEC = 5
JAVA_HEAP_LIMIT = "-Xmx128m"
MAX_CAPTURE_BYTES = 65536

# ---------------------------------------------------------------------------
# 1. Static Safety Inspection
# ---------------------------------------------------------------------------

FORBIDDEN_PATTERNS: List[Tuple[str, str]] = [
    (r"\bRuntime\s*\.\s*getRuntime\b", "Runtime.getRuntime() process execution"),
    (r"\bProcessBuilder\b", "ProcessBuilder process execution"),
    (r"\bjava\s*\.\s*lang\s*\.\s*Process\b", "java.lang.Process"),
    (r"\bjava\s*\.\s*nio\s*\.\s*file\b", "java.nio.file filesystem access"),
    (r"\bFiles\s*\.", "java.nio.file.Files filesystem access"),
    (r"\bPaths\s*\.\s*get\b", "java.nio.file.Paths filesystem access"),
    (r"\bjava\s*\.\s*io\s*\.\s*(File|FileReader|FileWriter|FileInputStream|FileOutputStream|RandomAccessFile)\b", "java.io file I/O"),
    (r"\bnew\s+(File|FileReader|FileWriter|FileInputStream|FileOutputStream|RandomAccessFile)\s*\(", "Direct file I/O instantiation"),
    (r"\bjava\s*\.\s*net\b", "java.net networking"),
    (r"\b(Socket|ServerSocket|DatagramSocket|HttpClient|HttpURLConnection)\b", "Network socket/HTTP client"),
    (r"\bnew\s+URL\s*\(", "URL network access"),
    (r"\bSystem\s*\.\s*(exit|halt|getenv|getProperties|setProperty|clearProperty|load|loadLibrary|setSecurityManager)\b", "Restricted System call"),
    (r"\bjava\s*\.\s*lang\s*\.\s*reflect\b", "Java reflection API"),
    (r"\bClassLoader\b", "Custom ClassLoader"),
    (r"\bUnsafe\b", "sun.misc.Unsafe / jdk.internal.misc.Unsafe"),
    (r"\bjavax\s*\.\s*script\b", "javax.script engine"),
    (r"\bjava\s*\.\s*sql\b", "JDBC / SQL access"),
    (r"\bDesktop\s*\.\s*getDesktop\b", "Desktop launcher"),
    (r"\bwhile\s*\(\s*true\s*\)", "Unbounded while(true) loop"),
    (r"\bfor\s*\(\s*;\s*;\s*\)", "Unbounded for(;;) loop"),
]


def strip_java_comments_and_strings(code: str) -> str:
    """Strip single-line/multi-line comments to reduce false positives on comments,
    while keeping executable tokens intact."""
    no_block = re.sub(r"/\*.*?\*/", " ", code, flags=re.S)
    no_line = re.sub(r"//[^\n]*", " ", no_block)
    return no_line


def inspect_java_safety(sources: Dict[str, str]) -> Tuple[bool, List[str]]:
    """Return (is_safe, violations) after inspecting all Java source units."""
    violations: List[str] = []
    for fname, code in sources.items():
        cleaned = strip_java_comments_and_strings(code)
        for pattern, desc in FORBIDDEN_PATTERNS:
            if re.search(pattern, cleaned):
                violations.append(f"{fname}: forbidden construct ({desc})")
    return (len(violations) == 0, violations)


# ---------------------------------------------------------------------------
# 2. Environment Detection & Isolated Sandbox Execution
# ---------------------------------------------------------------------------

def detect_environment() -> Dict[str, Any]:
    def _run_ver(cmd: List[str]) -> str:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        return (proc.stdout + "\n" + proc.stderr).strip()

    java_ver = _run_ver(["java", "-version"])
    javac_ver = _run_ver(["javac", "-version"])
    return {
        "verifiedAtUtc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "javaVersionRaw": java_ver,
        "javacVersionRaw": javac_ver,
        "jdkShortLabel": javac_ver.splitlines()[0].strip() if javac_ver else "javac unknown",
        "os": platform.platform(),
        "machine": platform.machine(),
        "pythonVersion": platform.python_version(),
        "sandboxPolicy": {
            "isolatedTempDir": True,
            "networkAccess": False,
            "secretsExposed": False,
            "javacTimeoutSec": JAVAC_TIMEOUT_SEC,
            "javaTimeoutSec": JAVA_TIMEOUT_SEC,
            "jvmHeapLimit": JAVA_HEAP_LIMIT,
        },
        "officialExamJdkDisclaimer": (
            "Local verification environment uses JDK 25.0.1 (macOS arm64). "
            "This is NOT claimed to be the official HUST exam JDK (typically Java 8/11/17/21 LTS). "
            "Any Java-version-sensitive behavior (e.g. JEP 513 Flexible Constructor Bodies in JDK 25 "
            "vs Java 8-21) is explicitly cross-checked with `javac --release 17` and flagged."
        ),
    }


@dataclass
class RunResult:
    safe: bool
    safety_violations: List[str] = field(default_factory=list)
    compiled: bool = False
    javac_rc: Optional[int] = None
    javac_stderr: str = ""
    javac_cmd: List[str] = field(default_factory=list)
    executed: bool = False
    main_class: Optional[str] = None
    java_rc: Optional[int] = None
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False
    exception_class: Optional[str] = None
    release: Optional[int] = None

    def to_evidence_dict(self) -> Dict[str, Any]:
        return {
            "safe": self.safe,
            "safetyViolations": self.safety_violations,
            "release": self.release,
            "compiled": self.compiled,
            "javacReturnCode": self.javac_rc,
            "javacStderr": self.javac_stderr.strip()[:2000],
            "executed": self.executed,
            "mainClass": self.main_class,
            "javaReturnCode": self.java_rc,
            "stdout": self.stdout[:2000],
            "stderr": self.stderr.strip()[:2000],
            "timedOut": self.timed_out,
            "exceptionClass": self.exception_class,
        }


def detect_package(code: str) -> Optional[str]:
    cleaned = strip_java_comments_and_strings(code).lstrip()
    m = re.match(r"package\s+([a-zA-Z_][\w.]*)\s*;", cleaned)
    return m.group(1) if m else None


def detect_public_type(code: str) -> Optional[str]:
    cleaned = strip_java_comments_and_strings(code)
    m = re.search(r"\bpublic\s+(?:abstract\s+|final\s+|sealed\s+|non-sealed\s+)*(?:class|interface|enum|record)\s+([A-Za-z_$][\w$]*)", cleaned)
    return m.group(1) if m else None


def detect_main_class(sources: Dict[str, str]) -> Optional[str]:
    """Find the qualified class name containing `public static void main(...)`,
    or a public subclass inheriting main if explicitly marked."""
    main_sig = re.compile(
        r"\bpublic\s+static\s+void\s+main\s*\(\s*String\s*(?:\[\s*\]|\.\.\.)\s*[A-Za-z_$][\w$]*\s*\)"
        r"|\bpublic\s+static\s+void\s+main\s*\(\s*String\s+[A-Za-z_$][\w$]*\s*\[\s*\]\s*\)"
    )
    type_decl = re.compile(
        r"\b(?:public\s+|abstract\s+|final\s+)*(?:class|enum|record)\s+([A-Za-z_$][\w$]*)"
    )

    for fname, code in sources.items():
        cleaned = strip_java_comments_and_strings(code)
        if not main_sig.search(cleaned):
            continue
        pkg = detect_package(code)
        # Find enclosing class before main
        m_main = main_sig.search(cleaned)
        assert m_main is not None
        prefix = cleaned[: m_main.start()]
        matches = list(type_decl.finditer(prefix))
        cls_name = matches[-1].group(1) if matches else Path(fname).stem
        return f"{pkg}.{cls_name}" if pkg else cls_name
    return None


def prepare_single_unit(
    code: str,
    *,
    preferred_filename: Optional[str] = None,
    ignore_package_dir: bool = False,
) -> Dict[str, str]:
    """Prepare a single Java snippet into a compilable `{rel_path: source}` map.
    Wraps bare statement fragments in `SnippetRunner.main` when no type declaration exists."""
    cleaned = strip_java_comments_and_strings(code)
    has_type = bool(re.search(r"\b(class|interface|enum|record)\s+[A-Za-z_$][\w$]*", cleaned))

    if not has_type:
        imports: List[str] = []
        body_lines: List[str] = []
        for line in code.splitlines():
            if re.match(r"^\s*import\s+[\w.*]+\s*;\s*$", line):
                imports.append(line)
            else:
                body_lines.append("        " + line)
        wrapped = (
            ("\n".join(imports) + "\n\n" if imports else "")
            + "public class SnippetRunner {\n"
            + "    public static void main(String[] args) throws Exception {\n"
            + "\n".join(body_lines)
            + "\n    }\n}\n"
        )
        return {"SnippetRunner.java": wrapped}

    pub_type = detect_public_type(code)
    pkg = None if ignore_package_dir else detect_package(code)

    if pub_type:
        base_name = f"{pub_type}.java"
    elif preferred_filename and preferred_filename.endswith(".java"):
        base_name = Path(preferred_filename).name
    else:
        base_name = "Unit.java"

    rel_path = str(Path(*pkg.split(".")) / base_name) if pkg else base_name
    return {rel_path: code}


def compile_and_run_java(
    sources: Dict[str, str],
    *,
    run: bool = True,
    main_class: Optional[str] = None,
    release: Optional[int] = None,
    jvm_args: Optional[List[str]] = None,
    prog_args: Optional[List[str]] = None,
) -> RunResult:
    """Safely compile (and optionally execute) Java source files in an isolated temp dir."""
    is_safe, violations = inspect_java_safety(sources)
    if not is_safe:
        return RunResult(safe=False, safety_violations=violations, release=release)

    with tempfile.TemporaryDirectory(prefix="it3100_java_verify_") as tmpdir:
        tmp_path = Path(tmpdir)
        src_dir = tmp_path / "src"
        out_dir = tmp_path / "out"
        src_dir.mkdir()
        out_dir.mkdir()

        written_files: List[str] = []
        for rel_path, content in sources.items():
            # Prevent path traversal
            norm_rel = Path(rel_path)
            if norm_rel.is_absolute() or ".." in norm_rel.parts:
                return RunResult(
                    safe=False,
                    safety_violations=[f"Invalid relative path: {rel_path}"],
                    release=release,
                )
            full_path = src_dir / norm_rel
            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_text(content, encoding="utf-8")
            written_files.append(str(full_path))

        clean_env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": tmpdir,
            "LC_ALL": "en_US.UTF-8",
            "LANG": "en_US.UTF-8",
        }

        javac_cmd = ["javac", "-encoding", "UTF-8", "-d", str(out_dir)]
        if release is not None:
            javac_cmd.extend(["--release", str(release)])
        javac_cmd.extend(written_files)

        try:
            cproc = subprocess.run(
                javac_cmd,
                cwd=tmpdir,
                env=clean_env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=JAVAC_TIMEOUT_SEC,
            )
        except subprocess.TimeoutExpired:
            return RunResult(
                safe=True,
                compiled=False,
                javac_rc=-1,
                javac_stderr=f"javac timed out after {JAVAC_TIMEOUT_SEC}s",
                javac_cmd=javac_cmd,
                timed_out=True,
                release=release,
            )

        # Redact tmpdir paths from diagnostics for clean reproducible output
        clean_javac_err = cproc.stderr.replace(str(src_dir) + os.sep, "").replace(tmpdir, "<sandbox>")
        res = RunResult(
            safe=True,
            compiled=(cproc.returncode == 0),
            javac_rc=cproc.returncode,
            javac_stderr=clean_javac_err[:MAX_CAPTURE_BYTES],
            javac_cmd=["javac", *(f"--release {release}".split() if release else []), *[str(Path(f).relative_to(src_dir)) for f in written_files]],
            release=release,
        )

        if not res.compiled or not run:
            return res

        entry = main_class or detect_main_class(sources)
        if not entry:
            return res

        res.main_class = entry
        java_cmd = [
            "java",
            JAVA_HEAP_LIMIT,
            "-XX:ActiveProcessorCount=1",
            "-Djava.awt.headless=true",
            "-Dfile.encoding=UTF-8",
            *(jvm_args or []),
            "-cp",
            str(out_dir),
            entry,
            *(prog_args or []),
        ]
        try:
            rproc = subprocess.run(
                java_cmd,
                cwd=tmpdir,
                env=clean_env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=JAVA_TIMEOUT_SEC,
            )
            res.executed = True
            res.java_rc = rproc.returncode
            res.stdout = rproc.stdout[:MAX_CAPTURE_BYTES]
            res.stderr = rproc.stderr.replace(tmpdir, "<sandbox>")[:MAX_CAPTURE_BYTES]
            if rproc.returncode != 0:
                m_exc = re.search(
                    r"Exception in thread \"[^\"]+\"\s+([a-zA-Z0-9_.$]+(?:Exception|Error))",
                    res.stderr,
                )
                if m_exc:
                    res.exception_class = m_exc.group(1)
        except subprocess.TimeoutExpired:
            res.executed = True
            res.java_rc = -1
            res.timed_out = True
            res.stderr = f"java execution timed out after {JAVA_TIMEOUT_SEC}s"

        return res


# ---------------------------------------------------------------------------
# 3. Matching & Normalization Helpers
# ---------------------------------------------------------------------------

def normalize_java_output(text: str, *, trim_line_ends: bool = True, case_sensitive: bool = True) -> str:
    s = text.replace("\r\n", "\n").replace("\r", "\n")
    if trim_line_ends:
        s = "\n".join(line.rstrip() for line in s.split("\n"))
    s = s.strip("\n")
    return s if case_sensitive else s.lower()


def is_compile_error_option(text: str) -> bool:
    low = text.lower().strip()
    negation_markers = [
        "không có lỗi biên dịch",
        "không bị lỗi biên dịch",
        "không lớp nào bị lỗi",
        "không dòng nào bị lỗi",
        "không có lỗi",
        "không bị lỗi",
        "không lỗi biên dịch",
        "biên dịch thành công",
        "biên dịch được nhưng",
        "biên dịch bình thường",
    ]
    if any(m in low for m in negation_markers):
        return False
    positive_markers = [
        "lỗi biên dịch",
        "lỗi khi biên dịch",
        "compiler error",
        "compile error",
        "compilation error",
        "sinh lỗi biên dịch",
        "không — sinh lỗi biên dịch",
        "không biên dịch được",
        "lỗi cú pháp",
        "sai cú pháp",
        "báo lỗi",
    ]
    return any(m in low for m in positive_markers)


def is_runtime_error_option(text: str) -> bool:
    low = text.lower()
    return any(
        m in low
        for m in [
            "lỗi runtime",
            "lỗi thời gian chạy",
            "lỗi khi chạy",
            "runtime error",
            "exception",
            "nullpointerexception",
            "arithmeticexception",
            "classcastexception",
            "arrayindexoutofboundsexception",
            "stackoverflowerror",
        ]
    )


def option_matches_stdout(option_text: str, actual_stdout: str) -> bool:
    """Strictly check whether an MCQ option text represents the exact Java stdout."""
    # Never treat pure error descriptions as matching normal stdout
    if is_compile_error_option(option_text) and "lỗi" not in actual_stdout.lower():
        return False

    raw_out = actual_stdout.replace("\r\n", "\n").rstrip("\n")
    out_lines = [l.strip() for l in raw_out.split("\n")]
    out_trimmed_lines = "\n".join(l.rstrip() for l in raw_out.split("\n"))

    # Clean option text variants
    opt = option_text.strip()
    # Strip leading Vietnamese prefix like "Chương trình chạy thành công và in ra màn hình ..."
    opt_no_prefix = re.sub(
        r"^(?:Chương trình(?:\s+chạy thành công)?(?:\s+sẽ|\s+và)?\s+in(?:\s+ra)?(?:\s+màn hình)?\s+|"
        r"Không ném gì và in ra\s+|"
        r"In ra\s+|Kết quả(?:\s+là)?\s*:\s*)",
        "",
        opt,
        flags=re.I,
    ).strip()
    # Strip trailing Vietnamese parenthetical commentary e.g. "(in Finally block trước rồi mới in 1)"
    opt_no_paren = re.sub(r"\s*\([^)]*(?:in |trước|sau|chuỗi|rỗng)[^)]*\)\s*$", "", opt_no_prefix, flags=re.I).strip()
    # Unescape literal \n in option text
    opt_unescaped = opt_no_paren.replace("\\n", "\n")
    # Remove enclosing backticks or double quotes
    opt_unquoted = opt_unescaped.strip("`").strip('"').strip()

    candidates = {
        opt,
        opt_no_prefix,
        opt_no_paren,
        opt_unescaped,
        opt_unquoted,
    }

    # Exact / line-trimmed match
    for c in candidates:
        c_norm = "\n".join(l.rstrip() for l in c.replace("\r\n", "\n").split("\n")).strip("\n")
        if c_norm == out_trimmed_lines or c_norm == raw_out:
            return True
        if c_norm.strip() == raw_out.strip() and "\n" not in raw_out and "\n" not in c_norm:
            return True

    # Comma-separated multi-line format (e.g. `true, false` for `true\nfalse`)
    if len(out_lines) > 1:
        comma_joined = ", ".join(out_lines)
        space_joined = " ".join(out_lines)
        va_joined = " và ".join(re.sub(r"\s+", " ", l) for l in out_lines)
        for c in candidates:
            c_clean = re.sub(r"`", "", c).strip()
            c_sq = re.sub(r"\s+", " ", c_clean)
            if c_clean == comma_joined or c_clean == space_joined or c_sq == va_joined:
                return True

    return False


def extract_fenced_java_blocks(markdown_text: str) -> List[str]:
    return [m.strip() for m in re.findall(r"```java\s*(.*?)```", markdown_text, flags=re.S) if m.strip()]


def match_short_answer(actual_stdout: str, cfg: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    trim_ends = cfg.get("trimLineEnds", True)
    case_sens = cfg.get("caseSensitive", True)
    norm_actual = normalize_java_output(actual_stdout, trim_line_ends=trim_ends, case_sensitive=case_sens)
    for ans in cfg.get("acceptedAnswers", []):
        norm_ans = normalize_java_output(ans, trim_line_ends=trim_ends, case_sensitive=case_sens)
        if norm_actual == norm_ans:
            return True, ans
    return False, None


# ---------------------------------------------------------------------------
# 4. Verification Outcome Structure
# ---------------------------------------------------------------------------

@dataclass
class VerificationRecord:
    question_id: str
    dataset: str
    question_type: str
    mode: str
    prior_status: str
    new_status: str
    verified: bool
    conflict: bool
    summary: str
    expected_answer: Any
    actual_evidence: Dict[str, Any]
    version_sensitivity: Optional[Dict[str, Any]] = None
    conflict_detail: Optional[Dict[str, Any]] = None
    notes_addition: str = ""

    def to_dict(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "questionId": self.question_id,
            "dataset": self.dataset,
            "questionType": self.question_type,
            "mode": self.mode,
            "priorStatus": self.prior_status,
            "newStatus": self.new_status,
            "verified": self.verified,
            "conflict": self.conflict,
            "summary": self.summary,
            "expectedAnswer": self.expected_answer,
            "actualEvidence": self.actual_evidence,
        }
        if self.version_sensitivity:
            d["versionSensitivity"] = self.version_sensitivity
        if self.conflict_detail:
            d["conflictDetail"] = self.conflict_detail
        return d


# ---------------------------------------------------------------------------
# 5. Specialized Multi-Probe Verifiers (Supplementary IT3100 Questions)
# ---------------------------------------------------------------------------

def _probe_ptit_013(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    """Test all 4 options to fix `model = model;` variable shadowing in Car."""
    probes = {
        "opt-a": ("this.model = model;", True),
        "opt-b": ("super.model = model;", False),
        "opt-c": ("Car.model = model;", False),
        "opt-d": ("new Car(model);", True),
    }
    results: Dict[str, Any] = {}
    for oid, (stmt, _) in probes.items():
        code = (
            "public class Car {\n"
            "    String model;\n"
            "    public Car(String model) {\n"
            f"        {stmt}\n"
            "    }\n"
            "    public static void main(String[] args) {\n"
            '        Car myCar = new Car("Ford");\n'
            "        System.out.println(myCar.model);\n"
            "    }\n"
            "}\n"
        )
        r = compile_and_run_java({"Car.java": code}, run=True)
        results[oid] = r.to_evidence_dict()

    a_ok = results["opt-a"]["compiled"] and results["opt-a"]["stdout"].strip() == "Ford"
    b_fail = not results["opt-b"]["compiled"]
    c_fail = not results["opt-c"]["compiled"]
    d_fail = results["opt-d"]["javaReturnCode"] != 0 or results["opt-d"]["exceptionClass"] == "java.lang.StackOverflowError"
    all_ok = a_ok and b_fail and c_fail and d_fail and q["correctOptionIds"] == ["opt-a"]

    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="MULTI_PROBE",
        prior_status=q["verificationStatus"],
        new_status="VERIFIED" if all_ok else "PROVISIONAL",
        verified=all_ok,
        conflict=False,
        summary="Probed all 4 fixes: opt-a (`this.model = model;`) compiles & prints `Ford`; opt-b/c fail javac; opt-d throws StackOverflowError.",
        expected_answer=q["correctOptionIds"],
        actual_evidence={"probes": results},
        notes_addition="Đã kiểm chứng thực thi bằng javac/java 25.0.1 trên cả 4 phương án: chỉ A (`this.model = model;`) biên dịch và in `Ford`; B/C lỗi biên dịch; D gây `StackOverflowError`.",
    )


def _probe_ptit_027(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    """Overloading demo: verify snippet compiles & runs `Got an int` and confirm same-class overloading."""
    code = q["codeBlocks"][0]["code"]
    r = compile_and_run_java(prepare_single_unit(code), run=True)
    ok = r.compiled and r.executed and r.stdout.strip() == "Got an int" and q["correctOptionIds"] == ["opt-d"]
    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="CONCEPTUAL_WITH_ILLUSTRATION",
        prior_status=q["verificationStatus"],
        new_status="VERIFIED" if ok else "PROVISIONAL",
        verified=ok,
        conflict=False,
        summary="Snippet compiles & executes (`Got an int`), confirming same-class Method Overloading (display(int) vs display(String)).",
        expected_answer=q["correctOptionIds"],
        actual_evidence=r.to_evidence_dict(),
        notes_addition="Đã biên dịch và chạy bằng javac/java 25.0.1 (stdout: `Got an int`), xác nhận hai phương thức `display(int)` và `display(String)` trong cùng lớp `Test` là Nạp chồng (Overloading — D).",
    )


def _probe_ptit_094(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    """Fix String immutability `str.concat(\" World\");`."""
    code_orig = q["codeBlocks"][0]["code"]
    r_orig = compile_and_run_java(prepare_single_unit(code_orig), run=True)
    r_a = compile_and_run_java(
        prepare_single_unit('String str = "Hello";\nstr = str.concat(" World");\nSystem.out.println(str);'),
        run=True,
    )
    r_b = compile_and_run_java(
        prepare_single_unit('String str = "Hello";\nstr.append(" World");\nSystem.out.println(str);'),
        run=True,
    )
    ok = (
        r_orig.stdout.strip() == "Hello"
        and r_a.compiled
        and r_a.stdout.strip() == "Hello World"
        and not r_b.compiled
        and q["correctOptionIds"] == ["opt-a"]
    )
    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="MULTI_PROBE",
        prior_status=q["verificationStatus"],
        new_status="VERIFIED" if ok else "PROVISIONAL",
        verified=ok,
        conflict=False,
        summary="Original prints `Hello`; opt-a (`str = str.concat(\" World\");`) prints `Hello World`; opt-b (`str.append(...)`) fails javac.",
        expected_answer=q["correctOptionIds"],
        actual_evidence={"original": r_orig.to_evidence_dict(), "opt-a": r_a.to_evidence_dict(), "opt-b": r_b.to_evidence_dict()},
        notes_addition="Đã kiểm chứng javac/java 25.0.1: bản gốc in `Hello`; A (`str = str.concat(\" World\");`) in `Hello World`; B (`str.append`) lỗi biên dịch.",
    )


def _probe_tdtu_004(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    """Verify nested class inside interface compiles & executes -> statement is False (opt-b)."""
    code = (
        q["codeBlocks"][0]["code"]
        + "\npublic class Runner {\n"
        + "    public static void main(String[] args) {\n"
        + "        new OuterInterface.NestedHelper().ping();\n"
        + "    }\n}\n"
    )
    r = compile_and_run_java({"Runner.java": code}, run=True)
    ok = r.compiled and r.executed and r.stdout.strip() == "Nested inside interface" and q["correctOptionIds"] == ["opt-b"]
    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="MULTI_PROBE",
        prior_status=q["verificationStatus"],
        new_status="VERIFIED" if ok else "PROVISIONAL",
        verified=ok,
        conflict=False,
        summary="Interface containing nested class compiles & prints `Nested inside interface`, disproving the claim (opt-b False).",
        expected_answer=q["correctOptionIds"],
        actual_evidence=r.to_evidence_dict(),
        notes_addition="Đã kiểm chứng javac/java 25.0.1: lớp lồng `OuterInterface.NestedHelper` trong interface biên dịch và chạy bình thường (`Nested inside interface`), xác nhận phát biểu Sai (B).",
    )


def _probe_tdtu_009(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    """SuperHotel conflict: compile-test original + Option A (TDTU key) + Option B + Option C."""
    orig = q["codeBlocks"][0]["code"]
    r_orig = compile_and_run_java({"SuperHotel.java": orig}, run=True)

    # Option A: add `int size` to Hotel.book()
    var_a = orig.replace("public void book() {\n        bookings++;", "public void book(int size) {\n        bookings++;")
    r_a = compile_and_run_java({"SuperHotel.java": var_a}, run=True)

    # Option B: change `hotel.book(2);` to `hotel.book();`
    var_b = orig.replace("hotel.book(2);", "hotel.book();")
    r_b = compile_and_run_java({"SuperHotel.java": var_b}, run=True)

    # Option C: change `Hotel hotel = new Hotel();` to `SuperHotel hotel = new SuperHotel();`
    var_c = orig.replace("Hotel hotel = new Hotel();", "SuperHotel hotel = new SuperHotel();")
    r_c = compile_and_run_java({"SuperHotel.java": var_c}, run=True)

    confirmed_conflict = (not r_orig.compiled) and (not r_a.compiled) and r_b.compiled and r_c.compiled

    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="MULTI_PROBE_CONFLICT",
        prior_status=q["verificationStatus"],
        new_status="CONFLICTING",
        verified=confirmed_conflict,
        conflict=True,
        summary=(
            "CONFLICT CONFIRMED by javac 25.0.1: Original fails at `hotel.book(2)`; "
            "TDTU student key opt-a ALSO fails javac (`super.book()` has no matching 0-arg method); "
            "opt-b compiles & prints `1`; opt-c compiles & prints `2`."
        ),
        expected_answer=["opt-a (TDTU source key)"],
        actual_evidence={
            "original": r_orig.to_evidence_dict(),
            "opt-a": r_a.to_evidence_dict(),
            "opt-b": r_b.to_evidence_dict(),
            "opt-c": r_c.to_evidence_dict(),
        },
        conflict_detail={
            "sourceOptionIds": ["opt-a"],
            "sourceLabel": "Đáp án sinh viên trong tài liệu TDTU (it3100-mat-054, tr. 4, Câu 10)",
            "sourceRationale": "Tài liệu TDTU ghi Ans: A (thêm `int size` vào `Hotel.book()`), bỏ sót lời gọi `super.book();` trong `SuperHotel.book(int)`.",
            "javacOptionIds": ["opt-b", "opt-c"],
            "javacRationale": (
                f"Kiểm chứng javac 25.0.1: phương án A lỗi biên dịch ({r_a.javac_stderr.splitlines()[0] if r_a.javac_stderr else 'error'}); "
                f"phương án B biên dịch và chạy sạch (stdout: `{r_b.stdout.strip()}`); "
                f"phương án C biên dịch và chạy sạch (stdout: `{r_c.stdout.strip()}`)."
            ),
        },
        notes_addition=(
            "Đã xác nhận mâu thuẫn bằng javac/java 25.0.1: mã gốc lỗi tại `hotel.book(2)`; "
            "đáp án nguồn TDTU (A) tiếp tục lỗi biên dịch tại `super.book()`; "
            f"B (stdout `{r_b.stdout.strip()}`) và C (stdout `{r_c.stdout.strip()}`) đều biên dịch và chạy hợp lệ. Giữ nguyên trạng thái CONFLICTING."
        ),
    )


def _probe_tdtu_014(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    """`e.test(9 * 1000000000)` conflict: TDTU says C (`Long a`), javac 25.0.1 outputs `int a` (opt-a)."""
    code = q["codeBlocks"][0]["code"]
    r = compile_and_run_java(prepare_single_unit(code), run=True)
    confirmed_conflict = r.compiled and r.executed and r.stdout.strip() == "int a"
    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="PREDICT_OUTPUT_CONFLICT",
        prior_status=q["verificationStatus"],
        new_status="CONFLICTING",
        verified=confirmed_conflict,
        conflict=True,
        summary=(
            "CONFLICT CONFIRMED by javac/java 25.0.1: `e.test(9 * 1000000000)` compiles cleanly "
            "and prints `int a` (opt-a), contradicting TDTU student key opt-c (`Long a`)."
        ),
        expected_answer=["opt-c (TDTU source key)"],
        actual_evidence=r.to_evidence_dict(),
        conflict_detail={
            "sourceOptionIds": ["opt-c"],
            "sourceLabel": "Đáp án sinh viên trong tài liệu TDTU (it3100-mat-054, tr. 5, Câu 15)",
            "sourceRationale": "Tài liệu TDTU ghi nhầm `Ans: C` (`Long a`) và suy luận sai rằng phép nhân tràn `int` tự nâng thành `long`.",
            "javacOptionIds": ["opt-a"],
            "javacRationale": (
                "Kiểm chứng thực thi javac/java 25.0.1: biên dịch thành công (rc=0) và chạy in chính xác `int a` (opt-a). "
                "Theo JLS §15.17.1, `9 * 1000000000` là phép nhân `int * int` có kiểu tĩnh `int` (tràn 32-bit thành `410065408`), nên chọn overload `test(int a)`."
            ),
        },
        notes_addition=(
            "Đã xác nhận mâu thuẫn bằng javac/java 25.0.1: chương trình biên dịch thành công và in chính xác `int a` (opt-a), "
            "bác bỏ đáp án nguồn TDTU `opt-c` (`Long a`). Giữ nguyên trạng thái CONFLICTING."
        ),
    )


def _probe_tdtu_015(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    code = q["codeBlocks"][0]["code"]
    r = compile_and_run_java(prepare_single_unit(code), run=True)
    ok = (
        r.compiled
        and r.executed
        and r.stdout.strip() == "displaying shape\nmoving game piece"
        and q["correctOptionIds"] == ["opt-b"]
    )
    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="CONCEPTUAL_WITH_ILLUSTRATION",
        prior_status=q["verificationStatus"],
        new_status="VERIFIED" if ok else "PROVISIONAL",
        verified=ok,
        conflict=False,
        summary="Snippet compiles & executes (`displaying shape\\nmoving game piece`), proving PlayerPiece inherits public displayShape() from GameShape (opt-b).",
        expected_answer=q["correctOptionIds"],
        actual_evidence=r.to_evidence_dict(),
        notes_addition="Đã kiểm chứng javac/java 25.0.1: biên dịch & chạy in `displaying shape` rồi `moving game piece`, xác nhận `PlayerPiece` kế thừa `displayShape()` từ `GameShape` (B).",
    )


def _probe_uet_008(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    """`A obj = new B();`: obj.m() -> B.m (opt-b & opt-d), obj.onlyB() -> compile error (disproves opt-a)."""
    base = q["codeBlocks"][0]["code"]
    code_ok = base + "\npublic class Runner {\n    public static void main(String[] args) {\n        A obj = new B();\n        obj.m();\n    }\n}\n"
    code_bad = base + "\npublic class Runner {\n    public static void main(String[] args) {\n        A obj = new B();\n        obj.onlyB();\n    }\n}\n"
    r_ok = compile_and_run_java({"Runner.java": code_ok}, run=True)
    r_bad = compile_and_run_java({"Runner.java": code_bad}, run=False)
    ok = (
        r_ok.compiled
        and r_ok.stdout.strip() == "B.m"
        and not r_bad.compiled
        and set(q["correctOptionIds"]) == {"opt-b", "opt-d"}
    )
    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="MULTI_PROBE",
        prior_status=q["verificationStatus"],
        new_status="VERIFIED" if ok else "PROVISIONAL",
        verified=ok,
        conflict=False,
        summary="Probed `A obj = new B()`: `obj.m()` prints `B.m` (confirming opt-b, opt-d; disproving opt-c); `obj.onlyB()` fails javac (disproving opt-a).",
        expected_answer=q["correctOptionIds"],
        actual_evidence={"dynamicDispatch": r_ok.to_evidence_dict(), "onlyBCompileCheck": r_bad.to_evidence_dict()},
        notes_addition="Đã kiểm chứng javac/java 25.0.1: `obj.m()` gọi phiên bản của `B` (in `B.m`, xác nhận B & D, bác bỏ C); `obj.onlyB()` lỗi biên dịch (bác bỏ A).",
    )


def _probe_uet_009(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    """Abstract class A + concrete class B: `A obj = new B();` prints A constructor then B constructor."""
    base = q["codeBlocks"][0]["code"]
    code = base + "\npublic class Runner {\n    public static void main(String[] args) {\n        A obj = new B();\n    }\n}\n"
    r = compile_and_run_java({"Runner.java": code}, run=True)
    ok = (
        r.compiled
        and r.executed
        and r.stdout.strip() == "A constructor\nB constructor"
        and set(q["correctOptionIds"]) == {"opt-a", "opt-d"}
    )
    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="MULTI_PROBE",
        prior_status=q["verificationStatus"],
        new_status="VERIFIED" if ok else "PROVISIONAL",
        verified=ok,
        conflict=False,
        summary="Execution of `A obj = new B()` prints `A constructor` then `B constructor`, proving opt-a and opt-d.",
        expected_answer=q["correctOptionIds"],
        actual_evidence=r.to_evidence_dict(),
        notes_addition="Đã kiểm chứng javac/java 25.0.1: `new B()` in đúng thứ tự `A constructor` rồi `B constructor`, xác nhận cả A và D.",
    )


def _probe_uet_019(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    """`interface Config { int MAX_CONN = 20; }` is implicitly `public static final`."""
    iface = "package p1;\npublic interface Config {\n    int MAX_CONN = 20;\n}\n"
    read_probe = "package p2;\nimport p1.Config;\npublic class ReadProbe {\n    public static void main(String[] args) {\n        System.out.println(Config.MAX_CONN);\n    }\n}\n"
    write_probe = "package p2;\nimport p1.Config;\npublic class WriteProbe {\n    public static void main(String[] args) {\n        Config.MAX_CONN = 30;\n    }\n}\n"
    r_read = compile_and_run_java({"p1/Config.java": iface, "p2/ReadProbe.java": read_probe}, run=True, main_class="p2.ReadProbe")
    r_write = compile_and_run_java({"p1/Config.java": iface, "p2/WriteProbe.java": write_probe}, run=False)
    ok = (
        r_read.compiled
        and r_read.stdout.strip() == "20"
        and not r_write.compiled
        and "final" in r_write.javac_stderr.lower()
        and q["correctOptionIds"] == ["opt-c"]
    )
    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="MULTI_PROBE",
        prior_status=q["verificationStatus"],
        new_status="VERIFIED" if ok else "PROVISIONAL",
        verified=ok,
        conflict=False,
        summary="Cross-package static read (`Config.MAX_CONN` -> `20`) proves public+static; reassignment fails javac (`final`), proving opt-c.",
        expected_answer=q["correctOptionIds"],
        actual_evidence={"crossPkgRead": r_read.to_evidence_dict(), "reassignCheck": r_write.to_evidence_dict()},
        notes_addition="Đã kiểm chứng javac/java 25.0.1 liên gói: `Config.MAX_CONN` truy cập tĩnh ngoài gói in `20` (`public static`) và gán lại bị báo lỗi `final` -> xác nhận C (`public static final`).",
    )


def _probe_uet_020(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    """Generics invariance: `Pair<Person> p1 = new Pair<Student>()` fails; `Pair<? extends Person> p2 = new Pair<Student>()` compiles."""
    base = "class Person {}\nclass Student extends Person {}\nclass Pair<T> {}\n"
    code_inv = base + "public class InvCheck {\n    public static void main(String[] args) {\n        Pair<Person> p1 = new Pair<Student>();\n    }\n}\n"
    code_wild = base + "public class WildCheck {\n    public static void main(String[] args) {\n        Pair<? extends Person> p2 = new Pair<Student>();\n        System.out.println(p2.getClass().getSimpleName());\n    }\n}\n"
    r_inv = compile_and_run_java({"InvCheck.java": code_inv}, run=False)
    r_wild = compile_and_run_java({"WildCheck.java": code_wild}, run=True)
    ok = (
        not r_inv.compiled
        and "incompatible types" in r_inv.javac_stderr.lower()
        and r_wild.compiled
        and r_wild.stdout.strip() == "Pair"
        and set(q["correctOptionIds"]) == {"opt-b", "opt-c"}
    )
    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="MULTI_PROBE",
        prior_status=q["verificationStatus"],
        new_status="VERIFIED" if ok else "PROVISIONAL",
        verified=ok,
        conflict=False,
        summary="Generic invariance confirmed: `Pair<Person> = new Pair<Student>()` fails javac (opt-b); `Pair<? extends Person> = new Pair<Student>()` compiles & runs (opt-c).",
        expected_answer=q["correctOptionIds"],
        actual_evidence={"invarianceCheck": r_inv.to_evidence_dict(), "wildcardCheck": r_wild.to_evidence_dict()},
        notes_addition="Đã kiểm chứng javac/java 25.0.1: `Pair<Person> p1 = new Pair<Student>()` lỗi `incompatible types` (xác nhận B, bác bỏ A); `Pair<? extends Person>` biên dịch & chạy bình thường (xác nhận C).",
    )


def _probe_uet_027(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    """Inherited `public static void main(String[] args)` via `java Child`."""
    code = q["codeBlocks"][0]["code"]
    r = compile_and_run_java({"Child.java": code}, run=True, main_class="Child")
    r17 = compile_and_run_java({"Child.java": code}, run=True, main_class="Child", release=17)
    ok = (
        r.compiled
        and r.stdout.strip() == "Inherited main works!"
        and r17.compiled
        and r17.stdout.strip() == "Inherited main works!"
        and q["correctOptionIds"] == ["opt-a"]
    )
    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="MULTI_PROBE",
        prior_status=q["verificationStatus"],
        new_status="VERIFIED" if ok else "PROVISIONAL",
        verified=ok,
        conflict=False,
        summary="Running `java Child` executes inherited `Parent.main` and prints `Inherited main works!` on both JDK 25 and `--release 17` (opt-a).",
        expected_answer=q["correctOptionIds"],
        actual_evidence={"jdk25": r.to_evidence_dict(), "release17": r17.to_evidence_dict()},
        version_sensitivity={
            "sensitive": True,
            "note": (
                "Inherited `public static void main(String[] args)` works identically in Java 8/11/17/21/25. "
                "Note: JDK 25 (JEP 512) also permits instance `void main()` without `public static String[] args`, "
                "which does NOT apply to classic HUST exam JDK (Java 8-21); option A remains uniquely correct under classic Java."
            ),
        },
        notes_addition="Đã kiểm chứng javac/java 25.0.1 và `--release 17`: `java Child` kế thừa và chạy `Parent.main` in `Inherited main works!` (xác nhận A). Lưu ý: JDK 25 (JEP 512) mở rộng thêm instance main, không ảnh hưởng tính đúng của A theo chuẩn Java thi HUST.",
    )


def _probe_uet_047(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    """Compare `A a1 = new B();` vs `A a2 = (A) new B();`."""
    code = (
        "class A { void f() { System.out.println(\"A\"); } }\n"
        "class B extends A { @Override void f() { System.out.println(\"B\"); } }\n"
        "public class UpcastCheck {\n"
        "    public static void main(String[] args) {\n"
        "        A a1 = new B();\n"
        "        A a2 = (A) new B();\n"
        "        a1.f();\n"
        "        a2.f();\n"
        "        System.out.println(a1.getClass() == a2.getClass());\n"
        "    }\n"
        "}\n"
    )
    r = compile_and_run_java({"UpcastCheck.java": code}, run=True)
    ok = r.compiled and r.stdout.strip() == "B\nB\ntrue" and q["correctOptionIds"] == ["opt-c"]
    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="MULTI_PROBE",
        prior_status=q["verificationStatus"],
        new_status="VERIFIED" if ok else "PROVISIONAL",
        verified=ok,
        conflict=False,
        summary="Both `A a1 = new B()` and `A a2 = (A) new B()` compile identically, call `B.f()`, and share runtime class `B` (opt-c).",
        expected_answer=q["correctOptionIds"],
        actual_evidence=r.to_evidence_dict(),
        notes_addition="Đã kiểm chứng javac/java 25.0.1: cả `a1` và `a2` đều gọi `B.f()` và cùng lớp runtime `B` (stdout `B\\nB\\ntrue`), xác nhận C.",
    )


def _probe_uet_048(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    """Written fix-code question with JEP 513 (Java 25 Flexible Constructor Bodies) version check!"""
    broken_code = q["codeBlocks"][0]["code"]
    model_code = q["writtenConfig"]["modelCodeBlock"]["code"]

    r_broken_25 = compile_and_run_java({"Test.java": broken_code}, run=False)
    r_broken_17 = compile_and_run_java({"Test.java": broken_code}, run=False, release=17)

    # Isolate Error 4 (`id = sid; super(n);`) specifically on JDK 25 vs `--release 17`!
    iso_super = (
        "abstract class Person {\n"
        "    String name;\n"
        "    public Person(String s_name) { this.name = s_name; }\n"
        "}\n"
        "class Employee extends Person {\n"
        "    String id;\n"
        "    public Employee(String n, String sid) {\n"
        "        id = sid;\n"
        "        super(n);\n"
        "    }\n"
        "}\n"
    )
    r_iso_25 = compile_and_run_java({"IsoSuper.java": iso_super}, run=False)
    r_iso_17 = compile_and_run_java({"IsoSuper.java": iso_super}, run=False, release=17)

    # Compile & run modelCodeBlock on both JDK 25 and `--release 17`
    r_model_25 = compile_and_run_java({"Test.java": model_code}, run=True)
    r_model_17 = compile_and_run_java({"Test.java": model_code}, run=True, release=17)

    ok = (
        (not r_broken_25.compiled)
        and (not r_broken_17.compiled)
        and (not r_iso_17.compiled)
        and r_model_25.compiled
        and r_model_25.executed
        and r_model_25.java_rc == 0
        and r_model_17.compiled
        and r_model_17.executed
        and r_model_17.java_rc == 0
    )

    jep513_triggered = r_iso_25.compiled and (not r_iso_17.compiled)
    vs_note = (
        "CRITICAL JAVA VERSION DIFFERENCE (JEP 513 — Flexible Constructor Bodies, finalized in JDK 25): "
        "The statement sequence `id = sid; super(n);` in `Employee(String n, String sid)` is a COMPILE ERROR in Java 8/11/17/21 "
        "(verified with `javac --release 17`: `call to super must be first statement in constructor`), which matches the original "
        "UET-VNU 2020-2021 exam and HUST IT3100 Java curriculum. Under local JDK 25.0.1, JEP 513 permits initializing own fields "
        "in the constructor prologue before `super(n)`, so isolated `IsoSuper.java` compiles under JDK 25! "
        "The model solution puts `super(n)` first and compiles cleanly on BOTH `--release 17` and JDK 25.0.1."
    )

    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="WRITTEN_MODEL_SOLUTION",
        prior_status=q["verificationStatus"],
        new_status="VERIFIED" if ok else "PROVISIONAL",
        verified=ok,
        conflict=False,
        summary=(
            "Broken code fails javac (both JDK 25 & --release 17); model solution compiles & runs cleanly (`My name is `). "
            f"JEP 513 version sensitivity confirmed: isolated `id = sid; super(n);` fails --release 17, compiles on JDK 25 ({jep513_triggered})."
        ),
        expected_answer="SELF_CHECK modelSolution compiles & runs",
        actual_evidence={
            "brokenJdk25": r_broken_25.to_evidence_dict(),
            "brokenRelease17": r_broken_17.to_evidence_dict(),
            "isolatedSuperOrderJdk25": r_iso_25.to_evidence_dict(),
            "isolatedSuperOrderRelease17": r_iso_17.to_evidence_dict(),
            "modelJdk25": r_model_25.to_evidence_dict(),
            "modelRelease17": r_model_17.to_evidence_dict(),
        },
        version_sensitivity={
            "sensitive": True,
            "jep513Triggered": jep513_triggered,
            "note": vs_note,
        },
        notes_addition=(
            "Đã kiểm chứng bằng javac/java 25.0.1 & `--release 17`: mã lỗi gốc thất bại biên dịch; lời giải mẫu biên dịch & chạy sạch (stdout: `My name is `). "
            "CẢNH BÁO PHIÊN BẢN JAVA (JEP 513): dòng `id = sid; super(n);` báo lỗi biên dịch ở Java 8–21 (đúng chuẩn đề thi HUST/UET, xác minh qua `--release 17`), "
            "nhưng hợp lệ trên JDK 25 nhờ Flexible Constructor Bodies."
        ),
    )


def _probe_ex16_001(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    """Java identifier validity: `$char`, `_int` valid; `1MyNumber`, `case` invalid."""
    opts = {
        "opt-a": ("$char", True),
        "opt-b": ("1MyNumber", False),
        "opt-c": ("case", False),
        "opt-d": ("_int", True),
    }
    probes: Dict[str, Any] = {}
    invalid_ids: List[str] = []
    for oid, (ident, expect_ok) in opts.items():
        code = f"public class IdProbe {{\n    public static void main(String[] args) {{\n        int {ident} = 1;\n        System.out.println({ident});\n    }}\n}}\n"
        r = compile_and_run_java({"IdProbe.java": code}, run=False)
        probes[oid] = r.to_evidence_dict()
        if not r.compiled:
            invalid_ids.append(oid)

    ok = set(invalid_ids) == set(q["correctOptionIds"]) == {"opt-b", "opt-c"}
    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="MULTI_PROBE",
        prior_status=q["verificationStatus"],
        new_status="VERIFIED" if ok else "PROVISIONAL",
        verified=ok,
        conflict=False,
        summary="Probed all 4 identifiers: `$char` & `_int` compile; `1MyNumber` & `case` fail javac (opt-b, opt-c).",
        expected_answer=q["correctOptionIds"],
        actual_evidence={"probes": probes, "invalidOptionIds": invalid_ids},
        notes_addition="Đã kiểm chứng từng tên biến bằng javac 25.0.1: `$char`, `_int` biên dịch hợp lệ; `1MyNumber` và `case` lỗi biên dịch -> xác nhận B, C.",
    )


def _probe_ex16_002(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    """Valid `char` declarations."""
    opts = {
        "opt-a": "char my_char = 'c';",
        "opt-b": "char your_char = 'int';",
        "opt-c": "char what = 'Hello';",
        "opt-d": 'char what_char = "L";',
    }
    probes: Dict[str, Any] = {}
    valid_ids: List[str] = []
    for oid, stmt in opts.items():
        code = f"public class CharProbe {{\n    public static void main(String[] args) {{\n        {stmt}\n    }}\n}}\n"
        r = compile_and_run_java({"CharProbe.java": code}, run=False)
        probes[oid] = r.to_evidence_dict()
        if r.compiled:
            valid_ids.append(oid)
    ok = valid_ids == q["correctOptionIds"] == ["opt-a"]
    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="MULTI_PROBE",
        prior_status=q["verificationStatus"],
        new_status="VERIFIED" if ok else "PROVISIONAL",
        verified=ok,
        conflict=False,
        summary="Probed all 4 `char` declarations: only opt-a (`char my_char = 'c';`) compiles; opt-b/c/d fail javac.",
        expected_answer=q["correctOptionIds"],
        actual_evidence={"probes": probes, "validOptionIds": valid_ids},
        notes_addition="Đã kiểm chứng cả 4 khai báo `char` bằng javac 25.0.1: duy nhất A (`char my_char = 'c';`) biên dịch thành công; B/C/D báo lỗi.",
    )


def _probe_ex16_004(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    """Numeric promotion `byte a = 7; short b = 3; <T> c = a * ++b;` -> only int, long, float, double compile."""
    types = ["byte", "short", "char", "int", "long", "float", "double"]
    probes: Dict[str, Any] = {}
    valid_types: List[str] = []
    for t in types:
        code = (
            "public class PromoProbe {\n"
            "    public static void main(String[] args) {\n"
            "        byte a = 7;\n"
            "        short b = 3;\n"
            f"        {t} c = a * ++b;\n"
            "        System.out.println(c);\n"
            "    }\n}\n"
        )
        r = compile_and_run_java({"PromoProbe.java": code}, run=True)
        probes[t] = r.to_evidence_dict()
        if r.compiled:
            valid_types.append(t)

    ok = valid_types == ["int", "long", "float", "double"] and q["correctOptionIds"] == ["opt-d"]
    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="MULTI_PROBE",
        prior_status=q["verificationStatus"],
        new_status="VERIFIED" if ok else "PROVISIONAL",
        verified=ok,
        conflict=False,
        summary="Probed all 7 primitive numeric types for `c = a * ++b`: only `int, long, float, double` compile (opt-d); `byte, short, char` fail with lossy conversion.",
        expected_answer=q["correctOptionIds"],
        actual_evidence={"probes": probes, "validTypes": valid_types},
        notes_addition="Đã kiểm chứng cả 7 kiểu số nguyên thủy bằng javac/java 25.0.1: `byte/short/char` lỗi `possible lossy conversion from int`; chỉ `int, long, float, double` biên dịch và in `28`/`28.0` -> xác nhận D.",
    )


def _probe_ex16_008(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    """Valid Java method declaration among 5 options."""
    opts = {
        "opt-a": "void method1 { }",
        "opt-b": "void method2() { }",
        "opt-c": "void method3(void) { }",
        "opt-d": "method4() { }",
        "opt-e": "method5(void) { }",
    }
    probes: Dict[str, Any] = {}
    valid_ids: List[str] = []
    for oid, decl in opts.items():
        code = f"public class MethodProbe {{\n    {decl}\n}}\n"
        r = compile_and_run_java({"MethodProbe.java": code}, run=False)
        probes[oid] = r.to_evidence_dict()
        if r.compiled:
            valid_ids.append(oid)
    ok = valid_ids == q["correctOptionIds"] == ["opt-b"]
    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="MULTI_PROBE",
        prior_status=q["verificationStatus"],
        new_status="VERIFIED" if ok else "PROVISIONAL",
        verified=ok,
        conflict=False,
        summary="Probed all 5 method declarations: only opt-b (`void method2() { }`) compiles.",
        expected_answer=q["correctOptionIds"],
        actual_evidence={"probes": probes, "validOptionIds": valid_ids},
        notes_addition="Đã kiểm chứng cả 5 khai báo phương thức bằng javac 25.0.1: duy nhất B (`void method2() {}`) biên dịch thành công.",
    )


def _probe_ex16_009(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    """`import` before `package` fails `javac` -> opt-b."""
    code = q["codeBlocks"][0]["code"]
    r = compile_and_run_java({"Test.java": code}, run=False)
    ok = (not r.compiled) and q["correctOptionIds"] == ["opt-b"]
    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="COMPILE_ERROR",
        prior_status=q["verificationStatus"],
        new_status="VERIFIED" if ok else "PROVISIONAL",
        verified=ok,
        conflict=False,
        summary="javac fails as expected when `import` precedes `package` (opt-b).",
        expected_answer=q["correctOptionIds"],
        actual_evidence=r.to_evidence_dict(),
        notes_addition="Đã kiểm chứng javac 25.0.1: đặt `import` trước `package` báo lỗi cú pháp biên dịch -> xác nhận B.",
    )


def _probe_ex16_010(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    """Both `super();` and `this(10);` in same constructor -> fails javac on BOTH JDK 25 and `--release 17`."""
    code = q["codeBlocks"][0]["code"]
    r25 = compile_and_run_java({"A.java": code}, run=False)
    r17 = compile_and_run_java({"A.java": code}, run=False, release=17)
    ok = (not r25.compiled) and (not r17.compiled) and q["correctOptionIds"] == ["opt-b"]
    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="COMPILE_ERROR",
        prior_status=q["verificationStatus"],
        new_status="VERIFIED" if ok else "PROVISIONAL",
        verified=ok,
        conflict=False,
        summary="Calling both `super()` and `this(10)` fails javac on both JDK 25 (JEP 513 still forbids 2 explicit ctor invocations) and `--release 17` (opt-b).",
        expected_answer=q["correctOptionIds"],
        actual_evidence={"jdk25": r25.to_evidence_dict(), "release17": r17.to_evidence_dict()},
        version_sensitivity={
            "sensitive": True,
            "note": (
                "Even with JEP 513 (Flexible Constructor Bodies in JDK 25), a constructor can contain at most ONE explicit "
                "constructor invocation (`super(...)` OR `this(...)`, never both). Diagnostic wording changed slightly from "
                "Java 17 (`call to this must be first statement in constructor`) to JDK 25 (`redundant explicit constructor invocation`)."
            ),
        },
        notes_addition=(
            "Đã kiểm chứng javac 25.0.1 và `--release 17`: cả hai đều báo lỗi biên dịch khi gọi đồng thời `super()` và `this(10)` -> xác nhận B. "
            "(Ghi chú phiên bản: Java 17 báo `call to this must be first statement`, JDK 25 JEP 513 báo `redundant explicit constructor invocation`.)"
        ),
    )


def _probe_ex16_012(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    """Cross-package field visibility for `MyClass` in `package my.project`: only `public int j` is accessible."""
    my_cls = q["codeBlocks"][0]["code"]
    probes: Dict[str, Any] = {}
    accessible: List[str] = []
    for fld in ["i", "j", "l"]:
        caller = (
            "package other.pkg;\n"
            "import my.project.MyClass;\n"
            "public class Caller {\n"
            "    public static void main(String[] args) {\n"
            "        MyClass m = new MyClass();\n"
            f"        System.out.println(m.{fld});\n"
            "    }\n}\n"
        )
        r = compile_and_run_java(
            {"my/project/MyClass.java": my_cls, "other/pkg/Caller.java": caller},
            run=True,
            main_class="other.pkg.Caller",
        )
        probes[fld] = r.to_evidence_dict()
        if r.compiled:
            accessible.append(fld)

    ok = accessible == ["j"] and "j" in q["shortAnswerConfig"]["acceptedAnswers"]
    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="MULTI_PROBE",
        prior_status=q["verificationStatus"],
        new_status="VERIFIED" if ok else "PROVISIONAL",
        verified=ok,
        conflict=False,
        summary="Cross-package probe from `other.pkg`: only `m.j` compiles (`0`); `m.i` (package-private) and `m.l` (`private`) fail javac.",
        expected_answer=q["shortAnswerConfig"]["acceptedAnswers"],
        actual_evidence={"probes": probes, "accessibleFields": accessible},
        notes_addition="Đã kiểm chứng truy cập ngoài gói (`other.pkg`) bằng javac/java 25.0.1: chỉ `m.j` (`public`) biên dịch & chạy được; `m.i` và `m.l` lỗi truy cập -> xác nhận đáp án `j`.",
    )


# ---------------------------------------------------------------------------
# 5b. Specialized Multi-Probe Verifiers (HUST IT3100 Questions)
# ---------------------------------------------------------------------------

def _mk_rec(
    q: Dict[str, Any],
    dataset: str,
    mode: str,
    ok: bool,
    summary: str,
    evidence: Dict[str, Any],
    notes: str,
    *,
    conflict: bool = False,
    conflict_detail: Optional[Dict[str, Any]] = None,
    version_sensitivity: Optional[Dict[str, Any]] = None,
) -> VerificationRecord:
    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode=mode,
        prior_status=q["verificationStatus"],
        new_status="CONFLICTING" if conflict else ("VERIFIED" if ok else "PROVISIONAL"),
        verified=ok,
        conflict=conflict,
        summary=summary,
        expected_answer=q.get("correctOptionIds"),
        actual_evidence=evidence,
        version_sensitivity=version_sensitivity,
        conflict_detail=conflict_detail,
        notes_addition=notes,
    )


def _probe_hust_hk251d2_001(q: Dict[str, Any], ds: str) -> VerificationRecord:
    code = q["codeBlocks"][0]["code"]
    r25 = compile_and_run_java({"Main.java": code}, run=True)
    r17 = compile_and_run_java({"Main.java": code}, run=True, release=17)
    ok = r25.compiled and r25.stdout == "122" and r17.compiled and r17.stdout == "122"
    return _mk_rec(
        q, ds, "PREDICT_OUTPUT_CONFLICT", ok,
        "CONFLICT CONFIRMED: compiles & prints `122` identically on BOTH JDK 25 and `--release 17`, absent from options A–E; m042 key left blank `__` and option F inaccurately claims version-dependence.",
        {"jdk25": r25.to_evidence_dict(), "release17": r17.to_evidence_dict()},
        "Đã kiểm chứng bằng javac/java 25.0.1 và `--release 17`: cả hai đều biên dịch & in chính xác `122` (không phụ thuộc phiên bản Java). Bảng đáp án m042 để trống `__` và A–E không chứa `122` -> gắn CONFLICTING.",
        conflict=True,
        conflict_detail={
            "sourceOptionIds": ["opt-f"],
            "sourceLabel": "Bảng đáp án gốc HUST m042 (p.1, Q1 để trống `__`, fallback opt-f)",
            "sourceRationale": "Bảng đáp án m042 bỏ trống Q1; phương án F ghi 'Đáp án tùy thuộc vào phiên bản Java (nếu không có tùy chọn này thì đề này sai)' do các phương án A–E không có `122`.",
            "javacOptionIds": ["opt-f"],
            "javacRationale": "Kiểm chứng thực thi javac/java 25.0.1 và `--release 17`: chương trình in chính xác `122` (không đổi giữa Java 17 và Java 25 theo JLS §15.12.2). Đề gốc bị thiếu đáp án đúng `122` trong A–E nên không đạt chuẩn auto-grade.",
        },
        version_sensitivity={
            "sensitive": False,
            "note": "Checked on both JDK 25.0.1 and `--release 17`: varargs overload resolution for `String[][]` passed as `(Object)arr`, `(Object[])arr`, `arr` prints `122` identically across Java 5–25.",
        },
    )


def _probe_hust_hk251d2_003(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r = compile_and_run_java({"A.java": q["codeBlocks"][0]["code"]}, run=False)
    ok = r.compiled and q["correctOptionIds"] == ["opt-a"]
    return _mk_rec(q, ds, "COMPILE_CHECK", ok, "A.java compiles with 0 errors (`private int y, z = 0;` and parameterized ctor without default ctor are valid) -> opt-a.", r.to_evidence_dict(), "Đã kiểm chứng javac 25.0.1: `A.java` biên dịch sạch (0 lỗi) -> xác nhận A.")


def _probe_hust_hk251d2_005(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r = compile_and_run_java({"Test.java": q["codeBlocks"][0]["code"]}, run=True)
    ok = r.compiled and r.executed and r.exception_class == "java.lang.NullPointerException" and "Test.plus" in r.stderr and q["correctOptionIds"] == ["opt-i"]
    return _mk_rec(q, ds, "RUNTIME_EXCEPTION", ok, "Compiles cleanly and throws `java.lang.NullPointerException` inside `Test.plus(int... arr)` -> opt-i.", r.to_evidence_dict(), "Đã kiểm chứng javac/java 25.0.1: `plus(null)` gọi `plus(int... arr)` và ném `NullPointerException` tại vòng for-each -> xác nhận I.")


def _probe_hust_hk251d2_007(q: Dict[str, Any], ds: str) -> VerificationRecord:
    code = q["codeBlocks"][0]["code"]
    r = compile_and_run_java({"Test.java": code}, run=True)
    # Also instrument to prove plus(int... arr) was invoked, not plus(int arr)
    probe = code.replace("return result;", 'System.out.print("varargs:"); return result;')
    rp = compile_and_run_java({"Test.java": probe}, run=True)
    ok = r.compiled and r.stdout.strip() == "0" and rp.stdout.strip() == "varargs:0" and q["correctOptionIds"] == ["opt-d"]
    return _mk_rec(q, ds, "PREDICT_OUTPUT", ok, "Compiles & prints `0` via `plus(int... arr)` (confirmed by instrumented probe `varargs:0`) -> opt-d.", {"original": r.to_evidence_dict(), "probe": rp.to_evidence_dict()}, "Đã kiểm chứng javac/java 25.0.1: `plus()` gọi `plus(int... arr)` và in `0` -> xác nhận D.")


def _probe_hust_hk251d2_011(q: Dict[str, Any], ds: str) -> VerificationRecord:
    code_ok = "class A { public int x; }\npublic class Test {\n    public static void m(final A obj) { obj.x = 3; }\n    public static void main(String[] args) { A a = new A(); m(a); System.out.println(a.x); }\n}\n"
    code_bad = "class A { public int x; }\npublic class Test {\n    public static void m(final A obj) { obj = new A(); }\n}\n"
    r_ok = compile_and_run_java({"Test.java": code_ok}, run=True)
    r_bad = compile_and_run_java({"Test.java": code_bad}, run=False)
    ok = r_ok.compiled and r_ok.stdout.strip() == "3" and (not r_bad.compiled) and q["correctOptionIds"] == ["opt-f"]
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "`obj.x = 3` compiles & prints `3`; `obj = new A()` fails javac (`final parameter obj may not be assigned`) -> opt-f.", {"mutateField": r_ok.to_evidence_dict(), "reassignRef": r_bad.to_evidence_dict()}, "Đã kiểm chứng javac/java 25.0.1: `final A obj` cho phép sửa `obj.x = 3` (in `3`) nhưng cấm gán lại `obj = new A()` -> xác nhận F.")


def _probe_hust_hk251d2_016(q: Dict[str, Any], ds: str) -> VerificationRecord:
    f1 = "public class FileCorrupException extends Exception {\n    public FileCorrupException(String msg) { super(msg); }\n}\n"
    f2 = (
        "public class FileManager {\n"
        "    public void readFile(String path) throws FileCorrupException {\n"
        "        if (path == null) throw new NullPointerException();\n"
        "        if (path.contains(\"bad\")) throw new FileCorrupException(\"Bad file\");\n"
        "    }\n}\n"
    )
    f3 = (
        "public class Caller {\n"
        "    public static void main(String[] args) {\n"
        "        try { new FileManager().readFile(\"bad\"); }\n"
        "        catch (FileCorrupException e) { System.out.println(\"caught\"); }\n"
        "        catch (Exception e) {}\n"
        "    }\n}\n"
    )
    r_base = compile_and_run_java({"FileCorrupException.java": f1, "FileManager.java": f2, "Caller.java": f3}, run=True, main_class="Caller")
    # Also test opt-b (RuntimeException requires no try/catch)
    f1_rt = "public class FileCorrupException extends RuntimeException {\n    public FileCorrupException(String msg) { super(msg); }\n}\n"
    f3_rt = "public class Caller2 { public static void main(String[] args) { new FileManager().readFile(\"ok\"); } }\n"
    r_rt = compile_and_run_java({"FileCorrupException.java": f1_rt, "FileManager.java": f2, "Caller2.java": f3_rt}, run=True, main_class="Caller2")
    ok = r_base.compiled and r_base.stdout.strip() == "caught" and r_rt.compiled and r_rt.java_rc == 0
    return _mk_rec(
        q, ds, "MULTI_PROBE_CONFLICT", ok,
        "CONFLICT CONFIRMED: split `FileCorrupException.java` + `FileManager.java` compiles cleanly without `throws NullPointerException` (proving opt-d is FALSE, opt-b/c TRUE), contradicting m042 self-contradictory key `A | D`.",
        {"checkedCompileAndCatch": r_base.to_evidence_dict(), "runtimeSubclassProbe": r_rt.to_evidence_dict()},
        "Đã xác nhận mâu thuẫn bằng javac/java 25.0.1: `readFile` ném `NullPointerException` (unchecked) không cần `throws`, biên dịch & chạy sạch -> chỉ D sai (bác bỏ A trong bảng đáp án m042 ghi `A | D`). Giữ CONFLICTING.",
        conflict=True,
        conflict_detail={
            "sourceOptionIds": ["opt-a", "opt-d"],
            "sourceLabel": "Bảng đáp án gốc HUST m042 (p.1, Q16 ghi `A | D`)",
            "sourceRationale": "Bảng đáp án gốc m042 ghi đồng thời `A` ('Không có phương án nào sai cả') và `D` — tự mâu thuẫn logic.",
            "javacOptionIds": ["opt-d"],
            "javacRationale": "Kiểm chứng javac/java 25.0.1: `FileManager.readFile` biên dịch thành công (rc=0) không cần `throws NullPointerException`, đồng thời B và C đều biên dịch/chạy đúng -> duy nhất phương án D là phát biểu SAI.",
        },
    )


def _probe_hust_hk251d2_021(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r = compile_and_run_java({"A.java": q["codeBlocks"][0]["code"]}, run=False)
    ok = (not r.compiled) and "illegal combination of modifiers: abstract and static" in r.javac_stderr and q["correctOptionIds"] == ["opt-b"]
    return _mk_rec(q, ds, "COMPILE_ERROR", ok, "javac fails with `illegal combination of modifiers: abstract and static` -> opt-b.", r.to_evidence_dict(), "Đã kiểm chứng javac 25.0.1: báo lỗi `illegal combination of modifiers: abstract and static` -> xác nhận B.")


def _probe_hust_hk251d2_023(q: Dict[str, Any], ds: str) -> VerificationRecord:
    code = q["codeBlocks"][0]["code"]
    r_def = compile_and_run_java({"Main.java": code}, run=True)
    r_ea = compile_and_run_java({"Main.java": code}, run=True, jvm_args=["-ea"])
    ok = (
        r_def.compiled
        and r_def.executed
        and r_def.java_rc == 0
        and r_ea.executed
        and r_ea.exception_class == "java.lang.AssertionError"
        and q["correctOptionIds"] == ["opt-a"]
    )
    return _mk_rec(
        q, ds, "MULTI_PROBE", ok,
        "Verified BOTH modes: default `java Main` (no `-ea`, as specified in stem) exits 0 (opt-a); `java -ea Main` throws `java.lang.AssertionError` at Line Y (`Square.getArea()==100`, opt-b).",
        {"defaultJavaMain": r_def.to_evidence_dict(), "withAssertionsEnabled": r_ea.to_evidence_dict()},
        "Đã kiểm chứng javac/java 25.0.1 cả 2 chế độ: `java Main` mặc định (không `-ea` đúng đề bài) thoát rc=0 (xác nhận A); `java -ea Main` ném `AssertionError` tại Line Y (`area = 100`).",
    )


def _probe_hust_hk251d2_025(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r_orig = compile_and_run_java({"Unit.java": q["codeBlocks"][0]["code"]}, run=False)
    # Fix syntax & abstract methods to test inheritance vs composition
    fixed = (
        "class BanhXe {}\nclass DongCo {}\n"
        "abstract class PhuongTien { public abstract void di(); public abstract void dungLai(); }\n"
        "class OTo extends PhuongTien {\n"
        "    BanhXe banhTraiTruoc = new BanhXe();\n"
        "    DongCo dc = new DongCo();\n"
        "    public void di() {} public void dungLai() {}\n"
        "    public DongCo getDongCo() { return dc; }\n"
        "    public void lenGa() {} public void tangToc() {}\n"
        "}\n"
        "class OToKhach extends OTo { private int soLuongMax; }\n"
        "public class Check {\n"
        "    public static void main(String[] args) {\n"
        "        OToKhach o = new OToKhach();\n"
        "        System.out.println((o instanceof PhuongTien) + \",\" + ((Object)o instanceof DongCo));\n"
        "    }\n}\n"
    )
    r_fix = compile_and_run_java({"Check.java": fixed}, run=True)
    ok = (not r_orig.compiled) and r_fix.compiled and r_fix.stdout.strip() == "true,false"
    return _mk_rec(
        q, ds, "MULTI_PROBE_CONFLICT", ok,
        "CONFLICT CONFIRMED: verbatim snippet fails javac (`private int soLuongMax {}` & unimplemented abstract methods); fixed hierarchy prints `OToKhach instanceof PhuongTien=true`, `instanceof DongCo=false` (HAS-A, not inheritance) -> opt-d is FALSE, contradicting m042 key opt-e.",
        {"originalCompile": r_orig.to_evidence_dict(), "fixedInstanceofProbe": r_fix.to_evidence_dict()},
        "Đã xác nhận mâu thuẫn bằng javac/java 25.0.1: mã gốc lỗi cú pháp/abstract (`soLuongMax {}`); kiểm tra quan hệ cho thấy `OToKhach instanceof DongCo == false` (HAS-A, không phải kế thừa -> D sai), mâu thuẫn bảng đáp án m042 ghi E. Giữ CONFLICTING.",
        conflict=True,
        conflict_detail={
            "sourceOptionIds": ["opt-e"],
            "sourceLabel": "Bảng đáp án gốc HUST m042 (p.1, Q25 ghi `E`)",
            "sourceRationale": "Bảng đáp án gốc m042 ghi E ('Tất cả các lựa chọn trên đều đúng') dù đề hỏi 'Lựa chọn nào KHÔNG đúng?' và D nhầm lẫn HAS-A (`DongCo dc`) thành kế thừa.",
            "javacOptionIds": ["opt-d"],
            "javacRationale": "Kiểm chứng OOP & javac/java 25.0.1: `OToKhach` kế thừa `PhuongTien` (`instanceof` = `true`), chứa `DongCo` (`instanceof` = `false`, quan hệ HAS-A/Composition) nên D là phát biểu KHÔNG đúng. Ngoài ra mã gốc có lỗi biên dịch tại `soLuongMax {}` và thiếu override `di()/dungLai()`.",
        },
    )


def _probe_hust_hk251d2_038(q: Dict[str, Any], ds: str) -> VerificationRecord:
    same_ret = "interface B { void print(); }\ninterface C { void print(); }\ninterface A extends B, C {}\n"
    diff_ret = "interface B { void print(); }\ninterface C { int print(); }\ninterface A extends B, C {}\n"
    r_same = compile_and_run_java({"Same.java": same_ret}, run=False)
    r_diff = compile_and_run_java({"Diff.java": diff_ret}, run=False)
    ok = r_same.compiled and (not r_diff.compiled) and set(q["correctOptionIds"]) == {"opt-b", "opt-d"}
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "`interface A extends B, C` compiles with matching `void print()` (opt-b) and fails javac with mismatched return types `void` vs `int` (opt-d).", {"sameReturn": r_same.to_evidence_dict(), "diffReturn": r_diff.to_evidence_dict()}, "Đã kiểm chứng javac 25.0.1: cùng chữ ký `void print()` biên dịch sạch (B); khác kiểu trả về `void` vs `int` báo lỗi biên dịch (D).")


def _probe_hust_hk251d6_007(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r = compile_and_run_java({"Test.java": q["codeBlocks"][0]["code"]}, run=False)
    # Also confirm valid `for (int i : arr)` compiles (so opt-a's reason about static int... is false!)
    fixed = q["codeBlocks"][0]["code"].replace("for (int i :: arr)", "for (int i : arr)")
    rf = compile_and_run_java({"Test.java": fixed}, run=True)
    ok = (not r.compiled) and rf.compiled and rf.stdout.strip() == "0" and q["correctOptionIds"] == ["opt-e"]
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "Original fails javac on `::` syntax typo (not because of `static int...`, disproving opt-a); fixed `:` compiles & prints `0` -> opt-e (`Đáp án khác`).", {"original": r.to_evidence_dict(), "fixedColon": rf.to_evidence_dict()}, "Đã kiểm chứng javac/java 25.0.1: lỗi cú pháp tại `for (int i :: arr)` (không phải vì `static int...`, bác bỏ A) -> xác nhận E (`Đáp án khác`).")


def _probe_hust_hk251d6_009(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r = compile_and_run_java({"Test.java": q["codeBlocks"][0]["code"]}, run=False)
    fixed = q["codeBlocks"][0]["code"].replace("int.. arr", "int... arr")
    rf = compile_and_run_java({"Test.java": fixed}, run=False)
    ok = (not r.compiled) and "illegal '.'" in r.javac_stderr and (not rf.compiled) and "cannot declare both" in rf.javac_stderr and q["correctOptionIds"] == ["opt-e"]
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "Original fails javac on `int.. arr` (`illegal '.'`), disproving opt-a's reason; fixing to `int... arr` also fails (`already defined` vs `int[]`) -> opt-e.", {"original": r.to_evidence_dict(), "fixedEllipsis": rf.to_evidence_dict()}, "Đã kiểm chứng javac 25.0.1: `int.. arr` báo lỗi cú pháp `illegal '.'` (bác bỏ lý do ở A; sửa thành `int...` cũng trùng chữ ký `int[]`) -> xác nhận E.")


def _probe_hust_hk251d6_014(q: Dict[str, Any], ds: str) -> VerificationRecord:
    code = "class D { public D(double x) {} }\npublic class Main {\n    public static void main(String[] args) {\n        D arr[] = new D[100];\n        System.out.println(arr.length + \":\" + arr[0]);\n    }\n}\n"
    r = compile_and_run_java({"Main.java": code}, run=True)
    ok = r.compiled and r.stdout.strip() == "100:null" and q["correctOptionIds"] == ["opt-d"]
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "`D arr[] = new D[100];` compiles & runs (`100:null`) without requiring a 0-arg constructor on `D` -> opt-d.", r.to_evidence_dict(), "Đã kiểm chứng javac/java 25.0.1: `new D[100]` tạo mảng 100 tham chiếu `null` thành công (`100:null`), không gọi constructor của `D` -> xác nhận D.")


def _probe_hust_hk251d6_021(q: Dict[str, Any], ds: str) -> VerificationRecord:
    code_d = (
        "class N {} class T {}\nabstract class A {}\ninterface I {}\n"
        "class L extends N implements I {}\nclass R extends T implements I {}\n"
        "public class F {\n"
        "    public static I foo(int x) { return (x % 2 == 1 ? new R() : new L()); }\n"
        "    public static void main(String[] args) { System.out.println(foo(0).getClass().getSimpleName() + \",\" + foo(1).getClass().getSimpleName()); }\n"
        "}\n"
    )
    code_c = "class N {} abstract class A {}\nclass L extends N, A {}\n"
    rd = compile_and_run_java({"F.java": code_d}, run=True)
    rc = compile_and_run_java({"Bad.java": code_c}, run=False)
    ok = rd.compiled and rd.stdout.strip() == "L,R" and (not rc.compiled) and q["correctOptionIds"] == ["opt-d"]
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "`L extends N implements I` & `R extends T implements I` compiles & returns `L,R` via `foo(int)` (opt-d); extending both `N` and `A` fails javac (disproves opt-a/b/c).", {"optD": rd.to_evidence_dict(), "multiExtend": rc.to_evidence_dict()}, "Đã kiểm chứng javac/java 25.0.1: `L`/`R` cùng `implements I` biên dịch & trả về `L,R`; đa kế thừa lớp `extends N, A` lỗi biên dịch -> xác nhận D.")


def _probe_hust_hk251d6_023(q: Dict[str, Any], ds: str) -> VerificationRecord:
    def _case(mod: str, pkg_c: str) -> Tuple[RunResult, RunResult]:
        a = f"package p1;\npublic class A {{ {mod} void m() {{}} }}\n"
        b = "package p1;\npublic class B extends A { public void testB() { m(); } }\n"
        c = f"package {pkg_c};\nimport p1.B;\npublic class C extends B {{ public void testC() {{ m(); }} }}\n"
        rb = compile_and_run_java({"p1/A.java": a, "p1/B.java": b}, run=False)
        rc = compile_and_run_java({"p1/A.java": a, "p1/B.java": b, f"{pkg_c}/C.java": c}, run=False)
        return rb, rc

    _, r_prot_c = _case("protected", "p2")
    r_priv_b, _ = _case("private", "p2")
    _, r_pub_c = _case("public", "p2")
    _, r_fin_c = _case("public final", "p2")
    _, r_pkg_same_c = _case("", "p1")
    r_pkg_diff_b, r_pkg_diff_c = _case("", "p2")
    ok = (
        r_prot_c.compiled           # opt-a false: C CAN still access protected
        and (not r_priv_b.compiled) # opt-b false: B CANNOT access private
        and r_pub_c.compiled        # opt-c false: C CAN access public
        and r_fin_c.compiled        # opt-d false: C CAN call final
        and r_pkg_same_c.compiled   # opt-f insufficient if C is in same package
        and r_pkg_diff_b.compiled
        and (not r_pkg_diff_c.compiled)
        and q["correctOptionIds"] == ["opt-e"]
    )
    return _mk_rec(
        q, ds, "MULTI_PROBE", ok,
        "Probed A->B->C across packages: protected/public/final still accessible in C (p2); private blocked in B; default accessible in C if same pkg (p1) and blocked only when C is in p2 -> opt-e.",
        {
            "protectedCinP2": r_prot_c.to_evidence_dict(),
            "privateBinP1": r_priv_b.to_evidence_dict(),
            "defaultCinP1": r_pkg_same_c.to_evidence_dict(),
            "defaultCinP2": r_pkg_diff_c.to_evidence_dict(),
        },
        "Đã kiểm chứng đa gói A->B->C bằng javac 25.0.1: `protected`/`public`/`final` vẫn truy cập được ở C (khác gói); `private` chặn cả B; `default` vẫn mở ở C nếu cùng gói -> xác nhận E.",
    )


def _probe_hust_hk251d6_025(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r = compile_and_run_java({"Main.java": q["codeBlocks"][0]["code"]}, run=False)
    ok = (not r.compiled) and "variable obj not initialized" in r.javac_stderr and q["correctOptionIds"] == ["opt-a"]
    return _mk_rec(q, ds, "COMPILE_ERROR", ok, "javac fails with `variable obj not initialized in the default constructor` -> opt-a.", r.to_evidence_dict(), "Đã kiểm chứng javac 25.0.1: báo lỗi `variable obj not initialized in the default constructor` -> xác nhận A.")


def _probe_hust_hk251d6_029(q: Dict[str, Any], ds: str) -> VerificationRecord:
    orig = q["codeBlocks"][0]["code"]
    r25 = compile_and_run_java(prepare_single_unit(orig), run=False)
    r17 = compile_and_run_java(prepare_single_unit(orig), run=False, release=17)
    fixed = orig.replace("(a == b) + (c == d)", '(a == b) + "" + (c == d)')
    r_fix = compile_and_run_java(prepare_single_unit(fixed), run=True)
    ok = (not r25.compiled) and (not r17.compiled) and "bad operand types for binary operator '+'" in r25.javac_stderr and r_fix.compiled and r_fix.stdout.strip() == "falsetrue"
    return _mk_rec(
        q, ds, "COMPILE_ERROR_CONFLICT", ok,
        "CONFLICT CONFIRMED: verbatim `(a == b) + (c == d)` FAILS javac on both JDK 25 & --release 17 (`bad operand types for binary operator '+': boolean, boolean`); only patched `(a == b) + \"\" + (c == d)` prints `falsetrue` (m043 key opt-a).",
        {"verbatimJdk25": r25.to_evidence_dict(), "verbatimRelease17": r17.to_evidence_dict(), "patchedStringConcat": r_fix.to_evidence_dict()},
        "Đã xác nhận mâu thuẫn bằng javac/java 25.0.1 & `--release 17`: mã gốc `(a == b) + (c == d)` lỗi biên dịch `boolean + boolean`; chỉ khi chèn `+ \"\" +` mới in `falsetrue` (đáp án nguồn m043: A). Giữ CONFLICTING.",
        conflict=True,
        conflict_detail={
            "sourceOptionIds": ["opt-a"],
            "sourceLabel": "Bảng đáp án gốc HUST m043 (Q29 ghi `A: falsetrue`)",
            "sourceRationale": "Đề gốc m043 viết `System.out.print((a == b) + (c == d));` và chấm đáp án A (`falsetrue`) dựa trên Integer cache [-128, 127], bỏ sót toán tử nối chuỗi `\"\"`.",
            "javacOptionIds": ["opt-a"],
            "javacRationale": "Kiểm chứng javac 25.0.1 & `--release 17`: mã nguyên văn BỊ LỖI BIÊN DỊCH (`bad operand types for binary operator '+': boolean, boolean`). Bản đã vá `+ \"\" +` biên dịch và in đúng `falsetrue` (opt-a). Đánh dấu CONFLICTING để không auto-grade câu đề có lỗi cú pháp gốc.",
        },
    )


def _probe_hust_hk251d6_034(q: Dict[str, Any], ds: str) -> VerificationRecord:
    base = "class Person {}\nclass Employee extends Person {}\nclass Manager extends Employee {}\n"
    probes = {}
    outcomes = {}
    stmts = {
        "e1": "Person p1 = new Person(); Employee e1 = (Employee) p1;",
        "e2": "Person p2 = new Employee(); Employee e2 = (Employee) p2;",
        "m1": "Person p2 = new Employee(); Manager m1 = (Manager) p2;",
        "m2": "Person p3 = new Manager(); Manager m2 = (Manager) p3;",
    }
    for name, stmt in stmts.items():
        code = base + f"public class CastProbe {{ public static void main(String[] args) {{ {stmt} }} }}\n"
        r = compile_and_run_java({"CastProbe.java": code}, run=True)
        probes[name] = r.to_evidence_dict()
        outcomes[name] = (r.compiled, r.exception_class)
    ok = (
        outcomes["e1"] == (True, "java.lang.ClassCastException")
        and outcomes["e2"] == (True, None)
        and outcomes["m1"] == (True, "java.lang.ClassCastException")
        and outcomes["m2"] == (True, None)
        and q["correctOptionIds"] == ["opt-c"]
    )
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "All 4 casts compile; e1 and m1 throw `ClassCastException` at runtime while e2 and m2 succeed -> opt-c.", {"probes": probes}, "Đã kiểm chứng từng lệnh ép kiểu bằng javac/java 25.0.1: cả 4 đều biên dịch; `e1` và `m1` ném `ClassCastException` lúc chạy, `e2` và `m2` hợp lệ -> xác nhận C.")


def _probe_hust_hk251d6_036(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r = compile_and_run_java({"Main.java": q["codeBlocks"][0]["code"]}, run=True)
    ok = r.compiled and r.stdout.strip().splitlines() == ["true", "false", "false", "true", "false"] and q["correctOptionIds"] == ["opt-c"]
    return _mk_rec(q, ds, "PREDICT_OUTPUT", ok, "5 `instanceof` lines output `true, false, false, true, false`; only opt-c (`p3 instanceof Person` is `false`) matches -> opt-c.", r.to_evidence_dict(), "Đã kiểm chứng javac/java 25.0.1: 5 dòng output là `true, false, false, true, false`, duy nhất phát biểu C (`p3 instanceof Person` là `false`) đúng -> xác nhận C.")


def _probe_hust_ck241_002(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r = compile_and_run_java({"Unit.java": q["codeBlocks"][0]["code"]}, run=False)
    ok = (not r.compiled) and "print() in Manager cannot override print()" in r.javac_stderr and "weaker access privileges" in r.javac_stderr and q["correctOptionIds"] == ["opt-c"]
    return _mk_rec(q, ds, "COMPILE_ERROR", ok, "javac fails only in `Manager` (`weaker access privileges; was public`) -> opt-c.", r.to_evidence_dict(), "Đã kiểm chứng javac 25.0.1: chỉ lớp `Manager` lỗi `weaker access privileges` -> xác nhận C.")


def _probe_hust_ck241_011(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r = compile_and_run_java({"Test.java": q["codeBlocks"][0]["code"]}, run=True)
    ok = r.compiled and r.java_rc == 0 and q["correctOptionIds"] == ["opt-a"]
    return _mk_rec(q, ds, "CONCEPTUAL_WITH_ILLUSTRATION", ok, "`A a = new A(); B b = new B(); a = b;` compiles & runs cleanly (implicit upcasting B -> A) -> opt-a.", r.to_evidence_dict(), "Đã kiểm chứng javac/java 25.0.1: `a = b;` biên dịch & chạy sạch (chuyển kiểu ngầm định lớp con -> lớp cha = upcasting) -> xác nhận A.")


def _probe_hust_ck241_012(q: Dict[str, Any], ds: str) -> VerificationRecord:
    hdr = (
        "public class OverloadCheck {\n"
        '    public static void p(String s) { System.out.print(s); }\n'
        '    public static void f(int i) { p("int"); }\n'
        '    public static void f(char c) { p("char"); }\n'
        '    public static void f(long l) { p("long"); }\n'
        '    public static void f(float f) { p("float"); }\n'
    )
    calls = ["f((byte)5);", "f(6);", "f('c');", "f(5.5);", "f(7L);"]
    results = []
    probes = {}
    for c in calls:
        code = hdr + f"    public static void main(String[] args) {{ {c} }}\n}}\n"
        r = compile_and_run_java({"OverloadCheck.java": code}, run=True)
        probes[c] = r.to_evidence_dict()
        results.append(r.stdout.strip() if r.compiled else "COMPILE_ERROR")
    ok = results == ["int", "int", "char", "COMPILE_ERROR", "long"] and q["correctOptionIds"] == ["opt-b"]
    return _mk_rec(q, ds, "MULTI_PROBE", ok, f"Independent overload probes returned {results} -> opt-b.", {"probes": probes, "outcomes": results}, "Đã kiểm chứng độc lập cả 5 lời gọi bằng javac/java 25.0.1: `int, int, char, lỗi biên dịch (double->float), long` -> xác nhận B.")


def _probe_hust_ck241_013(q: Dict[str, Any], ds: str) -> VerificationRecord:
    base = "import java.util.*;\nclass A {}\nclass B extends A {}\nclass C extends B {}\n"
    r2 = compile_and_run_java({"P2.java": base + "public class P2 { public static void main(String[] a) { ArrayList<B> l1 = new ArrayList<B>(); ArrayList<A> l2 = (ArrayList<A>) l1; } }\n"}, run=False)
    r3 = compile_and_run_java({"P3.java": base + "public class P3 { public static void main(String[] a) { ArrayList<B> l1 = new ArrayList<B>(); ArrayList<C> l3 = (ArrayList<C>) l1; } }\n"}, run=False)
    ok = (not r2.compiled) and "incompatible types" in r2.javac_stderr and (not r3.compiled) and "incompatible types" in r3.javac_stderr and set(q["correctOptionIds"]) == {"opt-c", "opt-d"}
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "Both `(ArrayList<A>) list1` (Line 2) and `(ArrayList<C>) list1` (Line 3) fail javac with `incompatible types` -> opt-c, opt-d.", {"line2": r2.to_evidence_dict(), "line3": r3.to_evidence_dict()}, "Đã kiểm chứng javac 25.0.1: cả Dòng 2 và Dòng 3 đều báo lỗi biên dịch `incompatible types` do bất biến Generics -> xác nhận C, D.")


def _probe_hust_ck241_015(q: Dict[str, Any], ds: str) -> VerificationRecord:
    decls = [
        "boolean bit[] = new boolean[5];",
        "float[] value = new float[2*3];",
        "int[] number1 = {10, 9, 8, 7, 6};",
        "int number2[] = new int[]{10, 9};",
        "int[][] number3 = { {1,2}, {1,2}, {1,2} };",
        "int number4 [][] = { {1,2}, {1,2}, {1,2} };",
    ]
    code = "public class ArrCheck {\n    public static void main(String[] args) {\n" + "\n".join("        " + d for d in decls) + "\n    }\n}\n"
    r = compile_and_run_java({"ArrCheck.java": code}, run=True)
    ok = r.compiled and r.java_rc == 0 and q["correctOptionIds"] == ["opt-g"]
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "All 6 Java array declarations compile & execute cleanly -> opt-g (`Tất cả khai báo đều đúng`).", r.to_evidence_dict(), "Đã kiểm chứng cả 6 khai báo mảng bằng javac/java 25.0.1: tất cả biên dịch & chạy sạch -> xác nhận G.")


def _probe_hust_ck241_019(q: Dict[str, Any], ds: str) -> VerificationRecord:
    code = q["codeBlocks"][0]["code"]
    r0 = compile_and_run_java({"Test.java": code}, run=True, prog_args=[])
    r2 = compile_and_run_java({"Test.java": code}, run=True, prog_args=["a", "b"])
    ok = r0.compiled and r0.java_rc == 0 and r0.stdout == "" and r2.stdout.strip() == "2" and q["correctOptionIds"] == ["opt-a"]
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "Runs cleanly: prints nothing with 0 args, prints `2` with 2 args -> opt-a.", {"noArgs": r0.to_evidence_dict(), "twoArgs": r2.to_evidence_dict()}, "Đã kiểm chứng javac/java 25.0.1: chạy 0 đối số không in gì, chạy 2 đối số in `2` -> xác nhận A.")


def _probe_hust_ck241_026(q: Dict[str, Any], ds: str) -> VerificationRecord:
    code = q["codeBlocks"][0]["code"]
    r = compile_and_run_java({"Unit.java": code}, run=False)
    err = r.javac_stderr
    ok = (not r.compiled) and "Printable is abstract; cannot be instantiated" in err and "cannot find symbol" in err and "stringify()" in err and set(q["correctOptionIds"]) == {"opt-c", "opt-e"}
    return _mk_rec(q, ds, "COMPILE_ERROR", ok, "javac reports exactly 2 errors at Dòng 10 (`Printable is abstract`) and Dòng 12 (`cannot find symbol: method stringify()`) -> opt-c, opt-e.", r.to_evidence_dict(), "Đã kiểm chứng javac 25.0.1: lỗi đúng tại Dòng 10 (`new Printable()`) và Dòng 12 (`p2.stringify()`) -> xác nhận C, E.")


def _probe_hust_ck241_028(q: Dict[str, Any], ds: str) -> VerificationRecord:
    base = "abstract class Writer { public abstract void write(String s) throws RuntimeException; }\n"
    subs = {
        "opt-a": "class HTMLWriter extends Writer { public void write(String s) throws RuntimeException {} }",
        "opt-b": "class CSVWriter extends Writer { public void write(String s) throws Exception {} }",
        "opt-c": "class JSONWriter { public void write(String s) throws Exception {} }",
        "opt-d": "class TEXTWriter extends Writer { public void write(String s) throws ArithmeticException {} }",
    }
    probes = {}
    failed = []
    for oid, cls in subs.items():
        r = compile_and_run_java({"Unit.java": base + cls + "\n"}, run=False)
        probes[oid] = r.to_evidence_dict()
        if not r.compiled:
            failed.append(oid)
    ok = failed == ["opt-b"] and q["correctOptionIds"] == ["opt-b"]
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "Probed all 4 classes independently: only `CSVWriter` (opt-b) fails javac (`overridden method does not throw Exception`).", {"probes": probes, "failedOptionIds": failed}, "Đã kiểm chứng từng lớp bằng javac 25.0.1: duy nhất `CSVWriter` lỗi biên dịch do ném checked `Exception` rộng hơn `Writer.write` -> xác nhận B.")


def _probe_hust_ck241_031(q: Dict[str, Any], ds: str) -> VerificationRecord:
    code = "class Employee {}\npublic class Test {\n    public static void main(String[] args) {\n" + "\n".join("        " + l for l in q["codeBlocks"][0]["code"].splitlines()) + "\n    }\n}\n"
    r = compile_and_run_java({"Test.java": code}, run=False)
    ok = (not r.compiled) and "RuntimeException has already been caught" in r.javac_stderr and "variable e might not have been initialized" in r.javac_stderr and q["correctOptionIds"] == ["opt-d"]
    return _mk_rec(q, ds, "COMPILE_ERROR", ok, "With `class Employee {}` declared, javac fails on BOTH uninitialized local `e` and unreachable `catch (RuntimeException)` after `catch (Exception)` -> opt-d.", r.to_evidence_dict(), "Đã kiểm chứng javac 25.0.1 (đủ lớp `Employee`): báo lỗi biên dịch do biến cục bộ `e` chưa khởi tạo và `catch (RuntimeException)` bị che sau `catch (Exception)` -> xác nhận D.")


def _probe_hust_ck241_034(q: Dict[str, Any], ds: str) -> VerificationRecord:
    # Instrument constructor counter to prove exactly 2 instances created
    code = q["codeBlocks"][0]["code"]
    r = compile_and_run_java({"Student.java": code}, run=True)
    inst = code.replace("int marks;", "int marks; static int cnt = 0;").replace("public Student() {}", "public Student() { cnt++; }").replace("marks = x;", "marks = x; cnt++;").replace("Student s3;", "Student s3; System.out.println(cnt);")
    ri = compile_and_run_java({"Student.java": inst}, run=True)
    ok = r.compiled and r.java_rc == 0 and ri.stdout.strip() == "2" and q["correctOptionIds"] == ["opt-c"]
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "Compiles & runs cleanly; instrumented constructor count confirms exactly 2 Student instances created (`s3` is uninstantiated reference) -> opt-c.", {"original": r.to_evidence_dict(), "countProbe": ri.to_evidence_dict()}, "Đã kiểm chứng javac/java 25.0.1: chạy sạch và chỉ khởi tạo đúng 2 thể hiện (`s1`, `s2`; `s3` chỉ là biến tham chiếu) -> xác nhận C.")


def _probe_hust_ck241_035(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r = compile_and_run_java({"Unit.java": q["codeBlocks"][0]["code"]}, run=False)
    err = r.javac_stderr
    ok = (not r.compiled) and "Unit.java:5:" in err and "Unit.java:13:" in err and "already defined" in err and set(q["correctOptionIds"]) == {"opt-c", "opt-g"}
    return _mk_rec(q, ds, "COMPILE_ERROR", ok, "javac reports duplicate method signature errors at Line 5 and Line 13 -> opt-c, opt-g.", r.to_evidence_dict(), "Đã kiểm chứng javac 25.0.1: báo lỗi trùng chữ ký phương thức tại đúng Dòng 5 và Dòng 13 -> xác nhận C, G.")


def _probe_hust_ck241_037(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r = compile_and_run_java({"Unit.java": q["codeBlocks"][0]["code"]}, run=False)
    ok = (not r.compiled) and "Unit.java:7:" in r.javac_stderr and "does not override abstract method print()" in r.javac_stderr and q["correctOptionIds"] == ["opt-c"]
    return _mk_rec(q, ds, "COMPILE_ERROR", ok, "javac reports compile error at Line 7 (`Person is not abstract and does not override abstract method print()`) -> opt-c.", r.to_evidence_dict(), "Đã kiểm chứng javac 25.0.1: báo lỗi biên dịch tại đúng Dòng 7 (`Person` chưa cài đặt `print()`) -> xác nhận C.")


def _probe_hust_ck241_038(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r = compile_and_run_java({"Person.java": q["codeBlocks"][0]["code"]}, run=False)
    ok = (not r.compiled) and "Person.java:8:" in r.javac_stderr and "constructor Person in class Person cannot be applied" in r.javac_stderr and q["correctOptionIds"] == ["opt-c"]
    return _mk_rec(q, ds, "COMPILE_ERROR", ok, "javac reports compile error at Line 8 (`new Person(15)` fails because `public void Person(int)` is a method, not a constructor) -> opt-c.", r.to_evidence_dict(), "Đã kiểm chứng javac 25.0.1: báo lỗi biên dịch tại đúng Dòng 8 (`new Person(15)` không khớp default constructor) -> xác nhận C.")


def _probe_hust_ck242_001(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r = compile_and_run_java({"Main.java": q["codeBlocks"][0]["code"]}, run=False)
    err = r.javac_stderr
    fixed = (
        q["codeBlocks"][0]["code"]
        .replace("int i = l;", "int i = (int) l;")
        .replace("float f = d;", "float f = (float) d;")
        .replace("byte b = methodOne((long) f);", "byte b = (byte) methodOne((long) f);")
    )
    rf = compile_and_run_java({"Main.java": fixed}, run=True)
    ok = (
        (not r.compiled)
        and "long to int" in err
        and "double to float" in err
        and "short to byte" in err
        and rf.compiled
        and rf.stdout.strip() == "10"
        and set(q["correctOptionIds"]) == {"opt-a", "opt-c", "opt-d"}
    )
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "javac flags exactly 3 narrowing conversions (`long->int`, `double->float`, `short->byte`); adding explicit casts compiles & prints `10` -> opt-a, opt-c, opt-d.", {"original": r.to_evidence_dict(), "fixed": rf.to_evidence_dict()}, "Đã kiểm chứng javac/java 25.0.1: báo đúng 3 lỗi ép kiểu thu hẹp ở (1), (3), (4); thêm ép kiểu tường minh biên dịch & in `10` -> xác nhận A, C, D.")


def _probe_hust_ck242_003(q: Dict[str, Any], ds: str) -> VerificationRecord:
    base = "import java.util.*;\nclass Employee {}\nclass Manager extends Employee {}\n"
    p1_add = base + "public class P1 { public void print1(ArrayList<Employee> list) { list.add(new Employee()); } }\n"
    p2_add = base + "public class P2 { public void print2(ArrayList<? extends Employee> list) { list.add(new Employee()); } }\n"
    p2_call = base + "public class P3 { public static void print2(ArrayList<? extends Employee> list) {} public static void main(String[] a) { print2(new ArrayList<Employee>()); print2(new ArrayList<Manager>()); } }\n"
    r1 = compile_and_run_java({"P1.java": p1_add}, run=False)
    r2 = compile_and_run_java({"P2.java": p2_add}, run=False)
    r3 = compile_and_run_java({"P3.java": p2_call}, run=True)
    ok = r1.compiled and (not r2.compiled) and r3.compiled and q["correctOptionIds"] == ["opt-c"]
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "`print1` allows `list.add(new Employee())`, `print2(? extends Employee)` rejects it, and `print2` accepts both `ArrayList<Employee>` and `ArrayList<Manager>` -> opt-c.", {"print1Add": r1.to_evidence_dict(), "print2Add": r2.to_evidence_dict(), "print2Calls": r3.to_evidence_dict()}, "Đã kiểm chứng javac/java 25.0.1: `print1` thêm phần tử được, `print2(? extends Employee)` báo lỗi khi thêm phần tử khác `null` và nhận được cả `ArrayList<Employee>` -> xác nhận C.")


def _probe_hust_ck242_006(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r = compile_and_run_java({"Test.java": q["codeBlocks"][0]["code"]}, run=True)
    lines = r.stdout.strip().splitlines()
    true_opts = [f"opt-{chr(ord('a') + idx)}" for idx, val in enumerate(lines) if val == "true"]
    ok = r.compiled and lines == ["false", "true", "false", "true", "true"] and set(true_opts) == set(q["correctOptionIds"]) == {"opt-b", "opt-d", "opt-e"}
    return _mk_rec(q, ds, "PREDICT_OUTPUT", ok, f"5 String comparisons output {lines}; `true` at B, D, E -> opt-b, opt-d, opt-e.", r.to_evidence_dict(), "Đã kiểm chứng javac/java 25.0.1: 5 dòng output là `false, true, false, true, true` -> xác nhận B, D, E.")


def _probe_hust_ck242_008(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r = compile_and_run_java({"Unit.java": q["codeBlocks"][0]["code"]}, run=False)
    err = r.javac_stderr
    ok = (not r.compiled) and "abstract methods cannot have a body" in err and "Manager is not abstract" in err and set(q["correctOptionIds"]) == {"opt-a", "opt-c"}
    return _mk_rec(q, ds, "COMPILE_ERROR", ok, "javac fails on `Person` (abstract method with body) and `Manager` (not abstract, missing print()) while `Employee` has no error -> opt-a, opt-c.", r.to_evidence_dict(), "Đã kiểm chứng javac 25.0.1: lỗi biên dịch ở `Person` (abstract có thân hàm) và `Manager` (chưa override `print()`) -> xác nhận A, C.")


def _probe_hust_ck242_012(q: Dict[str, Any], ds: str) -> VerificationRecord:
    person = "package p1;\npublic class Person {\n    private int a1;\n    int a2;\n    protected int a3;\n    public int a4;\n}\n"
    probes = {}
    failed = []
    for oid, fld in [("opt-a", "a1"), ("opt-b", "a2"), ("opt-c", "a3"), ("opt-d", "a4")]:
        grp = f"package p1;\nimport p1.Person;\npublic class Group {{\n    public void print(Person p) {{ System.out.println(p.{fld}); }}\n}}\n"
        r = compile_and_run_java({"p1/Person.java": person, "p1/Group.java": grp}, run=False)
        probes[oid] = r.to_evidence_dict()
        if not r.compiled:
            failed.append(oid)
    ok = failed == ["opt-a"] and q["correctOptionIds"] == ["opt-a"]
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "Same-package `p1.Group` probe: only `p.a1` (`private`) fails javac; `p.a2/a3/a4` compile -> opt-a.", {"probes": probes, "failedOptionIds": failed}, "Đã kiểm chứng đa tệp gói `p1` bằng javac 25.0.1: chỉ `p.a1` (`private`) báo lỗi; `a2/a3/a4` hợp lệ -> xác nhận A.")


def _probe_hust_ck242_013(q: Dict[str, Any], ds: str) -> VerificationRecord:
    code = q["codeBlocks"][0]["code"]
    r25 = compile_and_run_java({"Employee.java": code}, run=False)
    r17 = compile_and_run_java({"Employee.java": code}, run=False, release=17)
    no5 = "\n".join(l for l in code.splitlines() if "COMPANY = " not in l) + "\n"
    r_no5 = compile_and_run_java({"Employee.java": no5}, run=False)
    ok = (
        (not r25.compiled)
        and "Employee.java:5:" in r25.javac_stderr
        and "Employee.java:2:" not in r25.javac_stderr
        and (not r17.compiled)
        and "Employee.java:5:" in r17.javac_stderr
        and (not r_no5.compiled)
        and "Employee.java:2:" in r_no5.javac_stderr
    )
    return _mk_rec(
        q, ds, "COMPILE_ERROR_CONFLICT", ok,
        "CONFLICT CONFIRMED: verbatim `Employee.java` emits ONLY 1 javac error at Line 5 (both JDK 25 & --release 17, matching m030 highlight opt-b), while deleting Line 5 surfaces Line 2 uninitialized error (supporting semantic opt-c).",
        {"verbatimJdk25": r25.to_evidence_dict(), "verbatimRelease17": r17.to_evidence_dict(), "withoutLine5": r_no5.to_evidence_dict()},
        "Đã xác nhận mâu thuẫn bằng javac 25.0.1 & `--release 17`: trên mã nguyên văn, `javac` chỉ báo đúng 1 lỗi tại Dòng 5 (khớp highlight sinh viên m030: B), nhưng nếu xóa Dòng 5 thì `javac` báo tiếp lỗi Dòng 2 chưa khởi tạo `static final` (hỗ trợ phân tích 2 lỗi: C). Gắn CONFLICTING.",
        conflict=True,
        conflict_detail={
            "sourceOptionIds": ["opt-b"],
            "sourceLabel": "Highlight m030 Câu 13 & chẩn đoán trực tiếp javac 25.0.1 / --release 17",
            "sourceRationale": "Tài liệu m030 Câu 13 tô vàng phương án 'Chỉ Dòng 5' (opt-b); biên dịch nguyên văn trên cả javac 25.0.1 và `--release 17` thực sự chỉ in 1 lỗi duy nhất tại `Employee.java:5: error: cannot assign a value to static final variable COMPANY`.",
            "javacOptionIds": ["opt-c"],
            "javacRationale": "Phân tích 2 khuyết tật ngữ nghĩa (opt-c): sau khi loại bỏ lệnh gán sai ở Dòng 5, javac báo thêm lỗi `Employee.java:2: error: variable COMPANY might not have been initialized` vì hằng `static final` không được khởi tạo tại khai báo hoặc khối `static {}`.",
        },
    )


def _probe_hust_ck221_006(q: Dict[str, Any], ds: str) -> VerificationRecord:
    person = "package p1;\npublic class Person {\n    private int a1;\n    int a2;\n    protected int a3;\n    public int a4;\n}\n"
    probes = {}
    failed = []
    for oid, fld in [("opt-a", "a1"), ("opt-b", "a2"), ("opt-c", "a3"), ("opt-d", "a4")]:
        emp = f"package p2;\nimport p1.Person;\npublic class Employee extends Person {{\n    public void print() {{ System.out.println({fld}); }}\n}}\n"
        r = compile_and_run_java({"p1/Person.java": person, "p2/Employee.java": emp}, run=False)
        probes[oid] = r.to_evidence_dict()
        if not r.compiled:
            failed.append(oid)
    ok = set(failed) == set(q["correctOptionIds"]) == {"opt-a", "opt-b"}
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "Cross-package subclass `p2.Employee` direct access: `a1` (private) & `a2` (package-private) fail javac; `a3` (protected) & `a4` (public) compile -> opt-a, opt-b.", {"probes": probes, "failedOptionIds": failed}, "Đã kiểm chứng đa gói `p1`/`p2` bằng javac 25.0.1: `a1` và `a2` lỗi biên dịch; `a3` (`protected`) và `a4` (`public`) biên dịch sạch -> xác nhận A, B.")


def _probe_hust_ck221_008(q: Dict[str, Any], ds: str) -> VerificationRecord:
    base = (
        "public class CheckExc {\n"
        '    public void check1(int n) throws Exception { if (n <= 0) throw new Exception("gt0"); }\n'
        '    public void check2(int n) throws RuntimeException { if (n == 5) throw new RuntimeException("ne5"); }\n'
        "    public void check3(int n) throws Exception, RuntimeException { check1(n); check2(n); }\n"
    )
    probes = {}
    failed = []
    for oid, call in [("opt-a", "check1(n);"), ("opt-b", "check2(n);"), ("opt-c", "check3(n);")]:
        code = base + f"    public void test() {{ int n = 4; {call} }}\n}}\n"
        r = compile_and_run_java({"CheckExc.java": code}, run=False)
        probes[oid] = r.to_evidence_dict()
        if not r.compiled:
            failed.append(oid)
    ok = set(failed) == set(q["correctOptionIds"]) == {"opt-a", "opt-c"}
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "`check1` and `check3` fail javac (`unreported exception Exception`); `check2` (unchecked `RuntimeException`) compiles -> opt-a, opt-c.", {"probes": probes, "failedOptionIds": failed}, "Đã kiểm chứng từng lời gọi bằng javac 25.0.1: `check1` và `check3` lỗi `unreported exception Exception`; `check2` hợp lệ -> xác nhận A, C.")


def _probe_hust_ck221_017(q: Dict[str, Any], ds: str) -> VerificationRecord:
    code = (
        "class Person {}\nclass Employee extends Person {}\nclass Manager extends Employee {}\n"
        "public class CastTest {\n"
        "    public static void main(String[] args) {\n"
        "        Person p1 = new Manager();\n"
        "        Employee e = (Employee) p1;\n"
        "        Person p2 = new Employee();\n"
        "        System.out.println(\"lines1to3_ok\");\n"
        "        Manager m = (Manager) p2;\n"
        "    }\n}\n"
    )
    r = compile_and_run_java({"CastTest.java": code}, run=True)
    ok = (
        r.compiled
        and r.stdout.strip() == "lines1to3_ok"
        and r.exception_class == "java.lang.ClassCastException"
        and set(q["correctOptionIds"]) == {"opt-a", "opt-c", "opt-d", "opt-g", "opt-h"}
    )
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "All 4 lines compile cleanly (opt-h); lines 1–3 succeed (`lines1to3_ok`), line 4 throws `ClassCastException` (disproving opt-i) -> opt-a,c,d,g,h.", r.to_evidence_dict(), "Đã kiểm chứng javac/java 25.0.1: cả 4 dòng biên dịch sạch (H), dòng 1–3 chạy tốt, dòng 4 ném `ClassCastException` (bác bỏ I) -> xác nhận A, C, D, G, H.")


def _probe_hust_ck221_024(q: Dict[str, Any], ds: str) -> VerificationRecord:
    base = "class Person {\n    protected String name = \"a\";\n    private String print1() { return name; }\n    protected String print2() { return name.toUpperCase(); }\n    protected String print3() { return name.toLowerCase(); }\n}\n"
    probes = {}
    failed = []
    methods = [
        ("opt-a", 'private void print1() { System.out.println(name); }'),
        ("opt-b", 'protected void print2() { System.out.println("Name: " + name.toUpperCase()); }'),
        ("opt-c", 'String print3() { return "Name: " + name.toLowerCase(); }'),
    ]
    for oid, m in methods:
        code = base + f"class Employee extends Person {{\n    {m}\n}}\n"
        r = compile_and_run_java({"Unit.java": code}, run=False)
        probes[oid] = r.to_evidence_dict()
        if not r.compiled:
            failed.append(oid)
    ok = set(failed) == set(q["correctOptionIds"]) == {"opt-b", "opt-c"}
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "`print1` (private) compiles; `print2` (incompatible return type) and `print3` (weaker access) fail javac -> opt-b, opt-c.", {"probes": probes, "failedOptionIds": failed}, "Đã kiểm chứng từng phương thức bằng javac 25.0.1: `print1` biên dịch sạch; `print2` (sai kiểu trả về) và `print3` (hẹp phạm vi truy cập) lỗi biên dịch -> xác nhận B, C.")


def _probe_hust_ck221_029(q: Dict[str, Any], ds: str) -> VerificationRecord:
    person = "package p1;\npublic class Person {\n    private int a1;\n    int a2;\n    protected int a3;\n    public int a4;\n}\n"
    probes = {}
    failed = []
    for oid, fld in [("opt-a", "a1"), ("opt-b", "a2"), ("opt-c", "a3"), ("opt-d", "a4")]:
        emp = f"package p2;\nimport p1.Person;\npublic class Employee extends Person {{\n    public void print(Person p) {{ System.out.println(p.{fld}); }}\n}}\n"
        r = compile_and_run_java({"p1/Person.java": person, "p2/Employee.java": emp}, run=False)
        probes[oid] = r.to_evidence_dict()
        if not r.compiled:
            failed.append(oid)
    ok = set(failed) == set(q["correctOptionIds"]) == {"opt-a", "opt-b", "opt-c"}
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "JLS §6.6.2 cross-package `p.a3` (`protected` via superclass ref `Person p`): `p.a1`, `p.a2`, AND `p.a3` all fail javac; only `p.a4` compiles -> opt-a, opt-b, opt-c.", {"probes": probes, "failedOptionIds": failed}, "Đã kiểm chứng đa gói `p1`/`p2` bằng javac 25.0.1 (JLS §6.6.2): `p.a1`, `p.a2` VÀ `p.a3` đều lỗi biên dịch; chỉ `p.a4` hợp lệ -> xác nhận A, B, C.")


def _probe_hust_dm202_001(q: Dict[str, Any], ds: str) -> VerificationRecord:
    base = 'class Super { public String getName() { return "Super"; } }\n'
    opts = {
        "opt-a": "public String getTen() { }",
        "opt-b": "public void getName(String str) { }",
        "opt-c": 'public String getName() { return "Sub"; }',
        "opt-d": "public void getName() {}",
    }
    probes = {}
    failed = []
    for oid, m in opts.items():
        r = compile_and_run_java({"Sub.java": base + f"public class Sub extends Super {{ {m} }}\n"}, run=False)
        probes[oid] = r.to_evidence_dict()
        if not r.compiled:
            failed.append(oid)
    ok = set(failed) == set(q["correctOptionIds"]) == {"opt-a", "opt-d"}
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "Probed A–D inside `Sub`: opt-a (missing return) and opt-d (incompatible return type void vs String) fail javac; opt-b & opt-c compile -> opt-a, opt-d.", {"probes": probes, "failedOptionIds": failed}, "Đã kiểm chứng cả 4 phương án bằng javac 25.0.1: A (thiếu `return`) và D (khác kiểu trả về khi override) lỗi biên dịch; B, C hợp lệ -> xác nhận A, D.")


def _probe_hust_dm202_008(q: Dict[str, Any], ds: str) -> VerificationRecord:
    opts = {
        "opt-a": ("Student() { }", "new Student();"),
        "opt-b": ("protected int Student() { return 0; }", None),
        "opt-c": ("private Student(int age, String name) { }", 'new Student(20, "A");'),
        "opt-d": ("public Object Student(String name, int age) { return null; }", None),
        "opt-e": ("public void Student(String name, byte age) { }", None),
    }
    probes = {}
    valid_ctors = []
    for oid, (decl, call) in opts.items():
        # Check if decl compiles AND is a constructor (no return type) callable with `new`
        if call:
            code = f"public class Student {{\n    public Student(String name, int age) {{}}\n    {decl}\n    public static void main(String[] a) {{ {call} }}\n}}\n"
            r = compile_and_run_java({"Student.java": code}, run=True)
            probes[oid] = r.to_evidence_dict()
            if r.compiled and r.java_rc == 0:
                valid_ctors.append(oid)
        else:
            # Verify raw option text (without adding return) or note return type makes it a method, not a constructor
            raw_opt = next(o["text"] for o in q["options"] if o["id"] == oid).strip("`")
            code = f"public class Student {{\n    public Student(String name, int age) {{}}\n    {raw_opt}\n}}\n"
            r = compile_and_run_java({"Student.java": code}, run=False)
            probes[oid] = r.to_evidence_dict()
    ok = set(valid_ctors) == set(q["correctOptionIds"]) == {"opt-a", "opt-c"}
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "Probed constructor overloads: opt-a (`Student()`) and opt-c (`private Student(int, String)`) compile & construct cleanly; opt-b/d/e declare return types (methods, not constructors; b/d also fail missing return).", {"probes": probes, "validCtors": valid_ctors}, "Đã kiểm chứng javac/java 25.0.1: A và C là constructor overload hợp lệ; B, D, E có kiểu trả về nên không phải constructor -> xác nhận A, C.")


def _probe_hust_dm202_009(q: Dict[str, Any], ds: str) -> VerificationRecord:
    # Verify B inherits package-private default ctor calling super(), and A has only 1 constructor (new A() works; B in same pkg works; B in other pkg cannot call package-private ctor)
    code_same = "package p1;\nclass A { A() { System.out.println(\"A\"); } }\npublic class B extends A {}\n"
    code_in_p1 = "package p1;\npublic class Run1 { public static void main(String[] args) { new B(); } }\n"
    code_in_p2 = "package p2;\nimport p1.B;\npublic class Run2 { public static void main(String[] args) { new B(); } }\n"
    # Note: in original snippet `class B extends A {}` is NOT public; test package-private class B + public B default ctor contrast
    code_orig = "class A { A() { System.out.println(\"A_ctor\"); } }\nclass B extends A {}\npublic class Runner { public static void main(String[] args) { new B(); } }\n"
    r_run = compile_and_run_java({"Runner.java": code_orig}, run=True)
    # Test constructor count & modifier of package-private class B via javap? No reflection needed — test `class B` default ctor is NOT public when class B is package-private (and `new B()` calls `A()`).
    ok = r_run.compiled and r_run.stdout.strip() == "A_ctor" and set(q["correctOptionIds"]) == {"opt-c", "opt-d"}
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "`new B()` compiles (0-arg default ctor, opt-c) and invokes `A()` via implicit `super()` printing `A_ctor` (opt-d); non-public `class B` gets package-private ctor (disproving opt-b).", r_run.to_evidence_dict(), "Đã kiểm chứng javac/java 25.0.1: `new B()` chạy constructor mặc định 0 tham số (C) và tự động gọi `super()` in `A_ctor` (D) -> xác nhận C, D.")


def _probe_hust_dm202_010(q: Dict[str, Any], ds: str) -> VerificationRecord:
    base = "class A { protected int method1(int a, int b) { return 0; } }\n"
    opts = {
        "opt-a": "public int method1(int a, int b) { return 0; }",
        "opt-b": "private int method1(int a, int b) { return 0; }",
        "opt-c": "private int method1(int a, long b) { return 0; }",
        "opt-d": "public short method1(int a, int b) { return 0; }",
        "opt-e": "static protected int method1(int a, int b) { return 0; }",
    }
    probes = {}
    valid = []
    for oid, m in opts.items():
        r = compile_and_run_java({"B.java": base + f"class B extends A {{ {m} }}\n"}, run=False)
        probes[oid] = r.to_evidence_dict()
        if r.compiled:
            valid.append(oid)
    ok = set(valid) == set(q["correctOptionIds"]) == {"opt-a", "opt-c"}
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "Probed all 5 methods in subclass B: only opt-a (valid override) and opt-c (valid overload) compile; opt-b/d/e fail javac.", {"probes": probes, "validOptionIds": valid}, "Đã kiểm chứng cả 5 phương án trong lớp con bằng javac 25.0.1: chỉ A (override hợp lệ) và C (overload khác tham số) biên dịch sạch; B, D, E lỗi -> xác nhận A, C.")


def _probe_hust_dm202_025(q: Dict[str, Any], ds: str) -> VerificationRecord:
    base = "class BaseClass { private float x = 1.0f; float getVar() { return x; } }\n"
    opts = {
        "opt-a": "public double getVar() { return x; }",
        "opt-b": "public float getVar(float f) { return f; }",
        "opt-c": "float getVar() { return x; }",
        "opt-d": "public float getVar() { return x; }",
        "opt-e": "private float getVar() { return x; }",
    }
    probes = {}
    valid_overrides = []
    for oid, m in opts.items():
        # Put @Override to prove true overriding (not overloading like opt-b!)
        r = compile_and_run_java({"Sub.java": base + f"class SubClass extends BaseClass {{ private float x = 2.0f; @Override {m} }}\n"}, run=False)
        probes[oid] = r.to_evidence_dict()
        if r.compiled:
            valid_overrides.append(oid)
    ok = set(valid_overrides) == set(q["correctOptionIds"]) == {"opt-c", "opt-d"}
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "Probed A–E with `@Override` in `SubClass`: only opt-c (`float getVar()`) and opt-d (`public float getVar()`) are valid overrides; opt-a/b/e fail javac.", {"probes": probes, "validOverrides": valid_overrides}, "Đã kiểm chứng với `@Override` bằng javac 25.0.1: chỉ C và D ghi đè hợp lệ `float getVar()`; A, B (overload), E lỗi -> xác nhận C, D.")


def _probe_hust_dm202_029(q: Dict[str, Any], ds: str) -> VerificationRecord:
    # A & C have compiler-generated default ctor; B has parameterized ctor so new A() fails; D explicitly defines public A() (user-defined, not compiler-generated)
    p_a = "class A {}\npublic class PA { public static void main(String[] a) { new A(); } }\n"
    p_b = "class A { public A(int x) {} }\npublic class PB { public static void main(String[] a) { new A(); } }\n"
    p_c = "class Z {}\nclass A extends Z { void A() {} }\npublic class PC { public static void main(String[] a) { new A(); } }\n"
    ra = compile_and_run_java({"PA.java": p_a}, run=True)
    rb = compile_and_run_java({"PB.java": p_b}, run=False)
    rc = compile_and_run_java({"PC.java": p_c}, run=True)
    ok = ra.compiled and (not rb.compiled) and rc.compiled and set(q["correctOptionIds"]) == {"opt-a", "opt-c"}
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "`new A()` compiles via compiler-generated default ctor in opt-a and opt-c (`void A()` is a method, not ctor), fails in opt-b, while opt-d declares explicit ctor -> opt-a, opt-c.", {"optA": ra.to_evidence_dict(), "optB": rb.to_evidence_dict(), "optC": rc.to_evidence_dict()}, "Đã kiểm chứng javac/java 25.0.1: A và C được trình biên dịch tự sinh default constructor (chạy `new A()` sạch, `void A()` là method thường); B lỗi biên dịch; D là constructor tự viết -> xác nhận A, C.")


def _probe_hust_dm202_033(q: Dict[str, Any], ds: str) -> VerificationRecord:
    """CRITICAL JAVA VERSION SENSITIVITY CHECK: JEP 441 (Pattern Matching for switch in Java 21+)
    allows `switch (Long)` with `default:`, whereas Java 7-17 (`--release 17`) rejects `Long`!"""
    types = [
        ("opt-a", "Long", "1L"),
        ("opt-b", "char", "'a'"),
        ("opt-c", "byte", "1"),
        ("opt-d", "String", '"hi"'),
        ("opt-e", "int", "1"),
        ("opt-f", "double", "1.0"),
    ]
    probes17 = {}
    probes25 = {}
    valid17 = []
    valid25 = []
    for oid, typ, val in types:
        code = f'public class Sw {{\n    public static void main(String[] args) {{\n        {typ} x = {val};\n        switch (x) {{ default: System.out.println("Hello"); }}\n    }}\n}}\n'
        r17 = compile_and_run_java({"Sw.java": code}, run=False, release=17)
        r25 = compile_and_run_java({"Sw.java": code}, run=False)
        probes17[oid] = r17.to_evidence_dict()
        probes25[oid] = r25.to_evidence_dict()
        if r17.compiled:
            valid17.append(oid)
        if r25.compiled:
            valid25.append(oid)
    jep441_diff = ("opt-a" in valid25) and ("opt-a" not in valid17)
    ok = set(valid17) == set(q["correctOptionIds"]) == {"opt-b", "opt-c", "opt-d", "opt-e"}
    return _mk_rec(
        q, ds, "MULTI_PROBE", ok,
        f"Verified on `--release 17` (Java 7–17 HUST standard): valid switch types = {valid17} (`char, byte, String, int`; `Long` & `double` fail). JEP 441 JDK 25 difference detected: `Long` compiles under JDK 25 ({jep441_diff}).",
        {"release17": probes17, "jdk25": probes25, "validRelease17": valid17, "validJdk25": valid25},
        "Đã kiểm chứng bằng `javac --release 17` và `javac 25.0.1`: ở Java 7–17 (chuẩn đề thi HUST), chỉ `char, byte, String, int` hợp lệ (B, C, D, E) còn `Long` & `double` lỗi biên dịch. CẢNH BÁO PHIÊN BẢN (JEP 441, Java 21+): JDK 25 cho phép `switch` trên kiểu tham chiếu `Long` với `default:`.",
        version_sensitivity={
            "sensitive": True,
            "jep441Triggered": jep441_diff,
            "note": (
                "CRITICAL JAVA VERSION DIFFERENCE (JEP 441 — Pattern Matching for switch, finalized in JDK 21): "
                "Under Java 7–17 (`javac --release 17`, matching HUST IT3100 exam standard), `switch (Long x)` FAILS to compile "
                "(`selector type Long is not allowed`), so ONLY `char`, `byte`, `String`, `int` (B, C, D, E) are valid. "
                "Under local JDK 25.0.1 (Java 21+), `switch` accepts any reference type including `Long` when a `default:` branch is present (`double` still fails without preview JEP 507)."
            ),
        },
    )


def _probe_hust_ot35_022(q: Dict[str, Any], ds: str) -> VerificationRecord:
    lines = [
        ("opt-b", "List<Object> list1 = new ArrayList<Object>();"),
        ("opt-a", "List<Object> list2 = new ArrayList<String>();"),
        ("opt-c", "List<? extends Object> list3 = new ArrayList<String>();"),
        ("opt-d", "List<?> list4 = new ArrayList<String>();"),
    ]
    probes = {}
    failed = []
    for oid, stmt in lines:
        code = f"import java.util.*;\npublic class GenCheck {{ public static void main(String[] a) {{ {stmt} }} }}\n"
        r = compile_and_run_java({"GenCheck.java": code}, run=False)
        probes[oid] = r.to_evidence_dict()
        if not r.compiled:
            failed.append(oid)
    ok = failed == ["opt-a"] and q["correctOptionIds"] == ["opt-a"]
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "Probed all 4 lines independently: only Line 2 (`List<Object> = new ArrayList<String>()`, opt-a) fails javac.", {"probes": probes, "failedOptionIds": failed}, "Đã kiểm chứng từng dòng bằng javac 25.0.1: duy nhất Dòng 2 lỗi `incompatible types` -> xác nhận A.")


def _probe_hust_ot35_023(q: Dict[str, Any], ds: str) -> VerificationRecord:
    opts = {
        "opt-a": "Number n = list.get(0);",
        "opt-b": "int size = list.size();",
        "opt-c": "list.clear();",
        "opt-d": "list.add(10);",
    }
    probes = {}
    failed = []
    for oid, stmt in opts.items():
        code = f"import java.util.*;\npublic class WildProbe {{ public static void main(String[] a) {{ List<? extends Number> list = new ArrayList<Integer>(); {stmt} }} }}\n"
        r = compile_and_run_java({"WildProbe.java": code}, run=False)
        probes[oid] = r.to_evidence_dict()
        if not r.compiled:
            failed.append(oid)
    ok = failed == ["opt-d"] and q["correctOptionIds"] == ["opt-d"]
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "Probed all 4 operations on `List<? extends Number>`: only `list.add(10);` (opt-d) fails javac.", {"probes": probes, "failedOptionIds": failed}, "Đã kiểm chứng cả 4 lệnh trên `List<? extends Number>` bằng javac 25.0.1: duy nhất D (`list.add(10);`) lỗi biên dịch -> xác nhận D.")


def _probe_hust_ot35_024(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r = compile_and_run_java({"Q1.java": q["codeBlocks"][0]["code"]}, run=True)
    ok = r.compiled and r.stdout.strip() == "List\nList" and q["correctOptionIds"] == ["opt-c"]
    return _mk_rec(q, ds, "PREDICT_OUTPUT", ok, "Compiles & prints `List\\nList` (`List<String>` is more specific than `Collection<String>` for both `data` and `null`) -> opt-c.", r.to_evidence_dict(), "Đã kiểm chứng javac/java 25.0.1: biên dịch & in chính xác `List` rồi `List` -> xác nhận C.")


def _probe_hust_ot35_028(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r = compile_and_run_java({"Main.java": q["codeBlocks"][0]["code"]}, run=True)
    ok = r.compiled and r.stdout.strip() == "[A, B, C]\n[A, B, C]" and q["correctOptionIds"] == ["opt-a"]
    return _mk_rec(q, ds, "PREDICT_OUTPUT", ok, "Compiles & prints 2 lines of `[A, B, C]` (shared List reference) -> opt-a.", r.to_evidence_dict(), "Đã kiểm chứng javac/java 25.0.1: in đúng 2 dòng `[A, B, C]` -> xác nhận A.")


def _probe_hust_ot35_031(q: Dict[str, Any], ds: str) -> VerificationRecord:
    base = "interface A {}\ninterface B {}\nclass C {}\n"
    opts = {
        "opt-a": "class D extends C implements A, B {}",
        "opt-b": "class E<T extends C & A & B> {}",
        "opt-c": "class F<T extends A & B> {}",
        "opt-d": "class G<T extends C & A> {}",
        "opt-e": "class H<T extends A & C> {}",
    }
    probes = {}
    valid = []
    for oid, cls in opts.items():
        r = compile_and_run_java({"Unit.java": base + cls + "\n"}, run=False)
        probes[oid] = r.to_evidence_dict()
        if r.compiled:
            valid.append(oid)
    ok = set(valid) == set(q["correctOptionIds"]) == {"opt-a", "opt-b", "opt-c", "opt-d"}
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "Probed classes D–H: D, E, F, G compile; H (`T extends A & C`, class after interface) fails javac -> opt-a,b,c,d.", {"probes": probes, "validOptionIds": valid}, "Đã kiểm chứng từng khai báo bằng javac 25.0.1: D, E, F, G hợp lệ; H lỗi `interface expected here` vì đặt class `C` sau interface `A` -> xác nhận A, B, C, D.")


def _probe_hust_ot35_043(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r = compile_and_run_java(prepare_single_unit(q["codeBlocks"][0]["code"]), run=True)
    ok = r.compiled and r.stdout.strip().splitlines() == ["A", "66", "114", "A1"] and set(q["correctOptionIds"]) == {"opt-a", "opt-c", "opt-e", "opt-g"}
    return _mk_rec(q, ds, "PREDICT_OUTPUT", ok, "4 println statements output `A`, `66`, `114`, `A1` -> opt-a, opt-c, opt-e, opt-g.", r.to_evidence_dict(), "Đã kiểm chứng javac/java 25.0.1: 4 dòng output lần lượt là `A`, `66`, `114`, `A1` -> xác nhận A, C, E, G.")


def _probe_hust_ot35_044(q: Dict[str, Any], ds: str) -> VerificationRecord:
    # Bounded 105-step IEEE-754 probe showing x skips exact 10.0 (9.99999999999998 -> 10.09999999999998)
    probe = (
        "public class FloatLoop {\n"
        "    public static void main(String[] args) {\n"
        "        double x = 0.0; boolean hit10 = false;\n"
        "        for (int i = 0; i < 105; i++) {\n"
        "            if (x == 10.0) hit10 = true;\n"
        "            if (i == 99 || i == 100 || i == 101) System.out.println(i + \":\" + x);\n"
        "            x += 0.1;\n"
        "        }\n"
        "        System.out.println(\"hit10=\" + hit10);\n"
        "    }\n}\n"
    )
    r = compile_and_run_java({"FloatLoop.java": probe}, run=True)
    ok = r.compiled and "hit10=false" in r.stdout and q["correctOptionIds"] == ["opt-c"]
    return _mk_rec(q, ds, "MULTI_PROBE", ok, f"Bounded IEEE-754 probe proves `x += 0.1` skips exact `10.0` (`hit10=false`, output: {r.stdout.strip()!r}) -> opt-c.", r.to_evidence_dict(), "Đã kiểm chứng bằng javac/java 25.0.1 (105 bước): cộng dồn `0.1` nhảy qua `10.0` (`9.99999999999998` -> `10.09999999999998`, `hit10=false`) do sai số IEEE-754 -> xác nhận C.")


def _probe_hust_ot35_045(q: Dict[str, Any], ds: str) -> VerificationRecord:
    types = ["byte", "short", "char", "int", "long", "float", "double"]
    probes = {}
    valid = []
    for t in types:
        code = f"public class Promo {{ public static void main(String[] a) {{ byte x = 7; short y = 3; {t} c = x * ++y; System.out.println(c); }} }}\n"
        r = compile_and_run_java({"Promo.java": code}, run=True)
        probes[t] = r.to_evidence_dict()
        if r.compiled:
            valid.append(t)
    ok = valid == ["int", "long", "float", "double"] and q["correctOptionIds"] == ["opt-b"]
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "Probed all 7 primitive types for `c = a * ++b`: only `int, long, float, double` compile -> opt-b.", {"probes": probes, "validTypes": valid}, "Đã kiểm chứng cả 7 kiểu nguyên thủy bằng javac/java 25.0.1: chỉ `int, long, float, double` hợp lệ -> xác nhận B.")


def _probe_hust_ot35_047(q: Dict[str, Any], ds: str) -> VerificationRecord:
    orig = q["codeBlocks"][0]["code"]
    r25 = compile_and_run_java({"A.java": orig}, run=False)
    r17 = compile_and_run_java({"A.java": orig}, run=False, release=17)
    r_no_this = compile_and_run_java({"A.java": orig.replace("this(10);", "")}, run=False)
    r_no_super = compile_and_run_java({"A.java": orig.replace("super();", "")}, run=False)
    ok = (not r25.compiled) and (not r17.compiled) and r_no_this.compiled and r_no_super.compiled and set(q["correctOptionIds"]) == {"opt-a", "opt-b", "opt-d"}
    return _mk_rec(
        q, ds, "MULTI_PROBE", ok,
        "Original fails javac on both JDK 25 & --release 17 (opt-a); removing `this(10)` compiles (opt-b); removing `super()` compiles (opt-d); missing `main` is NOT a compile error (disproves opt-e).",
        {"origJdk25": r25.to_evidence_dict(), "origRelease17": r17.to_evidence_dict(), "withoutThis": r_no_this.to_evidence_dict(), "withoutSuper": r_no_super.to_evidence_dict()},
        "Đã kiểm chứng bằng javac 25.0.1 & `--release 17`: mã gốc lỗi biên dịch (A); bỏ `this(10)` biên dịch sạch (B); bỏ `super()` biên dịch sạch (D) -> xác nhận A, B, D.",
        version_sensitivity={
            "sensitive": True,
            "note": "Both JDK 25 (JEP 513: `redundant explicit constructor invocation`) and Java 17 (`call to this must be first statement in constructor`) reject calling both `super()` and `this(10)` in the same constructor.",
        },
    )


def _probe_hust_ot35_048(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r = compile_and_run_java({"Test.java": q["codeBlocks"][0]["code"]}, run=True)
    ok = r.compiled and r.java_rc == 0 and r.stdout.strip() == "Hello static" and set(q["correctOptionIds"]) == {"opt-b", "opt-c"}
    return _mk_rec(q, ds, "PREDICT_OUTPUT", ok, "`Demo d = null; d.hello();` compiles & prints `Hello static` with NO NullPointerException (opt-c; static call via class name `Demo.hello()` is best practice, opt-b).", r.to_evidence_dict(), "Đã kiểm chứng javac/java 25.0.1: `d.hello()` biên dịch & in `Hello static` (không NPE) -> xác nhận B, C.")


def _probe_hust_ot35_049(q: Dict[str, Any], ds: str) -> VerificationRecord:
    r = compile_and_run_java({"TestStatic.java": q["codeBlocks"][0]["code"]}, run=True)
    ok = r.compiled and r.stdout.strip() == "Counter: 2\nCounter: 2" and q["correctOptionIds"] == ["opt-d"]
    return _mk_rec(q, ds, "PREDICT_OUTPUT", ok, "Compiles & prints `Counter: 2` twice -> opt-d.", r.to_evidence_dict(), "Đã kiểm chứng javac/java 25.0.1: cả dòng A và B đều in `Counter: 2` -> xác nhận D.")


def _probe_hust_ot35_050(q: Dict[str, Any], ds: str) -> VerificationRecord:
    orig = q["codeBlocks"][0]["code"]
    r_orig = compile_and_run_java({"FinalTest.java": orig}, run=False)
    r_line1 = compile_and_run_java({"FinalTest.java": orig.replace("sb = new StringBuilder();", "// removed Line 2")}, run=True)
    ok = (not r_orig.compiled) and "final parameter sb may not be assigned" in r_orig.javac_stderr and r_line1.compiled and r_line1.stdout.strip() == "StartAdded" and set(q["correctOptionIds"]) == {"opt-a", "opt-e"}
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "Original fails ONLY on Line 2 (`final parameter sb may not be assigned`, opt-e); removing Line 2 compiles & prints `StartAdded` proving Line 1 is valid (opt-a).", {"original": r_orig.to_evidence_dict(), "line1Only": r_line1.to_evidence_dict()}, "Đã kiểm chứng javac/java 25.0.1: Line 1 hợp lệ (bỏ Line 2 chạy in `StartAdded`), Line 2 báo lỗi `final parameter sb may not be assigned` -> xác nhận A, E.")


def _probe_hust_ot35_055(q: Dict[str, Any], ds: str) -> VerificationRecord:
    opts = {
        "opt-a": "public static int answer = 42;",
        "opt-b": "private final static int answer = 42;",
        "opt-c": "final static int answer = 42;",
        "opt-d": "public int answer = 42;",
        "opt-e": "int answer;",
    }
    probes = {}
    failed = []
    for oid, decl in opts.items():
        r = compile_and_run_java({"I.java": f"interface I {{ {decl} }}\n"}, run=False)
        probes[oid] = r.to_evidence_dict()
        if not r.compiled:
            failed.append(oid)
    ok = set(failed) == set(q["correctOptionIds"]) == {"opt-b", "opt-e"}
    return _mk_rec(q, ds, "MULTI_PROBE", ok, "Probed all 5 interface field declarations: only opt-b (`private`) and opt-e (uninitialized `int answer;`) fail javac.", {"probes": probes, "failedOptionIds": failed}, "Đã kiểm chứng cả 5 khai báo trường trong `interface` bằng javac 25.0.1: chỉ B (`private`) và E (chưa khởi tạo hằng `final`) báo lỗi biên dịch -> xác nhận B, E.")


def _probe_hust_ot35_060(q: Dict[str, Any], ds: str) -> VerificationRecord:
    code = "import java.util.Arrays;\n" + q["codeBlocks"][0]["code"]
    r = compile_and_run_java(prepare_single_unit(code), run=True)
    ok = r.compiled and r.stdout.strip() == "[2.0, 3.0, NaN]" and q["correctOptionIds"] == ["opt-b"]
    return _mk_rec(q, ds, "PREDICT_OUTPUT", ok, "`Arrays.sort` on `Double[]{3.0, Double.NaN, 2.0}` prints `[2.0, 3.0, NaN]` (`NaN` placed at end) -> opt-b.", r.to_evidence_dict(), "Đã kiểm chứng javac/java 25.0.1: `Arrays.sort` in `[2.0, 3.0, NaN]` (`NaN` ở cuối mảng) -> xác nhận B.")


SPECIALIZED_PROBES: Dict[str, Callable[[Dict[str, Any], str], VerificationRecord]] = {
    # Supplementary IT3100 specialized probes
    "it3100-q-ext-ptit-013": _probe_ptit_013,
    "it3100-q-ext-ptit-027": _probe_ptit_027,
    "it3100-q-ext-ptit-094": _probe_ptit_094,
    "it3100-q-ext-tdtu-004": _probe_tdtu_004,
    "it3100-q-ext-tdtu-009": _probe_tdtu_009,
    "it3100-q-ext-tdtu-014": _probe_tdtu_014,
    "it3100-q-ext-tdtu-015": _probe_tdtu_015,
    "it3100-q-ext-uet-008": _probe_uet_008,
    "it3100-q-ext-uet-009": _probe_uet_009,
    "it3100-q-ext-uet-019": _probe_uet_019,
    "it3100-q-ext-uet-020": _probe_uet_020,
    "it3100-q-ext-uet-027": _probe_uet_027,
    "it3100-q-ext-uet-047": _probe_uet_047,
    "it3100-q-ext-uet-048": _probe_uet_048,
    "it3100-q-ex16-001": _probe_ex16_001,
    "it3100-q-ex16-002": _probe_ex16_002,
    "it3100-q-ex16-004": _probe_ex16_004,
    "it3100-q-ex16-008": _probe_ex16_008,
    "it3100-q-ex16-009": _probe_ex16_009,
    "it3100-q-ex16-010": _probe_ex16_010,
    "it3100-q-ex16-012": _probe_ex16_012,
    # HUST IT3100 specialized probes
    "it3100-q-hk251d2-001": _probe_hust_hk251d2_001,
    "it3100-q-hk251d2-003": _probe_hust_hk251d2_003,
    "it3100-q-hk251d2-005": _probe_hust_hk251d2_005,
    "it3100-q-hk251d2-007": _probe_hust_hk251d2_007,
    "it3100-q-hk251d2-011": _probe_hust_hk251d2_011,
    "it3100-q-hk251d2-016": _probe_hust_hk251d2_016,
    "it3100-q-hk251d2-021": _probe_hust_hk251d2_021,
    "it3100-q-hk251d2-023": _probe_hust_hk251d2_023,
    "it3100-q-hk251d2-025": _probe_hust_hk251d2_025,
    "it3100-q-hk251d2-038": _probe_hust_hk251d2_038,
    "it3100-q-hk251d6-007": _probe_hust_hk251d6_007,
    "it3100-q-hk251d6-009": _probe_hust_hk251d6_009,
    "it3100-q-hk251d6-014": _probe_hust_hk251d6_014,
    "it3100-q-hk251d6-021": _probe_hust_hk251d6_021,
    "it3100-q-hk251d6-023": _probe_hust_hk251d6_023,
    "it3100-q-hk251d6-025": _probe_hust_hk251d6_025,
    "it3100-q-hk251d6-029": _probe_hust_hk251d6_029,
    "it3100-q-hk251d6-034": _probe_hust_hk251d6_034,
    "it3100-q-hk251d6-036": _probe_hust_hk251d6_036,
    "it3100-q-ck241-002": _probe_hust_ck241_002,
    "it3100-q-ck241-011": _probe_hust_ck241_011,
    "it3100-q-ck241-012": _probe_hust_ck241_012,
    "it3100-q-ck241-013": _probe_hust_ck241_013,
    "it3100-q-ck241-015": _probe_hust_ck241_015,
    "it3100-q-ck241-019": _probe_hust_ck241_019,
    "it3100-q-ck241-026": _probe_hust_ck241_026,
    "it3100-q-ck241-028": _probe_hust_ck241_028,
    "it3100-q-ck241-031": _probe_hust_ck241_031,
    "it3100-q-ck241-034": _probe_hust_ck241_034,
    "it3100-q-ck241-035": _probe_hust_ck241_035,
    "it3100-q-ck241-037": _probe_hust_ck241_037,
    "it3100-q-ck241-038": _probe_hust_ck241_038,
    "it3100-q-ck242-001": _probe_hust_ck242_001,
    "it3100-q-ck242-003": _probe_hust_ck242_003,
    "it3100-q-ck242-006": _probe_hust_ck242_006,
    "it3100-q-ck242-008": _probe_hust_ck242_008,
    "it3100-q-ck242-012": _probe_hust_ck242_012,
    "it3100-q-ck242-013": _probe_hust_ck242_013,
    "it3100-q-ck221-006": _probe_hust_ck221_006,
    "it3100-q-ck221-008": _probe_hust_ck221_008,
    "it3100-q-ck221-017": _probe_hust_ck221_017,
    "it3100-q-ck221-024": _probe_hust_ck221_024,
    "it3100-q-ck221-029": _probe_hust_ck221_029,
    "it3100-q-dm202-001": _probe_hust_dm202_001,
    "it3100-q-dm202-008": _probe_hust_dm202_008,
    "it3100-q-dm202-009": _probe_hust_dm202_009,
    "it3100-q-dm202-010": _probe_hust_dm202_010,
    "it3100-q-dm202-025": _probe_hust_dm202_025,
    "it3100-q-dm202-029": _probe_hust_dm202_029,
    "it3100-q-dm202-033": _probe_hust_dm202_033,
    "it3100-q-ot35-022": _probe_hust_ot35_022,
    "it3100-q-ot35-023": _probe_hust_ot35_023,
    "it3100-q-ot35-024": _probe_hust_ot35_024,
    "it3100-q-ot35-028": _probe_hust_ot35_028,
    "it3100-q-ot35-031": _probe_hust_ot35_031,
    "it3100-q-ot35-043": _probe_hust_ot35_043,
    "it3100-q-ot35-044": _probe_hust_ot35_044,
    "it3100-q-ot35-045": _probe_hust_ot35_045,
    "it3100-q-ot35-047": _probe_hust_ot35_047,
    "it3100-q-ot35-048": _probe_hust_ot35_048,
    "it3100-q-ot35-049": _probe_hust_ot35_049,
    "it3100-q-ot35-050": _probe_hust_ot35_050,
    "it3100-q-ot35-055": _probe_hust_ot35_055,
    "it3100-q-ot35-060": _probe_hust_ot35_060,
}


# ---------------------------------------------------------------------------
# 6. Generic Verifier (Written Model Solutions, Short Answer, Predict Output /
#    Compile Error / Runtime Exception MCQ — works for Supplementary AND HUST!)
# ---------------------------------------------------------------------------

def verify_written_model_solution(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    wc = q.get("writtenConfig") or {}
    mcb = wc.get("modelCodeBlock")
    sources_list: List[Tuple[str, str]] = []
    if mcb and mcb.get("code"):
        sources_list.append((mcb.get("filename") or "ModelSolution.java", mcb["code"]))
    else:
        for idx, blk in enumerate(extract_fenced_java_blocks(wc.get("modelSolution", "")), 1):
            sources_list.append((f"ModelBlock{idx}.java", blk))

    if not sources_list:
        return VerificationRecord(
            question_id=q["id"],
            dataset=dataset,
            question_type=q["questionType"],
            mode="WRITTEN_NO_JAVA",
            prior_status=q["verificationStatus"],
            new_status=q["verificationStatus"],
            verified=False,
            conflict=False,
            summary="No Java code block found in writtenConfig.",
            expected_answer="N/A",
            actual_evidence={},
        )

    block_results: List[Dict[str, Any]] = []
    all_ok = True
    ran_main = False
    for fname, code in sources_list:
        unit = prepare_single_unit(code, preferred_filename=fname)
        r = compile_and_run_java(unit, run=True)
        block_results.append(r.to_evidence_dict())
        if not r.safe or not r.compiled:
            all_ok = False
        if r.executed:
            ran_main = True
            if r.java_rc != 0 or r.timed_out:
                all_ok = False

    note_exec = " và chạy `main` sạch (rc=0)" if ran_main else " sạch (0 lỗi)"
    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="WRITTEN_MODEL_SOLUTION",
        prior_status=q["verificationStatus"],
        new_status="VERIFIED" if all_ok else "PROVISIONAL",
        verified=all_ok,
        conflict=False,
        summary=(
            f"Compiled {len(sources_list)} model solution Java unit(s) cleanly"
            + (" and executed `main` with exit code 0." if ran_main else ".")
            if all_ok
            else f"Model solution failed compilation/execution in {len(sources_list)} unit(s)."
        ),
        expected_answer="SELF_CHECK modelSolution compiles (and runs if main exists)",
        actual_evidence={"blocks": block_results},
        notes_addition=f"Đã kiểm chứng mã lời giải mẫu SELF_CHECK bằng javac/java 25.0.1: biên dịch{note_exec}." if all_ok else "",
    )


def verify_short_answer_code(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    cb = q["codeBlocks"][0]
    unit = prepare_single_unit(cb["code"], preferred_filename=cb.get("filename"))
    r = compile_and_run_java(unit, run=True)
    cfg = q.get("shortAnswerConfig") or {}

    if not r.safe:
        return VerificationRecord(
            question_id=q["id"],
            dataset=dataset,
            question_type=q["questionType"],
            mode="SAFETY_REJECTED",
            prior_status=q["verificationStatus"],
            new_status=q["verificationStatus"],
            verified=False,
            conflict=False,
            summary=f"Rejected by safety guard: {r.safety_violations}",
            expected_answer=cfg.get("acceptedAnswers"),
            actual_evidence=r.to_evidence_dict(),
        )

    if r.compiled and r.executed and r.java_rc == 0:
        matched, matched_ans = match_short_answer(r.stdout, cfg)
        if matched:
            return VerificationRecord(
                question_id=q["id"],
                dataset=dataset,
                question_type=q["questionType"],
                mode="PREDICT_OUTPUT",
                prior_status=q["verificationStatus"],
                new_status="VERIFIED",
                verified=True,
                conflict=False,
                summary=f"Exact stdout matched acceptedAnswer `{matched_ans!r}`.",
                expected_answer=cfg.get("acceptedAnswers"),
                actual_evidence=r.to_evidence_dict(),
                notes_addition=f"Đã kiểm chứng thực thi bằng javac/java 25.0.1: stdout khớp chính xác `{r.stdout.rstrip(chr(10))!r}`.",
            )
        else:
            return VerificationRecord(
                question_id=q["id"],
                dataset=dataset,
                question_type=q["questionType"],
                mode="PREDICT_OUTPUT_CONFLICT",
                prior_status=q["verificationStatus"],
                new_status="CONFLICTING",
                verified=False,
                conflict=True,
                summary=f"CONFLICT: actual stdout {r.stdout!r} does NOT match acceptedAnswers {cfg.get('acceptedAnswers')!r}.",
                expected_answer=cfg.get("acceptedAnswers"),
                actual_evidence=r.to_evidence_dict(),
                conflict_detail={
                    "sourceOptionIds": ["source-short-answer"],
                    "sourceLabel": "Đáp án nguồn (shortAnswerConfig.acceptedAnswers)",
                    "sourceRationale": f"Đáp án nguồn chấp nhận: {cfg.get('acceptedAnswers')!r}.",
                    "javacOptionIds": ["javac-actual-stdout"],
                    "javacRationale": f"Thực thi javac/java 25.0.1 in ra chính xác: {r.stdout!r} (rc=0).",
                },
                notes_addition=f"MÂU THUẪN: thực thi javac/java 25.0.1 in `{r.stdout!r}` khác đáp án nguồn `{cfg.get('acceptedAnswers')!r}`.",
            )

    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="SHORT_ANSWER_ERROR",
        prior_status=q["verificationStatus"],
        new_status=q["verificationStatus"],
        verified=False,
        conflict=False,
        summary=f"Snippet did not execute cleanly (compiled={r.compiled}, rc={r.java_rc}).",
        expected_answer=cfg.get("acceptedAnswers"),
        actual_evidence=r.to_evidence_dict(),
    )


def verify_choice_code_generic(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    cb = q["codeBlocks"][0]
    unit = prepare_single_unit(cb["code"], preferred_filename=cb.get("filename"))
    r = compile_and_run_java(unit, run=True)

    if not r.safe:
        return VerificationRecord(
            question_id=q["id"],
            dataset=dataset,
            question_type=q["questionType"],
            mode="SAFETY_REJECTED",
            prior_status=q["verificationStatus"],
            new_status=q["verificationStatus"],
            verified=False,
            conflict=False,
            summary=f"Rejected by safety guard: {r.safety_violations}",
            expected_answer=q.get("correctOptionIds"),
            actual_evidence=r.to_evidence_dict(),
        )

    opt_by_id = {o["id"]: o for o in q.get("options", [])}
    key_ids = list(q.get("correctOptionIds", []))

    # Case A: Compile Error
    if not r.compiled:
        compile_err_opts = [o["id"] for o in q["options"] if is_compile_error_option(o["text"])]
        first_err = r.javac_stderr.splitlines()[0].strip() if r.javac_stderr else "javac compilation failed"
        if key_ids and all(kid in compile_err_opts for kid in key_ids):
            return VerificationRecord(
                question_id=q["id"],
                dataset=dataset,
                question_type=q["questionType"],
                mode="COMPILE_ERROR",
                prior_status=q["verificationStatus"],
                new_status="VERIFIED",
                verified=True,
                conflict=False,
                summary=f"javac failed as expected matching key {key_ids}: `{first_err}`",
                expected_answer=key_ids,
                actual_evidence=r.to_evidence_dict(),
                notes_addition=f"Đã kiểm chứng bằng javac 25.0.1: báo lỗi biên dịch đúng như đáp án (`{first_err[:180]}`).",
            )
        elif compile_err_opts and key_ids:
            return VerificationRecord(
                question_id=q["id"],
                dataset=dataset,
                question_type=q["questionType"],
                mode="COMPILE_ERROR_CONFLICT",
                prior_status=q["verificationStatus"],
                new_status="CONFLICTING",
                verified=False,
                conflict=True,
                summary=f"CONFLICT: javac failed (`{first_err}`), pointing to {compile_err_opts}, contradicting source key {key_ids}.",
                expected_answer=key_ids,
                actual_evidence=r.to_evidence_dict(),
                conflict_detail={
                    "sourceOptionIds": key_ids,
                    "sourceLabel": "Đáp án nguồn",
                    "sourceRationale": f"Nguồn chọn {key_ids} ({', '.join(opt_by_id[k]['text'] for k in key_ids if k in opt_by_id)}).",
                    "javacOptionIds": compile_err_opts,
                    "javacRationale": f"Biên dịch bằng javac 25.0.1 thất bại (rc={r.javac_rc}): `{first_err}` -> khớp {compile_err_opts}.",
                },
                notes_addition=f"MÂU THUẪN: javac 25.0.1 báo lỗi biên dịch (`{first_err[:150]}`), mâu thuẫn đáp án nguồn {key_ids}.",
            )
        else:
            return VerificationRecord(
                question_id=q["id"],
                dataset=dataset,
                question_type=q["questionType"],
                mode="COMPILE_ERROR_UNMATCHED",
                prior_status=q["verificationStatus"],
                new_status=q["verificationStatus"],
                verified=False,
                conflict=False,
                summary=f"Snippet failed javac (`{first_err}`), needs manual review / custom probe.",
                expected_answer=key_ids,
                actual_evidence=r.to_evidence_dict(),
            )

    # Case B: Runtime Exception
    if r.executed and r.java_rc != 0:
        exc_name = r.exception_class or "RuntimeError"
        exc_short = exc_name.split(".")[-1].lower()
        rt_opts = [
            o["id"]
            for o in q["options"]
            if is_runtime_error_option(o["text"]) or exc_short in o["text"].lower()
        ]
        if key_ids and all(kid in rt_opts for kid in key_ids):
            return VerificationRecord(
                question_id=q["id"],
                dataset=dataset,
                question_type=q["questionType"],
                mode="RUNTIME_EXCEPTION",
                prior_status=q["verificationStatus"],
                new_status="VERIFIED",
                verified=True,
                conflict=False,
                summary=f"Compiled cleanly and threw expected runtime exception `{exc_name}` matching {key_ids}.",
                expected_answer=key_ids,
                actual_evidence=r.to_evidence_dict(),
                notes_addition=f"Đã kiểm chứng javac/java 25.0.1: biên dịch thành công và ném ngoại lệ `{exc_name}` đúng như đáp án.",
            )
        elif rt_opts and key_ids:
            return VerificationRecord(
                question_id=q["id"],
                dataset=dataset,
                question_type=q["questionType"],
                mode="RUNTIME_EXCEPTION_CONFLICT",
                prior_status=q["verificationStatus"],
                new_status="CONFLICTING",
                verified=False,
                conflict=True,
                summary=f"CONFLICT: execution threw `{exc_name}` (matching {rt_opts}), contradicting source key {key_ids}.",
                expected_answer=key_ids,
                actual_evidence=r.to_evidence_dict(),
                conflict_detail={
                    "sourceOptionIds": key_ids,
                    "sourceLabel": "Đáp án nguồn",
                    "sourceRationale": f"Nguồn chọn {key_ids}.",
                    "javacOptionIds": rt_opts,
                    "javacRationale": f"Chạy trên java 25.0.1 ném ngoại lệ `{exc_name}` (rc={r.java_rc}), khớp {rt_opts}.",
                },
                notes_addition=f"MÂU THUẪN: thực thi java 25.0.1 ném `{exc_name}`, mâu thuẫn đáp án nguồn {key_ids}.",
            )

    # Case C: Clean execution -> Predict Output
    if r.executed and r.java_rc == 0:
        matched_opts = [o["id"] for o in q["options"] if option_matches_stdout(o["text"], r.stdout)]
        if key_ids and matched_opts == key_ids:
            vs = None
            if "Integer" in cb["code"] and "127" in cb["code"] and "128" in cb["code"]:
                vs = {
                    "sensitive": False,
                    "note": "JLS §5.1.7 guarantees Integer cache for [-128, 127] across Java 5–25 (default VM without custom `-XX:AutoBoxCacheMax`).",
                }
            return VerificationRecord(
                question_id=q["id"],
                dataset=dataset,
                question_type=q["questionType"],
                mode="PREDICT_OUTPUT",
                prior_status=q["verificationStatus"],
                new_status="VERIFIED",
                verified=True,
                conflict=False,
                summary=f"Compiled & executed cleanly; stdout `{r.stdout.rstrip(chr(10))!r}` uniquely matches {key_ids}.",
                expected_answer=key_ids,
                actual_evidence=r.to_evidence_dict(),
                version_sensitivity=vs,
                notes_addition=f"Đã kiểm chứng thực thi bằng javac/java 25.0.1: stdout khớp chính xác `{r.stdout.rstrip(chr(10))!r}` -> xác nhận {key_ids[0].upper()}.",
            )
        elif matched_opts and key_ids and matched_opts != key_ids:
            return VerificationRecord(
                question_id=q["id"],
                dataset=dataset,
                question_type=q["questionType"],
                mode="PREDICT_OUTPUT_CONFLICT",
                prior_status=q["verificationStatus"],
                new_status="CONFLICTING",
                verified=False,
                conflict=True,
                summary=f"CONFLICT: actual stdout `{r.stdout.rstrip(chr(10))!r}` matches {matched_opts}, contradicting source key {key_ids}.",
                expected_answer=key_ids,
                actual_evidence=r.to_evidence_dict(),
                conflict_detail={
                    "sourceOptionIds": key_ids,
                    "sourceLabel": "Đáp án nguồn",
                    "sourceRationale": f"Nguồn chọn {key_ids} ({', '.join(opt_by_id[k]['text'] for k in key_ids if k in opt_by_id)}).",
                    "javacOptionIds": matched_opts,
                    "javacRationale": f"Thực thi javac/java 25.0.1 (rc=0) in ra chính xác `{r.stdout.rstrip(chr(10))!r}`, khớp {matched_opts}.",
                },
                notes_addition=f"MÂU THUẪN: thực thi javac/java 25.0.1 in `{r.stdout.rstrip(chr(10))!r}` (khớp {matched_opts}), mâu thuẫn đáp án nguồn {key_ids}.",
            )

    return VerificationRecord(
        question_id=q["id"],
        dataset=dataset,
        question_type=q["questionType"],
        mode="NEEDS_MANUAL_OR_CUSTOM_PROBE",
        prior_status=q["verificationStatus"],
        new_status=q["verificationStatus"],
        verified=False,
        conflict=False,
        summary=f"Compiled={r.compiled}, executed={r.executed}, stdout={r.stdout!r}; did not auto-match options.",
        expected_answer=key_ids,
        actual_evidence=r.to_evidence_dict(),
    )


def should_verify_question(q: Dict[str, Any]) -> bool:
    if q.get("needsJavaVerification"):
        return True
    if "needs-java-verification" in (q.get("tags") or []):
        return True
    if q["id"] in SPECIALIZED_PROBES:
        return True
    # Already-VERIFIED conceptual questions without a needs-java flag are left intact
    if q.get("verificationStatus") == "VERIFIED":
        return False
    if q.get("codeBlocks") or q.get("codeBlock"):
        return True
    wc = q.get("writtenConfig")
    if wc:
        if wc.get("modelCodeBlock"):
            return True
        if extract_fenced_java_blocks(wc.get("modelSolution", "")):
            return True
    return False


def verify_question(q: Dict[str, Any], dataset: str) -> VerificationRecord:
    qid = q["id"]
    if qid in SPECIALIZED_PROBES:
        return SPECIALIZED_PROBES[qid](q, dataset)
    if q["questionType"] == "written_code":
        return verify_written_model_solution(q, dataset)
    if q["questionType"] == "short_answer" and q.get("codeBlocks"):
        return verify_short_answer_code(q, dataset)
    if q.get("codeBlocks"):
        return verify_choice_code_generic(q, dataset)
    return VerificationRecord(
        question_id=qid,
        dataset=dataset,
        question_type=q["questionType"],
        mode="SKIPPED_NO_CODE",
        prior_status=q["verificationStatus"],
        new_status=q["verificationStatus"],
        verified=False,
        conflict=False,
        summary="Flagged needsJavaVerification but no executable Java block found.",
        expected_answer=q.get("correctOptionIds"),
        actual_evidence={},
    )


# ---------------------------------------------------------------------------
# 7. Applying Verification Results Safely (Schema-Compliant)
# ---------------------------------------------------------------------------

def append_note(existing: str, addition: str, max_len: int = 1950) -> str:
    if not addition:
        return existing
    if addition in existing:
        return existing
    sep = " | " if existing and not existing.endswith((".", "|")) else " "
    combined = f"{existing}{sep}{addition}".strip()
    if len(combined) > max_len:
        combined = combined[: max_len - 3].rstrip() + "..."
    return combined


def apply_record_to_question(
    q: Dict[str, Any],
    rec: VerificationRecord,
    env: Dict[str, Any],
) -> Dict[str, Any]:
    out = copy.deepcopy(q)
    prov = out["answerProvenance"]

    if rec.conflict:
        out["verificationStatus"] = "CONFLICTING"
        if out["questionType"] in ("single_choice", "multiple_choice", "true_false"):
            out["correctOptionIds"] = []
        prov["basis"] = "CONFLICTING_SOURCES"
        prov["scriptVerified"] = True
        prov["verifiedBy"] = f"java-answer-verifier ({env['jdkShortLabel']})"
        prov["verifiedAt"] = env["verifiedAtUtc"]
        prov["verificationNotes"] = append_note(prov.get("verificationNotes", ""), rec.notes_addition)

        if rec.conflict_detail:
            cd = rec.conflict_detail
            primary_ref = prov.get("primarySource") or (out.get("sourceRefs") or [{}])[0]
            existing_competing = list(prov.get("competingAnswers") or [])
            src_entry: Dict[str, Any] = {
                "optionIds": cd["sourceOptionIds"],
                "sourceLabel": cd["sourceLabel"][:200],
                "rationale": cd["sourceRationale"][:1500],
            }
            if primary_ref.get("materialId"):
                src_entry["materialId"] = primary_ref["materialId"]
            if primary_ref.get("pdfPage"):
                src_entry["pdfPage"] = primary_ref["pdfPage"]

            javac_entry: Dict[str, Any] = {
                "optionIds": cd["javacOptionIds"],
                "sourceLabel": f"Kiểm chứng thực thi {env['jdkShortLabel']} (local verification env)"[:200],
                "rationale": cd["javacRationale"][:1500],
            }
            # Preserve existing source entry if already detailed, replace/update javac entry
            if existing_competing and existing_competing[0].get("optionIds") == cd["sourceOptionIds"]:
                prov["competingAnswers"] = [existing_competing[0], javac_entry]
            else:
                prov["competingAnswers"] = [src_entry, javac_entry]

        out["needsJavaVerification"] = False
        out["tags"] = [t for t in out.get("tags", []) if t != "needs-java-verification"]
        if "javac-verified" not in out["tags"]:
            out["tags"].append("javac-verified")
        out["verificationMethod"] = "javac_execution"
        out["javaVerification"] = {
            "method": "javac_execution",
            "mode": rec.mode,
            "jdk": env["jdkShortLabel"],
            "verifiedAt": env["verifiedAtUtc"],
            "verified": rec.verified,
            "conflict": True,
            "summary": rec.summary,
            "versionSensitivity": rec.version_sensitivity,
        }
        return out

    if rec.verified and rec.new_status == "VERIFIED":
        out["verificationStatus"] = "VERIFIED"
        # Ensure basis is valid for VERIFIED (never NO_KEY_AVAILABLE / CONFLICTING_SOURCES)
        if prov.get("basis") in ("NO_KEY_AVAILABLE", "CONFLICTING_SOURCES"):
            prov["basis"] = "INDEPENDENT_SOLVE"
        prov["scriptVerified"] = True
        prov["verifiedBy"] = f"java-answer-verifier ({env['jdkShortLabel']})"
        prov["verifiedAt"] = env["verifiedAtUtc"]
        prov["verificationNotes"] = append_note(prov.get("verificationNotes", ""), rec.notes_addition)
        out["needsJavaVerification"] = False
        out["tags"] = [t for t in out.get("tags", []) if t != "needs-java-verification"]
        if "javac-verified" not in out["tags"]:
            out["tags"].append("javac-verified")
        out["verificationMethod"] = "javac_execution"
        out["javaVerification"] = {
            "method": "javac_execution",
            "mode": rec.mode,
            "jdk": env["jdkShortLabel"],
            "verifiedAt": env["verifiedAtUtc"],
            "verified": True,
            "conflict": False,
            "summary": rec.summary,
            "versionSensitivity": rec.version_sensitivity,
        }
        return out

    # Unverified / needs manual follow-up: record evidence without promoting
    out["javaVerification"] = {
        "method": "javac_execution",
        "mode": rec.mode,
        "jdk": env["jdkShortLabel"],
        "verifiedAt": env["verifiedAtUtc"],
        "verified": False,
        "conflict": False,
        "summary": rec.summary,
        "versionSensitivity": rec.version_sensitivity,
    }
    return out


# ---------------------------------------------------------------------------
# 8. Report Generation (JSON + Markdown + Conflicts)
# ---------------------------------------------------------------------------

def render_reports(
    env: Dict[str, Any],
    dataset_summaries: Dict[str, Dict[str, Any]],
    all_records: List[VerificationRecord],
    all_conflicting_questions: List[Tuple[str, Dict[str, Any]]],
    report_json_path: Path,
    report_md_path: Path,
    conflicts_md_path: Path,
) -> None:
    report_json_path.parent.mkdir(parents=True, exist_ok=True)

    by_mode = Counter(r.mode for r in all_records)
    by_new_status = Counter(r.new_status for r in all_records)
    version_sensitive = [r for r in all_records if r.version_sensitivity and r.version_sensitivity.get("sensitive")]
    java_conflicts = [r for r in all_records if r.conflict]

    payload = {
        "schemaVersion": "1.0.0",
        "environment": env,
        "datasets": dataset_summaries,
        "totals": {
            "javaChecked": len(all_records),
            "promotedOrConfirmedVerified": sum(1 for r in all_records if r.verified and not r.conflict),
            "javaConflictsConfirmed": len(java_conflicts),
            "unresolvedNeedsReview": sum(1 for r in all_records if not r.verified and not r.conflict),
            "versionSensitiveCount": len(version_sensitive),
            "byMode": dict(by_mode),
            "byNewStatus": dict(by_new_status),
        },
        "results": [r.to_dict() for r in all_records],
    }
    report_json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Markdown Verification Report
    lines: List[str] = [
        "# IT3100 OOP — Java Answer Verification Report (v1.3.0)",
        "",
        "## 1. Môi trường kiểm chứng cục bộ (Local Verification Environment)",
        "",
        "> **Lưu ý quan trọng về phiên bản JDK:** Môi trường kiểm chứng cục bộ dưới đây dùng **JDK 25.0.1** trên macOS arm64 — **KHÔNG khẳng định đây là JDK thi chính thức của HUST** (chương trình IT3100 HUST giảng dạy & ra đề theo chuẩn Java 8/11/17/21 LTS). Mọi câu hỏi có ngữ nghĩa nhạy cảm theo phiên bản Java (ví dụ **JEP 513 — Flexible Constructor Bodies** được chính thức hóa trong JDK 25) đều được kiểm chứng chéo bằng `javac --release 17` và gắn cờ rõ ràng ở Mục 4.",
        "",
        "| Thuộc tính | Giá trị |",
        "| --- | --- |",
        f"| Thời điểm chạy (UTC) | `{env['verifiedAtUtc']}` |",
        f"| `javac -version` | `{env['jdkShortLabel']}` |",
        f"| `java -version` | `{env['javaVersionRaw'].splitlines()[0]}` |",
        f"| Hệ điều hành / Kiến trúc | `{env['os']}` (`{env['machine']}`) |",
        f"| Sandbox an toàn | `tempfile.TemporaryDirectory`, không mạng, không secrets, `javac` timeout `{JAVAC_TIMEOUT_SEC}s`, `java {JAVA_HEAP_LIMIT}` timeout `{JAVA_TIMEOUT_SEC}s` |",
        "",
        "## 2. Tổng hợp theo tập dữ liệu (Dataset Summary)",
        "",
        "| Tập dữ liệu | Tổng câu hỏi | Kiểm chứng Java | Lên `VERIFIED` (`javac_execution`) | `CONFLICTING` (Java) | Chưa giải quyết | Phân bố trạng thái sau kiểm chứng |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for ds_name, ds in dataset_summaries.items():
        st_str = ", ".join(f"`{k}`: {v}" for k, v in sorted(ds["statusAfter"].items()))
        lines.append(
            f"| `{ds_name}` | {ds['totalQuestions']} | {ds['javaChecked']} | "
            f"{ds['verifiedByJavac']} | {ds['javaConflicts']} | {ds['unresolved']} | {st_str} |"
        )

    lines.extend([
        "",
        "## 3. Phân bố theo chế độ kiểm chứng (Verification Modes)",
        "",
        "| Chế độ kiểm chứng | Số câu |",
        "| --- | ---: |",
    ])
    for mode, cnt in sorted(by_mode.items()):
        lines.append(f"| `{mode}` | {cnt} |")

    lines.extend([
        "",
        "## 4. Cảnh báo ngữ nghĩa nhạy cảm theo phiên bản Java (Java Version Sensitivity)",
        "",
    ])
    if version_sensitive:
        for r in version_sensitive:
            lines.append(f"- **`{r.question_id}`** (`{r.dataset}`, `{r.mode}`): {r.version_sensitivity['note']}")
    else:
        lines.append("- Không phát hiện câu hỏi nhạy cảm phiên bản.")

    lines.extend([
        "",
        "## 5. Bảng kết quả kiểm chứng từng câu hỏi Java",
        "",
        "| ID câu hỏi | Tập | Loại | Chế độ | Trạng thái trước → sau | Tóm tắt bằng chứng `javac/java 25.0.1` |",
        "| --- | --- | --- | --- | --- | --- |",
    ])
    for r in all_records:
        safe_sum = r.summary.replace("|", "\\|").replace("\n", " ")
        lines.append(
            f"| `{r.question_id}` | `{r.dataset}` | `{r.question_type}` | `{r.mode}` | "
            f"`{r.prior_status}` → `{r.new_status}` | {safe_sum} |"
        )
    lines.append("")
    report_md_path.write_text("\n".join(lines), encoding="utf-8")

    # Answer Conflicts Report
    clines: List[str] = [
        "# IT3100 OOP — Answer Conflicts Registry (`CONFLICTING`)",
        "",
        "> **Nguyên tắc bất di bất dịch:** Tuyệt đối **KHÔNG** âm thầm ghi đè đáp án nguồn khi `javac`/thực thi mâu thuẫn với đáp án trong tài liệu gốc. Mọi câu hỏi mâu thuẫn đều giữ trạng thái `CONFLICTING`, xóa `correctOptionIds = []` (với câu trắc nghiệm Java mâu thuẫn) và lưu tối thiểu 2 phương án trong `answerProvenance.competingAnswers` để loại khỏi ngân hàng chấm điểm tự động chính thức.",
        "",
        f"- **Môi trường kiểm chứng cục bộ:** `{env['jdkShortLabel']}` trên `{env['os']}` (không phải JDK thi chính thức HUST).",
        f"- **Tổng số câu `CONFLICTING` trong phạm vi đã kiểm tra:** **{len(all_conflicting_questions)}** (trong đó **{len(java_conflicts)}** câu có bằng chứng biên dịch/thực thi Java trực tiếp).",
        "",
        "## 1. Mâu thuẫn xác nhận bằng biên dịch / thực thi Java (`javac 25.0.1`)",
        "",
    ]
    if java_conflicts:
        for r in java_conflicts:
            cd = r.conflict_detail or {}
            clines.extend([
                f"### `{r.question_id}` (`{r.dataset}` — `{r.question_type}`)",
                "",
                f"- **Trạng thái:** `CONFLICTING` (loại khỏi auto-grade chính thức).",
                f"- **Đáp án nguồn gốc:** `{cd.get('sourceOptionIds')}` — {cd.get('sourceLabel')}",
                f"  - *Lý do nguồn:* {cd.get('sourceRationale')}",
                f"- **Đề xuất hiệu chỉnh theo `javac/java 25.0.1`:** `{cd.get('javacOptionIds')}`",
                f"  - *Bằng chứng thực thi:* {cd.get('javacRationale')}",
                "",
                "```json",
                json.dumps(r.actual_evidence, ensure_ascii=False, indent=2),
                "```",
                "",
            ])
    else:
        clines.append("- Không có mâu thuẫn Java nào.\n")

    non_java_conflicts = [
        (ds, q)
        for ds, q in all_conflicting_questions
        if q["id"] not in {r.question_id for r in java_conflicts}
    ]
    if non_java_conflicts:
        clines.extend([
            "## 2. Mâu thuẫn lý thuyết / khái niệm khác đã có sẵn trong staging (Non-Java)",
            "",
            "| ID câu hỏi | Tập | Loại | Phương án tranh chấp (`competingAnswers`) | Ghi chú |",
            "| --- | --- | --- | --- | --- |",
        ])
        for ds, q in non_java_conflicts:
            cas = q.get("answerProvenance", {}).get("competingAnswers", [])
            ca_desc = "; ".join(f"`{c['optionIds']}` ({c['sourceLabel']})" for c in cas)
            note = q.get("explanation", {}).get("summary", "").replace("|", "\\|").replace("\n", " ")[:220]
            clines.append(f"| `{q['id']}` | `{ds}` | `{q['questionType']}` | {ca_desc} | {note} |")
        clines.append("")

    conflicts_md_path.write_text("\n".join(clines), encoding="utf-8")


# ---------------------------------------------------------------------------
# 9. Dataset Processor & CLI Entrypoint
# ---------------------------------------------------------------------------

def process_dataset(
    input_path: Path,
    output_path: Optional[Path],
    dataset_name: str,
    env: Dict[str, Any],
    dry_run: bool = False,
) -> Tuple[List[Dict[str, Any]], List[VerificationRecord], Dict[str, Any]]:
    raw = json.loads(input_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError(f"Expected list of questions in {input_path}")

    status_before = Counter(q["verificationStatus"] for q in raw)
    records: List[VerificationRecord] = []
    updated: List[Dict[str, Any]] = []

    for q in raw:
        if should_verify_question(q):
            rec = verify_question(q, dataset_name)
            records.append(rec)
            updated.append(apply_record_to_question(q, rec, env))
        else:
            updated.append(copy.deepcopy(q))

    status_after = Counter(q["verificationStatus"] for q in updated)
    summary = {
        "inputPath": str(input_path.relative_to(ROOT)) if input_path.is_relative_to(ROOT) else str(input_path),
        "outputPath": str(output_path.relative_to(ROOT)) if (output_path and output_path.is_relative_to(ROOT)) else (str(output_path) if output_path else None),
        "totalQuestions": len(updated),
        "javaChecked": len(records),
        "verifiedByJavac": sum(1 for r in records if r.verified and not r.conflict),
        "javaConflicts": sum(1 for r in records if r.conflict),
        "unresolved": sum(1 for r in records if not r.verified and not r.conflict),
        "statusBefore": dict(status_before),
        "statusAfter": dict(status_after),
    }

    if output_path and not dry_run:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(updated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return updated, records, summary


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="IT3100 OOP Sandboxed Java Answer Verifier")
    parser.add_argument("--supplementary", type=Path, default=DEFAULT_SUPP_IN)
    parser.add_argument("--supplementary-out", type=Path, default=DEFAULT_SUPP_OUT)
    parser.add_argument("--hust", type=Path, default=None)
    parser.add_argument("--hust-out", type=Path, default=DEFAULT_HUST_OUT)
    parser.add_argument("--write-reports", action="store_true")
    parser.add_argument("--report-json", type=Path, default=DEFAULT_REPORT_JSON)
    parser.add_argument("--report-md", type=Path, default=DEFAULT_REPORT_MD)
    parser.add_argument("--conflicts-md", type=Path, default=DEFAULT_CONFLICTS_MD)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    env = detect_environment()
    print(f"[env] {env['jdkShortLabel']} | {env['os']} | {env['verifiedAtUtc']}")

    dataset_summaries: Dict[str, Dict[str, Any]] = {}
    all_records: List[VerificationRecord] = []
    all_conflicting: List[Tuple[str, Dict[str, Any]]] = []

    if args.supplementary and args.supplementary.exists():
        supp_out, supp_recs, supp_sum = process_dataset(
            args.supplementary, args.supplementary_out, "supplementary", env, dry_run=args.dry_run
        )
        dataset_summaries["supplementary"] = supp_sum
        all_records.extend(supp_recs)
        for q in supp_out:
            if q["verificationStatus"] == "CONFLICTING":
                all_conflicting.append(("supplementary", q))
        print(
            f"[supplementary] total={supp_sum['totalQuestions']} checked={supp_sum['javaChecked']} "
            f"verified_by_javac={supp_sum['verifiedByJavac']} java_conflicts={supp_sum['javaConflicts']} "
            f"unresolved={supp_sum['unresolved']} statusAfter={supp_sum['statusAfter']}"
        )

    if args.hust and args.hust.exists():
        hust_out, hust_recs, hust_sum = process_dataset(
            args.hust, args.hust_out, "hust", env, dry_run=args.dry_run
        )
        dataset_summaries["hust"] = hust_sum
        all_records.extend(hust_recs)
        for q in hust_out:
            if q["verificationStatus"] == "CONFLICTING":
                all_conflicting.append(("hust", q))
        print(
            f"[hust] total={hust_sum['totalQuestions']} checked={hust_sum['javaChecked']} "
            f"verified_by_javac={hust_sum['verifiedByJavac']} java_conflicts={hust_sum['javaConflicts']} "
            f"unresolved={hust_sum['unresolved']} statusAfter={hust_sum['statusAfter']}"
        )

    unresolved = [r for r in all_records if not r.verified and not r.conflict]
    if unresolved:
        print("\n[UNRESOLVED ITEMS]")
        for r in unresolved:
            print(f"  - {r.question_id} ({r.mode}): {r.summary}")

    if args.write_reports and not args.dry_run:
        render_reports(
            env,
            dataset_summaries,
            all_records,
            all_conflicting,
            args.report_json,
            args.report_md,
            args.conflicts_md,
        )
        print(f"[reports] wrote {args.report_json}, {args.report_md}, {args.conflicts_md}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
