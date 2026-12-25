package ir.filmjadiid.hesabsms;
import android.app.Activity;
import android.os.*;
import android.view.*;
import android.widget.*;
import android.content.pm.PackageManager;
import org.json.JSONObject;
public class MainActivity extends Activity {
 LinearLayout box;TextView status;EditText token;
 int dp(int v){return (int)(v*getResources().getDisplayMetrics().density);}
 TextView line(String s,int size){
 TextView t=new TextView(this); t.setText(s);t.setTextSize(size); t.setTextColor(0xffe6f2ff);t.setPadding(0,dp(10),0,dp(10));box.addView(t);return t;}
 void button(String s,View.OnClickListener l){Button b=new Button(this);b.setText(s);b.setOnClickListener(l);box.addView(b);}
 public void onCreate(Bundle state){
 super.onCreate(state);
 getWindow().setFlags(8192,8192);
 ScrollView sv=new ScrollView(this);sv.setBackgroundColor(0xff121b2d);
 box=new LinearLayout(this);box.setOrientation(1);box.setLayoutDirection(1);box.setPadding(dp(22),dp(26),dp(22),dp(30));sv.addView(box);setContentView(sv);
 line("ترافیک مایا",26);
 line("ماندهٔ دیتاسنتر  •  فقط یک هشدار برای هر سرور زیر ۵۰ گیگ",15);
 status=line(Prefs.alertsEnabled(this)?"اعلان‌ها فعال‌اند":"اعلان‌ها خاموش‌اند",18);
 line("توکن درگاه حساب را فقط برای اتصال به "+Prefs.baseUrl(this)+" وارد کنید.",14);
 token=new EditText(this);token.setInputType(129);token.setSaveEnabled(false);token.setHint(Prefs.token(this).isEmpty()?"توکن درگاه":"توکن ذخیره شده");token.setTextColor(-1);token.setHintTextColor(0xffa4bccd);box.addView(token);
 button("ذخیره و بررسی مانده",v->check());
 button("فعال‌کردن هشدارها",v->{if(Prefs.token(this).length()<24){status.setText("اول توکن را ذخیره کنید");return;}
 if(Build.VERSION.SDK_INT>=33 && checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED)requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS},1);else enable();});
 button("اعلان آزمایشی",v->status.setText(MayaTrafficAlertJob.sendTestNotification(this)?"درخواست اعلان ارسال شد":"مجوز و فعال بودن اعلان را بررسی کنید"));
 button("خاموش‌کردن هشدارها",v->{Prefs.setAlertsEnabled(this,false);MayaTrafficAlertJob.cancel(this);status.setText("هشدارها خاموش شدند");});
 line("بررسی پس‌زمینه حدود هر ۱۵ دقیقه، با احتمال تأخیر اندروید. حداکثر ۶ هشدار روزانه.",13);
 if(!Prefs.token(this).isEmpty())check();
 }
 void enable(){Prefs.setAlertsEnabled(this,true);MayaTrafficAlertJob.schedule(this);status.setText("هشدارها فعال شدند");}
 public void onRequestPermissionsResult(int r,String[] p,int[] a){super.onRequestPermissionsResult(r,p,a);if(r==1&&a.length>0&&a[0]==0)enable();else status.setText("مجوز اعلان داده نشد");}
 void check(){
 String s=token.getText().toString().trim();
 if(!s.isEmpty()){if(s.length()<24){status.setText("توکن کوتاه است");return;}Prefs.setToken(this,s);token.setText("");token.setHint("توکن ذخیره شده");}
 status.setText("در حال دریافت…");
 new Thread(()->{try{
 JSONObject d=MayaTrafficAlertJob.readSnapshot(this);
 if(!"provider_v2".equals(d.optString("source")))throw new Exception();
 JSONObject rows=d.getJSONObject("servers");StringBuilder result=new StringBuilder();
 for(String id:new String[]{"maya1","maya-s3","maya4"}){JSONObject row=rows.getJSONObject(id);result.append(id).append("   ").append(row.isNull("remaining_gb")?"نامشخص":row.getString("remaining_gb")+" GB").append("\n");}
 runOnUiThread(()->status.setText(result.toString()));
 }catch(Exception e){runOnUiThread(()->status.setText("اتصال برقرار نشد. نصب درگاه و توکن را بررسی کنید."));}}).start();
 }
}
