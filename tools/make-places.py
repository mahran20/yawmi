"""Makes the PLACES constant of the page (countries, cities, coordinates, time zones) from GeoNames.

pip install geonamescache; python3 tools/make-places.py > places.js
Then put the result in index.html in place of PLACES."""
import geonamescache,json,unicodedata,sys
gc=geonamescache.GeonamesCache(min_city_population=5000); cs=list(gc.get_cities().values())
no=lambda s:''.join(c for c in unicodedata.normalize('NFKD',s) if not unicodedata.combining(c)).lower().replace('’','').replace("'",'').replace('`','').replace('‘','')
P='''EG|مصر|egypt|Cairo=القاهرة;Giza=الجيزة;Alexandria=الإسكندرية;Al Mansurah=المنصورة;Tanta=طنطا;Az Zaqaziq=الزقازيق;Ismailia=الإسماعيلية;Port Said=بورسعيد;Suez=السويس;Damietta=دمياط;Al Fayyum=الفيوم;Bani Suwayf=بني سويف;Al Minya=المنيا;Asyut=أسيوط;Sohag=سوهاج;Qina=قنا;Luxor=الأقصر;Aswan=أسوان;Hurghada=الغردقة;Mersa Matruh=مرسى مطروح;Arish=العريش
SA|السعودية|makkah|Riyadh=الرياض;Jeddah=جدة;Mecca=مكة;Medina=المدينة;Dammam=الدمام;Al Hufuf=الأحساء;Ta'if=الطائف;Tabuk=تبوك;Buraydah=بريدة;Khamis Mushait=خميس مشيط;Abha=أبها;Ha'il=حائل;Jizan=جازان;Najran=نجران;Arar=عرعر;Yanbu=ينبع
AE|الإمارات|dubai|Dubai=دبي;Abu Dhabi=أبوظبي;Sharjah=الشارقة;Al Ain City=العين;Ras Al Khaimah City=رأس الخيمة;Al Fujairah City=الفجيرة
KW|الكويت|kuwait|Kuwait City=الكويت;Al Jahra=الجهراء;Al Ahmadi=الأحمدي
QA|قطر|qatar|Doha=الدوحة;Al Khawr=الخور
BH|البحرين|makkah|Manama=المنامة
OM|عُمان|oman|Muscat=مسقط;Salalah=صلالة;Sohar=صحار;Nizwa=نزوى;Sur=صور
JO|الأردن|jordan|Amman=عمّان;Irbid=إربد;Zarqa=الزرقاء;Aqaba=العقبة;Al Karak=الكرك
PS|فلسطين|jordan|East Jerusalem=القدس;Gaza=غزة;Khan Yunis=خان يونس;Ramallah=رام الله;Nablus=نابلس;Hebron=الخليل;Jenin=جنين
LB|لبنان|mwl|Beirut=بيروت;Tripoli=طرابلس;Sidon=صيدا
SY|سوريا|mwl|Damascus=دمشق;Aleppo=حلب;Homs=حمص;Latakia=اللاذقية;Hamah=حماة;Deir ez-Zor=دير الزور
IQ|العراق|mwl|Baghdad=بغداد;Basrah=البصرة;Mosul=الموصل;Erbil=أربيل;Kirkuk=كركوك;Najaf=النجف
YE|اليمن|makkah|Sanaa=صنعاء;Aden=عدن;Taiz=تعز;Al Hudaydah=الحديدة;Mukalla=المكلا
SD|السودان|karachi|Khartoum=الخرطوم;Omdurman=أم درمان;Port Sudan=بورتسودان;Kassala=كسلا;Al Qadarif=القضارف
LY|ليبيا|mwl|Tripoli=طرابلس;Benghazi=بنغازي;Misratah=مصراتة;Sabha=سبها
TN|تونس|tunisia|Tunis=تونس;Sfax=صفاقس;Sousse=سوسة;Kairouan=القيروان;Gabes=قابس
DZ|الجزائر|algeria|Algiers=الجزائر العاصمة;Oran=وهران;Constantine=قسنطينة;Annaba=عنابة;Setif=سطيف;Ouargla=ورقلة;Tamanrasset=تمنراست;Bechar=بشار
MA|المغرب|morocco|Casablanca=الدار البيضاء;Rabat=الرباط;Fes=فاس;Marrakesh=مراكش;Tangier=طنجة;Agadir=أكادير;Oujda=وجدة;Laayoune:EH=العيون
MR|موريتانيا|mwl|Nouakchott=نواكشوط;Nouadhibou=نواذيبو
SO|الصومال|mwl|Mogadishu=مقديشو;Hargeisa=هرجيسا
DJ|جيبوتي|mwl|Djibouti=جيبوتي
KM|جزر القمر|mwl|Moroni=موروني
TR|تركيا|turkey|Istanbul=إسطنبول;Ankara=أنقرة;Izmir=إزمير;Bursa=بورصة;Gaziantep=غازي عنتاب;Antalya=أنطاليا;Konya=قونية;Trabzon=طرابزون;Sanliurfa=شانلي أورفا
GB|بريطانيا|moon|London=لندن;Birmingham=برمنغهام;Manchester=مانشستر;Leeds=ليدز;Glasgow=غلاسكو;Edinburgh=إدنبرة;Cardiff=كارديف;Bristol=بريستول
IE|أيرلندا|moon|Dublin=دبلن;Cork=كورك
FR|فرنسا|mwl|Paris=باريس;Marseille=مرسيليا;Lyon=ليون;Toulouse=تولوز;Nice=نيس;Lille=ليل;Strasbourg=ستراسبورغ;Bordeaux=بوردو
DE|ألمانيا|mwl|Berlin=برلين;Hamburg=هامبورغ;Munich=ميونخ;Frankfurt am Main=فرانكفورت;Koeln=كولونيا;Stuttgart=شتوتغارت;Leipzig=لايبزيغ
IT|إيطاليا|mwl|Rome=روما;Milan=ميلانو;Turin=تورينو;Naples=نابولي;Bologna=بولونيا
ES|إسبانيا|mwl|Madrid=مدريد;Barcelona=برشلونة;Valencia=فالنسيا;Granada=غرناطة;Sevilla=إشبيلية
PT|البرتغال|mwl|Lisbon=لشبونة;Porto=بورتو
NL|هولندا|mwl|Amsterdam=أمستردام;Rotterdam=روتردام;The Hague=لاهاي;Utrecht=أوتريخت
BE|بلجيكا|mwl|Brussels=بروكسل;Antwerpen=أنتويرب
AT|النمسا|mwl|Vienna=فيينا;Graz=غراتس;Linz=لينز
CH|سويسرا|mwl|Zurich=زيورخ;Geneve=جنيف;Bern=برن
SE|السويد|mwl|Stockholm=ستوكهولم;Goeteborg=غوتنبرغ;Malmoe=مالمو;Uppsala=أوبسالا;Umea=أوميو
NO|النرويج|mwl|Oslo=أوسلو;Bergen=بيرغن;Trondheim=تروندهايم;Tromso=ترومسو
DK|الدنمارك|mwl|Copenhagen=كوبنهاغن;Arhus=آرهوس
FI|فنلندا|mwl|Helsinki=هلسنكي;Tampere=تامبيري
IS|أيسلندا|mwl|Reykjavik=ريكيافيك
PL|بولندا|mwl|Warsaw=وارسو;Krakow=كراكوف
CZ|التشيك|mwl|Prague=براغ
HU|المجر|mwl|Budapest=بودابست
RO|رومانيا|mwl|Bucharest=بوخارست
BG|بلغاريا|mwl|Sofia=صوفيا
GR|اليونان|mwl|Athens=أثينا;Thessaloniki=سالونيك
CY|قبرص|mwl|Nicosia=نيقوسيا;Limassol=ليماسول
MT|مالطا|mwl|Valletta=فاليتا
BA|البوسنة|mwl|Sarajevo=سراييفو
RU|روسيا|mwl|Moscow=موسكو;Saint Petersburg=سانت بطرسبرغ;Kazan=قازان;Ufa=أوفا;Groznyy=غروزني
UA|أوكرانيا|mwl|Kyiv=كييف;Odesa=أوديسا
US|أمريكا|isna|New York City=نيويورك;Los Angeles=لوس أنجلوس;Chicago=شيكاغو;Houston=هيوستن;Dallas=دالاس;Dearborn=ديربورن;Washington=واشنطن;Philadelphia=فيلادلفيا;Boston=بوسطن;Miami=ميامي;Atlanta=أتلانتا;San Francisco=سان فرانسيسكو;Seattle=سياتل;Denver=دنفر;Phoenix=فينيكس;Jersey City=جيرسي سيتي;Minneapolis=مينيابوليس
CA|كندا|isna|Toronto=تورنتو;Montreal=مونتريال;Ottawa=أوتاوا;Calgary=كالغاري;Edmonton=إدمونتون;Vancouver=فانكوفر;Winnipeg=وينيبيغ;Halifax=هاليفاكس
AU|أستراليا|mwl|Sydney=سيدني;Melbourne=ملبورن;Brisbane=بريسبان;Perth=بيرث;Adelaide=أديلايد
NZ|نيوزيلندا|mwl|Auckland=أوكلاند;Wellington=ويلينغتون
PK|باكستان|karachi|Karachi=كراتشي;Lahore=لاهور;Islamabad=إسلام آباد
IN|الهند|karachi|New Delhi=نيودلهي;Mumbai=مومباي;Hyderabad=حيدر آباد;Bengaluru=بنغالور
BD|بنغلاديش|karachi|Dhaka=دكا;Chittagong=شيتاغونغ
AF|أفغانستان|karachi|Kabul=كابول
IR|إيران|mwl|Tehran=طهران;Ahvaz=الأهواز;Mashhad=مشهد
ID|إندونيسيا|asean|Jakarta=جاكرتا;Surabaya=سورابايا;Medan=ميدان;Makassar=ماكاسار
MY|ماليزيا|mwl|Kuala Lumpur=كوالالمبور;Johor Bahru=جوهور باهرو;Kota Kinabalu=كوتا كينابالو
SG|سنغافورة|asean|Singapore=سنغافورة
TH|تايلاند|mwl|Bangkok=بانكوك;Phuket=بوكيت
CN|الصين|mwl|Beijing=بكين;Shanghai=شنغهاي;Guangzhou=قوانغتشو;Yiwu=إييوو
JP|اليابان|mwl|Tokyo=طوكيو;Osaka=أوساكا
KR|كوريا الجنوبية|mwl|Seoul=سيول
UZ|أوزبكستان|mwl|Tashkent=طشقند;Samarkand=سمرقند
KZ|كازاخستان|mwl|Almaty=ألماتي;Astana=أستانا
AZ|أذربيجان|mwl|Baku=باكو
GE|جورجيا|mwl|Tbilisi=تبليسي
NG|نيجيريا|mwl|Lagos=لاغوس;Kano=كانو;Abuja=أبوجا
SN|السنغال|mwl|Dakar=داكار
ML|مالي|mwl|Bamako=باماكو
TD|تشاد|mwl|N'Djamena=نجامينا
KE|كينيا|mwl|Nairobi=نيروبي;Mombasa=مومباسا
ET|إثيوبيا|mwl|Addis Ababa=أديس أبابا
TZ|تنزانيا|mwl|Dar es Salaam=دار السلام
ZA|جنوب أفريقيا|mwl|Johannesburg=جوهانسبرغ;Cape Town=كيب تاون;Durban=ديربان
BR|البرازيل|mwl|Sao Paulo=ساو باولو;Rio de Janeiro=ريو دي جانيرو
AR|الأرجنتين|mwl|Buenos Aires=بوينس آيرس
MX|المكسيك|mwl|Mexico City=مكسيكو'''
KEEP={"القاهرة":(30.0444,31.2357),"الجيزة":(30.0131,31.2089),"الإسكندرية":(31.2001,29.9187),"المنصورة":(31.0409,31.3785),"طنطا":(30.7865,31.0004),"أسيوط":(27.1810,31.1837),"الأقصر":(25.6872,32.6396),"أسوان":(24.0889,32.8998)}
out={};bad=0
for l in P.split('\n'):
    cc,ar,me,ci=l.split('|'); L=[];
    for x in ci.split(';'):
        en,a=x.split('='); c2=cc
        if ':' in en: en,c2=en.split(':')
        c=[c for c in cs if c['countrycode']==c2 and (no(c['name'])==no(en))] or [c for c in cs if c['countrycode']==c2 and no(en) in [no(z) for z in c['alternatenames']]]
        if not c: print('MISSING',cc,en,file=sys.stderr);bad+=1;continue
        c=max(c,key=lambda c:c['population']); la,ln=c['latitude'],c['longitude']
        if cc=='EG' and a in KEEP: la,ln=KEEP[a]
        L.append([a,round(la,4) if cc=='EG' else round(la,2),round(ln,4) if cc=='EG' else round(ln,2),c['timezone']])
    tz=L[0][3]
    out[cc]=[ar,me,tz,[z[:3]+([z[3]] if z[3]!=tz else []) for z in L]]
js="const PLACES = {\n"+",\n".join('  '+k+':'+json.dumps(v,ensure_ascii=False,separators=(',',':')) for k,v in out.items())+"\n};"
print(js)
print(len(out),sum(len(v[3]) for v in out.values()),len(js),bad,file=sys.stderr)
