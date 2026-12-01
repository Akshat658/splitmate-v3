package com.splitmate.privateapp;
import android.app.Activity;
import android.os.Bundle;
import android.content.Intent;
import android.net.Uri;
import android.webkit.*;
import android.widget.Toast;
import android.view.View;
import android.view.WindowInsets;

public class MainActivity extends Activity {
  private WebView web;
  private ValueCallback<Uri[]> fileCallback;
  private static final int CHOOSE = 41, SAVE = 42;
  private byte[] pendingExport;
  @Override public void onCreate(Bundle state) {
    super.onCreate(state);
    web = new WebView(this);
    setContentView(web);
    if(android.os.Build.VERSION.SDK_INT >= 35) web.setOnApplyWindowInsetsListener((v,insets)->{
      android.graphics.Insets bars=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.ime());
      v.setPadding(bars.left,bars.top,bars.right,bars.bottom); return insets;
    });
    web.getSettings().setJavaScriptEnabled(true);
    web.getSettings().setDomStorageEnabled(true);
    web.getSettings().setAllowFileAccess(false);
    web.getSettings().setAllowContentAccess(true);
    web.getSettings().setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
    CookieManager.getInstance().setAcceptThirdPartyCookies(web,false);
    web.setWebViewClient(new WebViewClient() {
      @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest req) {
        Uri u=req.getUrl(), base=Uri.parse(BuildConfig.APP_URL);
        if ("https".equals(u.getScheme()) && base.getHost().equalsIgnoreCase(u.getHost()) && u.getPort()==-1) return false;
        if("https".equals(u.getScheme()) && req.isForMainFrame()) {
          try { startActivity(new Intent(Intent.ACTION_VIEW,u)); } catch(Exception ignored) {}
        }
        return true;
      }
      @Override public void onReceivedError(WebView v, WebResourceRequest req, WebResourceError err) {
        if(req.isForMainFrame()) Toast.makeText(MainActivity.this,"Unable to connect. Check internet and reopen SplitMate.",Toast.LENGTH_LONG).show();
      }
    });
    web.addJavascriptInterface(new Object(){
      @JavascriptInterface public void exportText(String name,String mime,String text){
        if(text==null || text.length()>5000000 || !("text/csv".equals(mime)||"application/json".equals(mime))) return;
        runOnUiThread(()->{
          if(pendingExport!=null)return;
          pendingExport=text.getBytes(java.nio.charset.StandardCharsets.UTF_8);
          Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT);i.addCategory(Intent.CATEGORY_OPENABLE);i.setType(mime);
          i.putExtra(Intent.EXTRA_TITLE,"text/csv".equals(mime)?"splitmate-circle.csv":"splitmate-backup.json");
          try{startActivityForResult(i,SAVE);}catch(Exception e){pendingExport=null;}
        });
      }
    },"SplitMateAndroid");
    web.setWebChromeClient(new WebChromeClient(){
      @Override public boolean onShowFileChooser(WebView w, ValueCallback<Uri[]> cb, FileChooserParams params){
        if(fileCallback!=null) fileCallback.onReceiveValue(null);
        fileCallback=cb;
        Intent i=new Intent(Intent.ACTION_GET_CONTENT); i.setType("image/*"); i.addCategory(Intent.CATEGORY_OPENABLE);
        try{startActivityForResult(i,CHOOSE);return true;}catch(Exception e){fileCallback=null;cb.onReceiveValue(null);return false;}
      }
    });
    if(state==null || web.restoreState(state)==null) web.loadUrl(BuildConfig.APP_URL);
  }
  @Override protected void onActivityResult(int request,int result,Intent data){
    super.onActivityResult(request,result,data);
    if(request==SAVE && pendingExport!=null){
      try{if(result==RESULT_OK&&data!=null){try(java.io.OutputStream out=getContentResolver().openOutputStream(data.getData())){if(out!=null)out.write(pendingExport);}}}
      catch(Exception e){Toast.makeText(this,"Export failed",Toast.LENGTH_SHORT).show();}
      finally{pendingExport=null;}
    }
    if(request==CHOOSE && fileCallback!=null){fileCallback.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(result,data));fileCallback=null;}
  }
  @Override protected void onSaveInstanceState(Bundle out){web.saveState(out);super.onSaveInstanceState(out);}
  @Override public void onBackPressed(){if(web.canGoBack())web.goBack();else super.onBackPressed();}
}
