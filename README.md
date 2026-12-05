# بوت ألعاب ديسكورد

## 1) جهز البوت في ديسكورد
1. ادخل https://discord.com/developers/applications واضغط New Application.
2. من قسم Bot: اضغط Reset Token وانسخ التوكن. لا ترسله لأحد.
3. في نفس الصفحة فعل **Message Content Intent**.
4. من OAuth2 ثم URL Generator: اختر `bot`، والصلاحيات: View Channels, Send Messages,
   Attach Files, Read Message History. افتح الرابط وأضف البوت لسيرفرك.

## 2) التشغيل في Visual Studio Code
1. ثبت Python 3.10 أو أحدث (في ويندوز فعل خيار Add Python to PATH).
2. فك الضغط، وافتح المجلد من File ثم Open Folder.
3. افتح Terminal ونفذ:

ويندوز:

    py -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt

ماك أو لينكس:

    python3 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt

4. انسخ ملف `.env.example` وسم النسخة `.env` وحط التوكن بعد علامة =
5. شغل البوت:
   - ويندوز: `.venv\Scripts\python main.py`
   - ماك أو لينكس: `.venv/bin/python main.py`
6. اكتب في السيرفر `-العاب`

البوت يشتغل طول ما البرنامج شغال على جهازك. إذا تبيه ٢٤ ساعة تحتاج استضافة.

## ملاحظات
- أعلام "خمن الدولة" تتحمل من flagcdn.com أول مرة، فتحتاج إنترنت.
- إذا طلع العربي مقطع أو معكوس في الصور، حط خط عربي باسم `assets/font.ttf`
- كلمات "برا السالفة" في `data/words.json` (كل تصنيف لازم 6 كلمات على الأقل).
- المافيا: الميت ما يقدر يصوت، لكن يقدر يكتب بالشات، فاتفقوا يسكت.
