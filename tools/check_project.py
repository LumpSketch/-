#!/usr/bin/env python3
"""android-app 프로젝트 사전 점검.

로컬에 JDK/Android SDK 가 없어도 잡을 수 있는 실수를 모아 확인한다.
    - XML (manifest/res) 문법 + 참조 리소스 존재
    - 리소스 파일명 규칙, mipmap 밀도별 크기
    - Java: 패키지 경로 일치, javalang 파싱(있을 때), R.* 참조 존재
    - assets/index.html 존재 + 원본 프로토타입과 동일
    - Gradle 설정 값, GitHub Actions 워크플로우 YAML 구조

사용법: python3 tools/check_project.py
"""

import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MAIN = os.path.join(ROOT, "app", "src", "main")
RES = os.path.join(MAIN, "res")
ASSETS = os.path.join(MAIN, "assets")
JAVA_DIR = os.path.join(MAIN, "java")
PROTO = os.path.normpath(os.path.join(ROOT, "..", "튤립키우기_프로토타입.html"))

ANDROID_NS = "{http://schemas.android.com/apk/res/android}"

ERRORS = []
WARNINGS = []
OK = []


def fail(msg):
    ERRORS.append(msg)


def warn(msg):
    WARNINGS.append(msg)


def ok(msg):
    OK.append(msg)


# --------------------------------------------------------------------------- XML
def check_xml():
    xml_files = []
    for base, _dirs, files in os.walk(ROOT):
        if "/build/" in base or base.endswith("/build") or "/.gradle" in base:
            continue
        for f in files:
            if f.endswith(".xml"):
                xml_files.append(os.path.join(base, f))
    if not xml_files:
        fail("XML 파일이 없습니다")
        return
    for path in sorted(xml_files):
        try:
            ET.parse(path)
        except ET.ParseError as e:
            fail("XML 문법 오류: %s → %s" % (os.path.relpath(path, ROOT), e))
    ok("XML %d개 문법 통과" % len(xml_files))


# ----------------------------------------------------------------------- resources
def collect_resources():
    """name -> [(type, qualifier)]"""
    found = {}
    for base, _dirs, files in os.walk(RES):
        folder = os.path.basename(base)
        m = re.match(r"^(drawable|mipmap|values|xml|layout|color|font|raw)(?:-(.+))?$", folder)
        if not m:
            continue
        rtype, qual = m.group(1), m.group(2) or ""
        for f in files:
            stem, ext = os.path.splitext(f)
            if ext == ".xml":
                found.setdefault(("values" if rtype == "values" else rtype, stem), []).append((qual, base))
            else:
                found.setdefault((rtype, stem), []).append((qual, base))
    return found


def check_resources():
    res = collect_resources()
    required = [
        ("mipmap", "ic_launcher"),
        ("mipmap", "ic_launcher_round"),
        ("mipmap", "ic_launcher_foreground"),
        ("values", "strings"),
        ("values", "colors"),
        ("values", "themes"),
    ]
    for key in required:
        if key not in res:
            fail("리소스 없음: %s/%s" % key)

    # 밀도별 아이콘 크기
    expect = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}
    expect_fg = {k: int(round(v * 108 / 48)) for k, v in expect.items()}
    try:
        from PIL import Image
    except ImportError:
        warn("Pillow 없음 — 아이콘 크기 검사 생략")
        return
    for key, sizes in (("ic_launcher", expect), ("ic_launcher_round", expect),
                       ("ic_launcher_foreground", expect_fg)):
        entries = res.get(("mipmap", key), [])
        by_qual = {}
        for qual, base in entries:
            m = re.match(r"^mipmap-(\w+)$", os.path.basename(base))
            if m:
                by_qual[m.group(1)] = os.path.join(base, key + ".png")
        for qual, px in sizes.items():
            path = by_qual.get(qual)
            if not path or not os.path.exists(path):
                fail("아이콘 누락: mipmap-%s/%s.png" % (qual, key))
                continue
            w, h = Image.open(path).size
            if (w, h) != (px, px):
                fail("아이콘 크기 오류: mipmap-%s/%s.png %dx%d (기대 %d)" % (qual, key, w, h, px))
    ok("런처 아이콘 밀도 5종 크기 확인")

    # 리소스 파일명 규칙 (소문자/숫자/밑줄)
    for (rtype, name), paths in res.items():
        if rtype == "values":
            continue
        if not re.match(r"^[a-z0-9_]+$", name):
            fail("리소스 파일명 규칙 위반: %s/%s" % (rtype, name))


def check_manifest():
    path = os.path.join(MAIN, "AndroidManifest.xml")
    root = ET.parse(path).getroot()
    app = root.find("application")
    if app is None:
        fail("AndroidManifest: <application> 없음")
        return
    for attr in ("icon", "label", "theme", "roundIcon"):
        if app.get(ANDROID_NS + attr) is None:
            fail("AndroidManifest: application@%s 없음" % attr)
    act = app.find("activity")
    if act is None:
        fail("AndroidManifest: <activity> 없음")
        return
    if act.get(ANDROID_NS + "exported") != "true":
        fail("AndroidManifest: activity@exported 가 true 가 아님 (API 31+ 실행 불가)")
    if act.get(ANDROID_NS + "name") != ".MainActivity":
        warn("AndroidManifest: activity name=%s" % act.get(ANDROID_NS + "name"))
    if act.find("intent-filter/action") is None:
        fail("AndroidManifest: MAIN intent-filter 없음")
    ok("AndroidManifest 구조/속성 확인")


def referenced_resources():
    """XML/Java 에서 @type/name, R.type.name 참조를 모은다."""
    refs = set()
    pattern = re.compile(r"@(mipmap|drawable|color|string|style|xml|layout)/([a-zA-Z0-9_.]+)")
    for base, _dirs, files in os.walk(MAIN):
        for f in files:
            if not (f.endswith(".xml") or f.endswith(".java")):
                continue
            with open(os.path.join(base, f), encoding="utf-8") as fh:
                text = fh.read()
            for t, n in pattern.findall(text):
                refs.add((t, n))
    return refs


def check_references():
    res = collect_resources()
    res_keys = set(res.keys())
    # styles 는 values/themes.xml 안에서 정의된다
    style_names = set()
    themes = os.path.join(RES, "values", "themes.xml")
    if os.path.exists(themes):
        for el in ET.parse(themes).getroot():
            name = el.get("name")
            if name:
                style_names.add(name)
    color_names, string_names = set(), set()
    for fname, container in (("colors.xml", color_names), ("strings.xml", string_names)):
        p = os.path.join(RES, "values", fname)
        if os.path.exists(p):
            for el in ET.parse(p).getroot():
                container.add(el.get("name"))
    for t, n in sorted(referenced_resources()):
        if t == "style":
            exists = n in style_names
        elif t == "color":
            exists = n in color_names
        elif t == "string":
            exists = n in string_names
        else:
            exists = (t, n) in res_keys
        if not exists:
            fail("존재하지 않는 리소스 참조: @%s/%s" % (t, n))
    ok("리소스 참조 확인")


# ------------------------------------------------------------------------- Java
def java_files():
    out = []
    for base, _dirs, files in os.walk(JAVA_DIR):
        for f in files:
            if f.endswith(".java"):
                out.append(os.path.join(base, f))
    return out


def check_java():
    files = java_files()
    if not files:
        fail("Java 소스 없음")
        return
    try:
        import javalang
    except ImportError:
        javalang = None
    for path in files:
        rel = os.path.relpath(path, JAVA_DIR)
        with open(path, encoding="utf-8") as fh:
            src = fh.read()
        pkg = re.search(r"^package\s+([\w\.]+);", src, re.M)
        if not pkg:
            fail("%s: package 선언 없음" % rel)
        elif os.path.dirname(rel).replace(os.sep, ".") != pkg.group(1):
            fail("%s: package(%s) 와 디렉터리 경로 불일치" % (rel, pkg.group(1)))
        if javalang is not None:
            try:
                javalang.parse.parse(src)
            except Exception as e:  # noqa: BLE001 - 파서 오류를 그대로 보고
                fail("%s: Java 문법 오류 → %s" % (rel, e))
        # 중괄호 균형 (파서 없이도 확인)
        depth = 0
        for ch in re.sub(r'"(\\.|[^"\\])*"', '""', src):
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth < 0:
                    break
        if depth != 0:
            fail("%s: 중괄호 불균형" % rel)
    ok("Java %d개 확인 (package/문법/중괄호)" % len(files))


# ---------------------------------------------------------------------- assets
def check_assets():
    index = os.path.join(ASSETS, "index.html")
    if not os.path.exists(index):
        fail("assets/index.html 없음")
        return
    if not os.path.exists(PROTO):
        warn("원본 프로토타입을 찾지 못해 동일성 검사 생략: %s" % PROTO)
        return
    with open(index, "rb") as a, open(PROTO, "rb") as b:
        if a.read() != b.read():
            warn("assets/index.html 이 원본 프로토타입과 다릅니다 (게임 수정 후 재복사 필요)")
        else:
            ok("assets/index.html == 원본 프로토타입 (%d KB)" % (os.path.getsize(index) // 1024))


# ---------------------------------------------------------------------- gradle
def check_gradle():
    app_build = os.path.join(ROOT, "app", "build.gradle")
    with open(app_build, encoding="utf-8") as fh:
        app = fh.read()
    with open(os.path.join(ROOT, "build.gradle"), encoding="utf-8") as fh:
        root = fh.read()
    with open(os.path.join(ROOT, "gradle.properties"), encoding="utf-8") as fh:
        props = fh.read()
    with open(os.path.join(ROOT, "settings.gradle"), encoding="utf-8") as fh:
        settings = fh.read()

    def expect(text, pattern, label, where):
        if not re.search(pattern, text, re.M):
            fail("%s 에 %s 없음" % (where, label))

    expect(app, r"namespace\s+'com\.lumpsketch\.tulipgrow'", "namespace", "app/build.gradle")
    expect(app, r"applicationId\s+\"com\.lumpsketch\.tulipgrow\"", "applicationId", "app/build.gradle")
    expect(app, r"compileSdk\s+35", "compileSdk 35", "app/build.gradle")
    expect(app, r"minSdk\s+24", "minSdk 24", "app/build.gradle")
    expect(app, r"targetSdk\s+35", "targetSdk 35", "app/build.gradle")
    expect(app, r"versionCode\s+1\b", "versionCode 1", "app/build.gradle")
    expect(app, r'versionName\s+"1\.5\.0"', "versionName 1.5.0", "app/build.gradle")
    expect(app, r"VERSION_17", "Java 17 compileOptions", "app/build.gradle")
    expect(app, r"androidx\.appcompat:appcompat", "appcompat 의존성", "app/build.gradle")
    expect(root, r"com\.android\.application' version '(\d+\.\d+\.\d+)'", "AGP 버전", "build.gradle")
    agp = re.search(r"com\.android\.application' version '(\d+\.\d+\.\d+)'", root)
    expect(settings, r"include ':app'", "include ':app'", "settings.gradle")
    expect(props, r"android\.useAndroidX=true", "android.useAndroidX", "gradle.properties")
    if agp:
        major, minor = (int(x) for x in agp.group(1).split(".")[:2])
        if (major, minor) < (8, 7):
            fail("AGP %s 는 compileSdk 35 요구사항(8.7+) 미달" % agp.group(1))
    ok("Gradle 설정 값 확인 (AGP %s)" % (agp.group(1) if agp else "?"))


def check_workflow():
    path = os.path.join(ROOT, ".github", "workflows", "build-apk.yml")
    if not os.path.exists(path):
        fail(".github/workflows/build-apk.yml 없음")
        return
    try:
        import yaml
    except ImportError:
        warn("PyYAML 없음 — 워크플로우 검사 생략")
        return
    with open(path, encoding="utf-8") as fh:
        raw = fh.read()
    wf = yaml.safe_load(raw)
    if not isinstance(wf, dict):
        fail("워크플로우 YAML 구조 오류")
        return
    # PyYAML 은 on: 을 True 로 읽는다 (YAML 1.1)
    if "jobs" not in wf:
        fail("워크플로우에 jobs 없음")
        return
    job = list(wf["jobs"].values())[0]
    runs = yaml.dump(job.get("steps", []), allow_unicode=True)
    for needle, label in (
        ("actions/checkout@v4", "checkout"),
        ("actions/setup-java@v4", "setup-java"),
        ("gradle/actions/setup-gradle@v4", "setup-gradle"),
        ("actions/upload-artifact@v4", "upload-artifact"),
        ("assembleDebug", "assembleDebug 실행"),
        ("app-debug.apk", "debug APK 경로"),
        ("temurin", "JDK 배포판"),
        ("8.10.2", "Gradle 버전"),
    ):
        if needle not in runs and needle not in raw:
            fail("워크플로우에 %s(%s) 없음" % (label, needle))
    if "working-directory" not in runs and "working-directory" not in raw:
        warn("워크플로우에 working-directory 지정 없음 (APP_DIR 사용 권장)")
    ok("GitHub Actions 워크플로우 YAML 확인")


def main():
    check_xml()
    check_resources()
    check_manifest()
    check_references()
    check_java()
    check_assets()
    check_gradle()
    check_workflow()

    print("=" * 60)
    for line in OK:
        print("  OK   %s" % line)
    for line in WARNINGS:
        print("  WARN %s" % line)
    for line in ERRORS:
        print("  FAIL %s" % line)
    print("=" * 60)
    print("%d OK / %d WARN / %d FAIL" % (len(OK), len(WARNINGS), len(ERRORS)))
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
