// ส่งปฏิทินข่าวสหรัฐ (ผลกระทบสูง) จาก MT5 ให้บอทอ่าน
// ติดตั้ง: คัดลอกไปไว้ที่ MQL5\Experts กด Compile ใน MetaEditor แล้วลากไปวางบนกราฟไหนก็ได้
// ไฟล์ออกที่ Common\Files\gtqc_calendar.json (โฟลเดอร์กลางของทุก terminal)
#property copyright "Gold Secretary"
#property version   "1.00"

input int    InpRefreshSeconds = 60;
input int    InpDaysBack       = 7;
input int    InpDaysAhead      = 45;
input string InpFileName       = "gtqc_calendar.json";

int OnInit()
  {
   EventSetTimer(InpRefreshSeconds);
   Export();
   return(INIT_SUCCEEDED);
  }

void OnDeinit(const int reason)
  {
   EventKillTimer();
  }

void OnTimer()
  {
   Export();
  }

string JsonText(string s)
  {
   StringReplace(s, "\\", "\\\\");
   StringReplace(s, "\"", "\\\"");
   return("\"" + s + "\"");
  }

// ค่าในปฏิทินเก็บเป็นจำนวนเต็ม x 10^6, LONG_MIN = ยังไม่มีค่า
string JsonValue(const long v)
  {
   if(v == LONG_MIN)
      return("null");
   return(DoubleToString(v / 1000000.0, 6));
  }

string IsoUtc(const datetime t)
  {
   string s = TimeToString(t, TIME_DATE | TIME_SECONDS);
   StringReplace(s, ".", "-");
   StringReplace(s, " ", "T");
   return(s + "Z");
  }

void Export()
  {
   // เวลาในปฏิทินเป็นเวลาเซิร์ฟเวอร์โบรกเกอร์ แปลงเป็น UTC
   long offset = (long)(TimeTradeServer() - TimeGMT());
   offset = (long)MathRound(offset / 900.0) * 900;

   datetime server_now = TimeTradeServer();
   MqlCalendarValue values[];
   if(!CalendarValueHistory(values, server_now - InpDaysBack * 86400, server_now + InpDaysAhead * 86400, "US", "USD"))
     {
      Print("ดึงปฏิทินไม่สำเร็จ error=", GetLastError());
      return;
     }

   string body = "";
   int count = 0;
   for(int i = 0; i < ArraySize(values); i++)
     {
      MqlCalendarEvent ev;
      if(!CalendarEventById(values[i].event_id, ev) || ev.importance != CALENDAR_IMPORTANCE_HIGH)
         continue;
      // revised_prev_value คือค่าเดือนก่อนที่ปรับแก้แล้ว ถ้ามีใช้ตัวนี้
      long prev = values[i].revised_prev_value != LONG_MIN ? values[i].revised_prev_value : values[i].prev_value;
      if(count > 0)
         body += ",\n";
      body += "    {\"id\": " + IntegerToString(values[i].id)
              + ", \"code\": " + JsonText(ev.event_code)
              + ", \"name\": " + JsonText(ev.name)
              + ", \"time_utc\": " + JsonText(IsoUtc(values[i].time - (datetime)offset))
              + ", \"period\": " + JsonText(TimeToString(values[i].period, TIME_DATE))
              + ", \"actual\": " + JsonValue(values[i].actual_value)
              + ", \"forecast\": " + JsonValue(values[i].forecast_value)
              + ", \"previous\": " + JsonValue(prev)
              + ", \"multiplier\": " + JsonText(EnumToString(ev.multiplier)) + "}";
      count++;
     }

   string json = "{\n  \"exported_at_utc\": " + JsonText(IsoUtc(TimeGMT()))
                 + ",\n  \"events\": [\n" + body + "\n  ]\n}\n";

   // เขียนไฟล์ชั่วคราวก่อนแล้วค่อยแทนที่ บอทจะได้ไม่อ่านไฟล์ที่เขียนไม่เสร็จ
   string tmp = InpFileName + ".tmp";
   int h = FileOpen(tmp, FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON);
   if(h == INVALID_HANDLE)
     {
      Print("เปิดไฟล์ไม่ได้ error=", GetLastError());
      return;
     }
   FileWriteString(h, json);
   FileClose(h);
   if(!FileMove(tmp, FILE_COMMON, InpFileName, FILE_COMMON | FILE_REWRITE))
      Print("บันทึกไฟล์ไม่สำเร็จ error=", GetLastError());
  }
