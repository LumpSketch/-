# 튤립키우기 — 안드로이드 APK 프로젝트

《튤립키우기》 웹 프로토타입(`../튤립키우기_프로토타입.html`)을 **WebView 로 감싼 안드로이드 앱**입니다.
게임 본문은 `app/src/main/assets/index.html` 에 그대로 들어 있고, 앱은 그 파일을 전체 화면으로 띄웁니다.
APK 빌드는 GitHub Actions(`.github/workflows/build-apk.yml`)가 합니다.

> **현재 상태 (2026-12-04 · v1.6)**
> - 게임 본문(`assets/index.html`)을 v1.6 프로토타입으로 교체: 부적 보유 10개 상한 · 일일보상 오전 8시 리셋 · 상단 확률 네이비 강조 · 만든이 화면 튤립씨.
> - JDK 17 + Android SDK 35 + Gradle 8.10.2 환경에서 `assembleDebug` **실제 빌드 성공**. APK 7.4MB(7,777,817B), Android Debug 키로 서명(이전 1.5.0 과 동일 인증서 SHA-256 `163cb99f…93f5`)되어 폰에 덮어 설치 가능.
> - 빌드된 APK 사본: `tulip-grow-game/튤립키우기.apk`
> - 소스는 `https://github.com/LumpSketch/-` 의 `main` 브랜치에 올라가 있음.
> - `.github/workflows/build-apk.yml` 은 완성되어 있지만, Pickle GitHub App 에 `workflows` 권한이 없어 아직 저장소에 올리지 못했음(파일은 이 폴더에 그대로 있음). 권한(**Workflows: Read and write**)을 주거나 GitHub 웹에서 직접 파일을 추가하면, push 즉시 빌드가 돌아 artifact 로 APK 가 올라온다.

## 앱 정보

| 항목 | 값 |
| --- | --- |
| 앱 이름 | 튤립키우기 |
| 패키지명 | `com.lumpsketch.tulipgrow` |
| 버전 | versionCode `2` / versionName `1.6.0` |
| minSdk | 24 (Android 7.0) |
| targetSdk / compileSdk | 35 / 35 (Android 15) |
| AGP / Gradle / JDK | 8.7.3 / 8.10.2 / 17 |
| 아이콘 | `mipmap-*/ic_launcher(_round/_foreground).png` + `mipmap-anydpi-v26` 적응형 |
| 테마 톤 | 크림 `#F4EBDA` / 잉크 `#3A281E` |

## 폴더 구조

```
android-app/
├── settings.gradle / build.gradle / gradle.properties
├── app/
│   ├── build.gradle
│   ├── proguard-rules.pro
│   └── src/main/
│       ├── AndroidManifest.xml
│       ├── assets/index.html            ← 게임 본문 (프로토타입 복사본)
│       ├── java/com/lumpsketch/tulipgrow/MainActivity.java
│       └── res/
│           ├── mipmap-mdpi … xxxhdpi/   ← 48/72/96/144/192 아이콘 + 108dp 전경
│           ├── mipmap-anydpi-v26/       ← 적응형 아이콘 XML
│           └── values/                  ← strings·colors·themes
├── .github/workflows/build-apk.yml
└── tools/
    ├── make_icons.py                    ← 아이콘 생성기 (원본 app_icon_512.png)
    └── check_project.py                 ← 로컬 사전 점검
```

## WebView 동작 (MainActivity)

- JavaScript / DOM storage 활성화 → **`localStorage` 세이브 데이터 유지** (`tulipGrow.v1` 키)
- `file:///android_asset/index.html` 을 로드 (`allowFileAccess`, `allowContentAccess`)
- 인스타그램(@lumpsketch) 등 `http(s)` 링크 → `Intent.ACTION_VIEW` 로 **외부 브라우저**
- 뒤로가기: WebView 히스토리가 있으면 뒤로, 없으면 "게임을 종료할까요?" 확인 후 종료
- 상태바·내비게이션바 `#F4EBDA` + 어두운 아이콘, Android 15 edge-to-edge 대응(인셋 패딩)
- 화면 회전 시 Activity 재생성 없음(`configChanges`) → 게임이 리로드되지 않음
- 백그라운드 전환 시 `WebView.onPause()` (타이머/배터리 절약)

## 빌드 (GitHub Actions)

> 워크플로우 파일을 올릴 권한이 아직 없어(위 현재 상태 참고) CI 는 준비만 된 상태입니다. 권한이 열리면 아래 순서가 그대로 동작합니다.

1. 이 폴더를 저장소에 올린다. **저장소 루트가 `android-app` 인 구성**을 기준으로 워크플로우가 작성되어 있다.
   저장소 안 하위 폴더로 올릴 때는 `.github/workflows/build-apk.yml` 을 저장소 루트 `.github/` 로 옮기고 `APP_DIR` 값만 그 경로로 바꾼다.
2. `main`(또는 `master`) 브랜치에 push 하거나, Actions 탭에서 **Build APK → Run workflow** 수동 실행.
3. 끝나면 Actions 실행 화면 하단 **Artifacts → `tulipgrow-debug-apk`** 에서 zip 을 받는다. zip 안의 `app-debug.apk` 가 폰에 바로 설치되는 파일이다.

### 폰에 설치 (Galaxy S25)

Artifact zip 다운로드 → 압축 풀기 → `app-debug.apk` 실행 → "출처를 알 수 없는 앱 설치 허용" → 설치.

### 업데이트 설치

워크플로우가 `~/.android/debug.keystore` 를 Actions cache 에 보관합니다. 같은 키로 다시 서명되므로 새 APK 를 기존 앱 위에 덮어 설치할 수 있습니다.
캐시가 만료돼 서명이 달라지면 `INSTALL_FAILED_UPDATE_INCOMPATIBLE` 이 납니다. 이때는 기존 앱을 삭제하고 설치합니다(⚠️ 삭제하면 localStorage 세이브가 함께 사라집니다).

### 정식 배포용 서명 (나중에)

Play 스토어나 고정 서명이 필요해지면 release keystore 를 만들어 GitHub Secrets(`KEYSTORE_BASE64`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`, `KEY_PASSWORD`)에 넣고 `assembleRelease` 단계를 추가합니다. keystore 는 절대 저장소에 커밋하지 않습니다(`.gitignore` 에 포함).

## 게임을 고친 뒤

```bash
cp ../튤립키우기_프로토타입.html app/src/main/assets/index.html
python3 tools/check_project.py
```

버전을 올릴 때는 `app/build.gradle` 의 `versionCode`(+1)와 `versionName` 을 함께 수정합니다.

## 아이콘 다시 만들기

```bash
python3 tools/make_icons.py           # res/mipmap-* 아이콘 전체 재생성
python3 tools/make_icons.py --preview # 미리보기만 (build/icon_preview/preview.png)
```

원본은 `../app_icon_512.png`. 적응형 아이콘 전경은 108dp 캔버스의 72dp(마스크 지름)에 원본을 꽉 채워 넣어, 어떤 런처 모양으로 잘려도 테두리와 튤립이 유지됩니다.

## 로컬 사전 점검

```bash
python3 tools/check_project.py
```

XML 문법, 리소스 참조, 아이콘 밀도별 크기, Java 문법(javalang), assets 동일성, Gradle 값, 워크플로우 YAML 을 확인합니다.

## 알려진 한계 / 다음 할 일

- 실제 APK 빌드는 GitHub Actions 첫 실행에서 확인해야 한다 (로컬에 SDK 없음).
- Google Play 배포를 하려면 targetSdk 를 최신으로 올리고(Actions 안내에 따라), 릴리스 서명·스토어 등록 정보가 필요하다.
- 광고(하단 배너·보상형)를 붙이면 AdMob SDK 와 `INTERNET` 권한(이미 선언됨), 그리고 Play 데이터 보안 신고가 필요하다.
