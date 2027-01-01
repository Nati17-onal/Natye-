# # Yonatan Video Editing

የYonatan Upholstery and Premium Auto Care የቪዲዮ ኤዲቲንግ ፕሮጀክት።

## የቪዲዮ አይነቶች
- Before / After
- Body wrap እና PPF
- Upholstery (የሌዘር ስራ)
- የመኪና አክሰሰሪ

## የቪዲዮ ደረጃ
- መጠን: 9:16 (1080x1920)
- ርዝመት: 15-30 ሰከንድ
- የመጀመሪያ 3 ሰከንድ: ከሁሉ የሚስበው ምስል
- መጨረሻ: የሱቁ ስም እና አድራሻ

## የስራ ቅደም ተከተል
1. ቪዲዮዎቹን መምረጥ
2. መቁረጥ እና ማስተካከል
3. ጽሁፍ እና ድምፅ መጨመር
4. ማየት እና ማጽደቅ
5. TikTok ላይ መልቀቅ

## ቪዲዮ ማዘጋጃ (tiktok.py)
ጥሬ ቪዲዮን ቆርጦ ወደ 1080x1920 ይቀይራል፣ ጽሁፍ ይጨምራል፣ መጨረሻ ላይ የሱቁን ስም እና አድራሻ ያሳያል። TikTok ላይ ምንም አይለቅም።

### መጀመሪያ አንድ ጊዜ
1. Python እና ffmpeg ይጫኑ (Windows ላይ: `winget install Python.Python.3.13 Gyan.FFmpeg`)
2. `python -m pip install -r requirements.txt`
3. `shop.json` ውስጥ `address` ላይ የሱቁን አድራሻ ይጻፉ

### አጠቃቀም
```
python tiktok.py video.mp4 --start 0:05 --end 0:25 --text "አዲስ የሌዘር ስራ"
```
ውጤቱ `video_tiktok.mp4` ተብሎ ከዋናው ቪዲዮ ጎን ይቀመጣል። ዋናው ቪዲዮ አይነካም።

- `--start`: ከሁሉ የሚስበው ምስል የሚጀምርበትን ሰዓት ይስጡ፤ የመጀመሪያዎቹ 3 ሰከንዶች እሱ ይሆናሉ
- `--text`: በቪዲዮው ላይ የሚታይ ጽሁፍ (ግዴታ አይደለም)። አዲስ መስመር ለመጀመር `\n` ይጻፉ
- `--fit pad`: ጎኖቹን ሳይቆርጥ ሙሉውን ቪዲዮ ያሳያል
- `--end-card "ስም\nአድራሻ"`: በ `shop.json` ፋንታ ሌላ የመጨረሻ ጽሁፍ
- `--end-seconds`: የመጨረሻው ጽሁፍ የሚቆይበት ጊዜ (ካልተሰጠ 3 ሰከንድ)
- `-o ስም.mp4`: ለውጤቱ ሌላ ስም
- `--overwrite`: ያለውን ውጤት ይተካል

ቪዲዮው እና የመጨረሻው ጽሁፍ አንድ ላይ ከ 15 እስከ 30 ሰከንድ መሆን አለባቸው፤ ካልሆነ ስክሪፕቱ አይሰራም።
