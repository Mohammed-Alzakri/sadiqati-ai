package com.alzakri.sadiqati;
import android.os.Bundle;
import com.getcapacitor.BridgeActivity;
public class MainActivity extends BridgeActivity {
 @Override public void onCreate(Bundle savedInstanceState) {
   registerPlugin(MeLovePlugin.class);
   super.onCreate(savedInstanceState);
 }
}
