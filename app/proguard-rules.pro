# 튤립키우기 WebView 래퍼 기본 규칙 (현재 minifyEnabled=false 라 실제로는 적용되지 않는다)
-keep class com.lumpsketch.tulipgrow.MainActivity { *; }
-keepclassmembers class * {
    @android.webkit.JavascriptInterface <methods>;
}
