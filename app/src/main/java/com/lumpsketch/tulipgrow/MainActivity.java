package com.lumpsketch.tulipgrow;

import android.annotation.SuppressLint;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.view.ViewGroup;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;

import androidx.activity.OnBackPressedCallback;
import androidx.appcompat.app.AlertDialog;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.content.ContextCompat;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.core.view.WindowInsetsControllerCompat;

/**
 * 《튤립키우기》 안드로이드 래퍼.
 *
 * <p>게임 본문은 {@code app/src/main/assets/index.html} 에 들어 있는 단일 HTML 파일이며
 * (원본: {@code tulip-grow-game/튤립키우기_프로토타입.html}), 전체 화면 WebView 에 띄운다.
 *
 * <ul>
 *   <li>localStorage 세이브 데이터를 위해 DOM storage 를 켠다.</li>
 *   <li>인스타그램(@lumpsketch) 같은 외부 http(s) 링크는 외부 브라우저로 넘긴다.</li>
 *   <li>뒤로가기: WebView 히스토리가 있으면 뒤로, 없으면 확인 후 종료.</li>
 *   <li>상태바·내비게이션바는 게임 톤(#F4EBDA)에 맞추고 어두운 아이콘을 쓴다.</li>
 * </ul>
 */
public class MainActivity extends AppCompatActivity {

    /** 게임 본문 (assets/index.html). */
    private static final String GAME_URL = "file:///android_asset/index.html";

    /**
     * target="_blank" 링크(window.open)도 shouldOverrideUrlLoading 으로 끌어오기 위한 안전장치.
     * http(s) 앵커 클릭을 가로채 현재 창에서 이동시키고, WebViewClient 가 외부 브라우저로 넘긴다.
     */
    private static final String EXTERNAL_LINK_JS =
            "(function(){"
                    + "if(window.__tulipExternalLinkHook)return;"
                    + "window.__tulipExternalLinkHook=true;"
                    + "document.addEventListener('click',function(e){"
                    + "var a=e.target&&e.target.closest?e.target.closest('a[href]'):null;"
                    + "if(!a)return;"
                    + "var h=a.getAttribute('href')||'';"
                    + "if(!/^https?:/i.test(h))return;"
                    + "e.preventDefault();"
                    + "window.location.href=a.href;"
                    + "},true);"
                    + "})();";

    private WebView webView;
    private boolean errorToastShown = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        // 시스템 바 뒤까지 그린 뒤 인셋만큼 여백을 직접 준다 (Android 15 edge-to-edge 대응).
        WindowCompat.setDecorFitsSystemWindows(getWindow(), false);

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(cream());

        webView = new WebView(this);
        webView.setBackgroundColor(cream());
        webView.setLayoutParams(new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        root.addView(webView);
        setContentView(root);

        ViewCompat.setOnApplyWindowInsetsListener(root, (view, insets) -> {
            Insets bars = insets.getInsets(WindowInsetsCompat.Type.systemBars()
                    | WindowInsetsCompat.Type.displayCutout());
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom);
            return insets;
        });

        applySystemBarStyle();
        configureWebView();
        webView.loadUrl(GAME_URL);
        registerBackHandler();
    }

    private int cream() {
        return ContextCompat.getColor(this, R.color.tulip_cream);
    }

    @SuppressWarnings("deprecation") // setStatusBarColor/setNavigationBarColor: API 35 에서는 창 배경색이 쓰인다.
    private void applySystemBarStyle() {
        int cream = cream();
        getWindow().setStatusBarColor(cream);
        getWindow().setNavigationBarColor(cream);

        WindowInsetsControllerCompat controller =
                WindowCompat.getInsetsController(getWindow(), getWindow().getDecorView());
        controller.setAppearanceLightStatusBars(true);      // 밝은 배경 → 어두운 아이콘
        controller.setAppearanceLightNavigationBars(true);
    }

    @SuppressLint("SetJavaScriptEnabled")   // 게임 본체가 JS 단일 페이지
    @SuppressWarnings("deprecation")          // setAllowFileAccessFromFileURLs: 자산 문서의 상대 경로 접근용
    private void configureWebView() {
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);          // 게임 로직 전체가 JS
        settings.setDomStorageEnabled(true);          // localStorage 세이브 데이터 유지 (필수)
        settings.setDatabaseEnabled(true);            // 구형 WebView 호환
        settings.setAllowFileAccess(true);            // assets/index.html 읽기
        settings.setAllowContentAccess(true);
        settings.setAllowFileAccessFromFileURLs(true);
        settings.setUseWideViewPort(true);            // <meta viewport> 존중
        settings.setLoadWithOverviewMode(true);
        settings.setSupportZoom(false);               // 게임 중 핀치 확대 방지
        settings.setBuiltInZoomControls(false);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setCacheMode(WebSettings.LOAD_DEFAULT);

        webView.setVerticalScrollBarEnabled(false);
        webView.setHorizontalScrollBarEnabled(false);
        webView.setOverScrollMode(WebView.OVER_SCROLL_NEVER);
        webView.setWebViewClient(new GameWebViewClient());
    }

    private class GameWebViewClient extends WebViewClient {

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            return openExternallyIfNeeded(request.getUrl());
        }

        @Override
        public void onPageFinished(WebView view, String url) {
            super.onPageFinished(view, url);
            view.evaluateJavascript(EXTERNAL_LINK_JS, null);
        }

        @Override
        public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
            super.onReceivedError(view, request, error);
            if (request.isForMainFrame() && !errorToastShown) {
                errorToastShown = true;
                Toast.makeText(MainActivity.this,
                        "게임 파일을 불러오지 못했습니다.", Toast.LENGTH_LONG).show();
            }
        }
    }

    /**
     * 앱 내부 문서(file:)는 WebView 에서 그대로 열고, 그 밖의 스킴은 외부 앱으로 넘긴다.
     *
     * @return true 면 WebView 가 이 URL 을 직접 열지 않는다.
     */
    private boolean openExternallyIfNeeded(Uri uri) {
        if (uri == null) {
            return false;
        }
        String scheme = uri.getScheme();
        if (scheme == null) {
            return false;
        }
        switch (scheme) {
            case "file":
            case "about":
            case "data":
            case "javascript":
                return false;                       // 앱 내부 문서
            case "http":
            case "https":
                openIntent(new Intent(Intent.ACTION_VIEW, uri));   // 외부 브라우저
                return true;
            default:
                openIntent(new Intent(Intent.ACTION_VIEW, uri));   // mailto:, tel:, intent: 등
                return true;
        }
    }

    private void openIntent(Intent intent) {
        try {
            startActivity(intent);
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "이 링크를 열 수 있는 앱이 없습니다.", Toast.LENGTH_SHORT).show();
        }
    }

    private void registerBackHandler() {
        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                if (webView != null && webView.canGoBack()) {
                    webView.goBack();
                    return;
                }
                showExitDialog();
            }
        });
    }

    private void showExitDialog() {
        new AlertDialog.Builder(this)
                .setTitle(R.string.app_name)
                .setMessage("게임을 종료할까요?\n진행 상황은 자동으로 저장됩니다.")
                .setNegativeButton("계속 하기", null)
                .setPositiveButton("종료", (dialog, which) -> finish())
                .show();
    }

    @Override
    protected void onPause() {
        super.onPause();
        if (webView != null) {
            webView.onPause();
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (webView != null) {
            webView.onResume();
        }
    }

    @Override
    protected void onDestroy() {
        if (webView != null) {
            webView.loadUrl("about:blank");   // WebView 누수 방지
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }
}
